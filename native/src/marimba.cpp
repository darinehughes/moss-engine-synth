#include "mes/marimba.hpp"
#include "instruments.hpp"
#include "horizons.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <new>

namespace mes {
namespace {
constexpr double pi = 3.14159265358979323846;
constexpr float trim = 0.70794578438413791f; // Approved -3 dB performance trim.
constexpr double center = 0.70710678118654752440;
constexpr std::array<float, 3> tap_gains{{.055f, .035f, .015f}};
bool within(double value, double low, double high) noexcept {
    return std::isfinite(value) && value >= low && value <= high;
}
bool assign(Parameters& p, Parameter parameter, double value) noexcept {
    switch (parameter) {
    case Parameter::AttackMs: p.attack_ms = value; break;
    case Parameter::Decay: p.decay = value; break;
    case Parameter::Brightness: p.brightness = value; break;
    case Parameter::Mallet: p.mallet = value; break;
    case Parameter::Room: p.room = value; break;
    case Parameter::OutputDb: p.output_db = value; break;
    default: return false;
    }
    return valid_parameters(p);
}
} // namespace

bool valid_parameters(const Parameters& p) noexcept {
    return within(p.attack_ms, 1, 120) && within(p.decay, .25, 2.5)
        && within(p.brightness, 0, 2) && within(p.mallet, 0, 2)
        && within(p.room, 0, 2) && within(p.output_db, -48, -6);
}

ParameterState encode_parameters(const Parameters& p) noexcept {
    static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559,
                  "MES state requires IEEE-754 binary64.");
    ParameterState data{};
    if (!valid_parameters(p)) return data;
    data[0] = 'M'; data[1] = 'E'; data[2] = 'S'; data[3] = 'M'; data[4] = 1;
    const std::array<double, 6> values{{p.attack_ms, p.decay, p.brightness, p.mallet, p.room, p.output_db}};
    for (std::size_t index = 0; index < values.size(); ++index) {
        std::uint64_t bits = 0;
        std::memcpy(&bits, &values[index], sizeof(bits));
        for (std::size_t byte = 0; byte < 8; ++byte)
            data[8 + index * 8 + byte] = static_cast<std::uint8_t>(bits >> (byte * 8));
    }
    return data;
}

bool decode_parameters(const std::uint8_t* bytes, std::size_t size, Parameters& result) noexcept {
    if (bytes == nullptr || size != ParameterState{}.size() || bytes[0] != 'M' || bytes[1] != 'E'
        || bytes[2] != 'S' || bytes[3] != 'M' || bytes[4] != 1 || bytes[5] || bytes[6] || bytes[7])
        return false;
    std::array<double, 6> values{};
    for (std::size_t index = 0; index < values.size(); ++index) {
        std::uint64_t bits = 0;
        for (std::size_t byte = 0; byte < 8; ++byte)
            bits |= static_cast<std::uint64_t>(bytes[8 + index * 8 + byte]) << (byte * 8);
        std::memcpy(&values[index], &bits, sizeof(bits));
    }
    Parameters candidate{values[0], values[1], values[2], values[3], values[4], values[5]};
    if (!valid_parameters(candidate)) return false;
    result = candidate;
    return true;
}

double MarimbaEngine::Smooth::value() const noexcept {
    return elapsed >= length ? target : start + (target - start) * (static_cast<double>(elapsed) / length);
}
double MarimbaEngine::Smooth::next() noexcept {
    if (elapsed < length) ++elapsed;
    return value();
}
void MarimbaEngine::Smooth::set(double target_value, std::uint32_t frames) noexcept {
    if (target_value == target) return;
    start = value(); target = target_value; elapsed = 0; length = frames;
}
void MarimbaEngine::Smooth::reset(double target_value) noexcept {
    start = target = target_value; elapsed = length = 0;
}

bool MarimbaEngine::prepare(double sample_rate, std::uint32_t maximum_block) {
    if (!within(sample_rate, 44100, 192000) || maximum_block == 0 || maximum_block > 16384) return false;
    const auto ring_frames = static_cast<std::uint32_t>(std::ceil(.251 * sample_rate)) + 1;
    try {
        std::vector<float> replacement(static_cast<std::size_t>(ring_frames) * 16, 0.0f);
        room_.swap(replacement);
    } catch (const std::bad_alloc&) { return false; }
    sample_rate_ = sample_rate;
    maximum_block_ = maximum_block;
    room_frames_ = ring_frames;
    taps_ = {{static_cast<std::uint32_t>(std::llround(.071 * sample_rate)),
              static_cast<std::uint32_t>(std::llround(.139 * sample_rate)),
              static_cast<std::uint32_t>(std::llround(.251 * sample_rate))}};
    ramp_frames_ = static_cast<std::uint32_t>(std::llround(.020 * sample_rate));
    release_frames_ = static_cast<std::uint32_t>(std::llround(.200 * sample_rate));
    steal_frames_ = static_cast<std::uint32_t>(std::llround(.005 * sample_rate));
    natural_frames_ = static_cast<std::uint64_t>(std::llround(30 * sample_rate));
    limit_ = std::nextafter(static_cast<float>(std::pow(10.0, -6.0 / 20)), 0.0f);
    gain_.reset(std::pow(10.0, parameters_.output_db / 20));
    wet_.reset(parameters_.room);
    panic();
    return true;
}

bool MarimbaEngine::set_parameters(const Parameters& parameters) noexcept {
    if (!valid_parameters(parameters)) return false;
    parameters_ = parameters;
    if (maximum_block_) {
        gain_.set(std::pow(10.0, parameters.output_db / 20), ramp_frames_);
        wet_.set(parameters.room, ramp_frames_);
    }
    return true;
}
bool MarimbaEngine::set_parameter(Parameter parameter, double value) noexcept {
    Parameters changed = parameters_;
    return assign(changed, parameter, value) && set_parameters(changed);
}

bool MarimbaEngine::valid_note(int note, int channel) noexcept {
    return note >= 36 && note <= 96 && channel >= 0 && channel < 16;
}
MarimbaEngine::Note MarimbaEngine::make_note(int note, int velocity, int channel) noexcept {
    Note result;
    result.parameters = parameters_;
    result.pitch = note; result.velocity = velocity; result.channel = channel;
    result.serial = ++serial_;
    const double frequency = 440 * std::pow(2.0, (note - 69) / 12.0);
    result.frequency = static_cast<float>(frequency);
    result.hz = frequency;
    result.timbre = timbre_;
    if (timbre_ == Timbre::Harp || timbre_ == Timbre::Pizz)
        result.sample = strings_[timbre_ == Timbre::Pizz][note-36];
    if (timbre_ == Timbre::Tideglass) {
        const double blend = std::clamp((velocity-45.)/62.+.12*(parameters_.brightness-1),0.,1.);
        result.weights[0]=std::cos(blend*pi/2);
        result.weights[1]=std::sin(blend*pi/2);
    } else if (timbre_ < Timbre::Tideglass) tone::prepare(result);
    result.attack = static_cast<float>(parameters_.attack_ms / 1000);
    result.decay = static_cast<float>(.78 * std::pow(261.6256 / frequency, .45) * parameters_.decay);
    const std::array<double, 5> ratios{{1, 4, 10.2, .53, 2}};
    for (std::size_t mode = 0; mode < ratios.size(); ++mode)
        result.angular[mode] = static_cast<float>(2 * pi * frequency * ratios[mode]);
    return result;
}
void MarimbaEngine::start(Voice& voice, const Note& note) noexcept {
    voice = Voice{};
    voice.note = note;
    voice.morph = note.parameters.mallet;
    voice.active = true;
}
float MarimbaEngine::release_gain(const Voice& voice) const noexcept {
    if (!voice.releasing) return 1;
    const double position = std::min(1.0, static_cast<double>(voice.age - voice.release_at) / voice.release_frames);
    return static_cast<float>(voice.release_level * (.5 + .5 * std::cos(pi * position)));
}
void MarimbaEngine::release(Voice& voice, bool steal) noexcept {
    if (voice.releasing && !steal) return;
    voice.release_level = release_gain(voice);
    voice.release_at = voice.age;
    const auto timbre = voice.note.timbre;
    const double seconds = tone::releaseSeconds[unsigned(timbre)] *
                           (timbre == Timbre::Pad ? voice.note.parameters.decay : 1.);
    voice.release_frames = steal ? steal_frames_ : static_cast<std::uint32_t>(std::llround(seconds * sample_rate_));
    voice.releasing = true;
}
void MarimbaEngine::note_on(int note, int velocity, int channel) noexcept {
    if (!maximum_block_ || !valid_note(note, channel) || velocity < 0 || velocity > 127) return;
    if (!velocity) { note_off(note, channel); return; }
    note_off(note, channel);
    const Note incoming = make_note(note, velocity, channel);
    for (auto& voice : voices_) {
        if (!voice.active) { start(voice, incoming); return; }
    }
    Voice* oldest = &voices_[0];
    for (auto& voice : voices_) {
        if ((voice.releasing && !oldest->releasing)
            || (voice.releasing == oldest->releasing && voice.note.serial < oldest->note.serial)) oldest = &voice;
    }
    release(*oldest, true);
    oldest->pending = incoming;
    oldest->has_pending = true;
}
void MarimbaEngine::note_off(int note, int channel) noexcept {
    if (!valid_note(note, channel)) return;
    for (auto& voice : voices_) {
        if (voice.active && voice.note.pitch == note && voice.note.channel == channel) {
            voice.note.key_down = false;
            if (!pedals_[channel]) release(voice);
        }
        if (voice.has_pending && voice.pending.pitch == note && voice.pending.channel == channel) {
            voice.pending.key_down = false;
            if (!pedals_[channel]) voice.has_pending = false;
        }
    }
}
void MarimbaEngine::sustain(int channel, bool down) noexcept {
    if (channel < 0 || channel >= 16) return;
    pedals_[channel] = down;
    if (down) return;
    for (auto& voice : voices_) {
        if (voice.active && voice.note.channel == channel && !voice.note.key_down) release(voice);
        if (voice.has_pending && voice.pending.channel == channel && !voice.pending.key_down)
            voice.has_pending = false;
    }
}
void MarimbaEngine::bend(int channel, double semitones) noexcept {
    if (channel >= 0 && channel < 16 && within(semitones,-2,2))
        bend_[channel].set(std::exp2(semitones/12.),std::uint32_t(.005*sample_rate_));
}
void MarimbaEngine::panic() noexcept {
    side_=0;
    for (auto& wheel : bend_) wheel.reset(1.);
    for (auto& voice : voices_) voice = Voice{};
    pedals_.fill(false);
    std::fill(room_.begin(), room_.end(), 0.0f);
    room_position_ = 0;
    serial_ = 0;
    peak_limited_ = false;
}
std::size_t MarimbaEngine::active_voice_count() const noexcept {
    std::size_t result = 0;
    for (const auto& voice : voices_) result += voice.active ? 1 : 0;
    return result;
}

bool MarimbaEngine::finished(const Voice& voice) const noexcept {
    return (!tone::held(voice.note.timbre) && voice.age >= natural_frames_)
        || (voice.releasing && voice.age >= voice.release_at + voice.release_frames);
}
float MarimbaEngine::voice_sample(Voice& voice) noexcept {
    const auto& note = voice.note;
    const float t = static_cast<float>(voice.age) / static_cast<float>(sample_rate_);
    const double phaseTime = voice.phase_frames/sample_rate_;
    voice.phase_frames += bend_[note.channel].value();
    float y;
    if (note.timbre == Timbre::Marimba) {
        const float osc = static_cast<float>(phaseTime);
        y = std::sin(note.angular[0] * osc) * std::exp(-t / note.decay);
        y += static_cast<float>(.16 * note.parameters.brightness) * std::sin(note.angular[1] * osc + .4f) * std::exp(-t / .045f);
        y += static_cast<float>(.015 * note.parameters.brightness) * std::sin(note.angular[2] * osc + .12f) * std::exp(-t / .014f);
        y += static_cast<float>(.08 * note.parameters.mallet) * std::sin(note.angular[3] * osc) * std::exp(-t / .022f);
        y += static_cast<float>(.05 * note.parameters.brightness) * std::sin(note.angular[4] * osc + .08f) * std::exp(-t / .055f);
        y *= (1 - std::exp(-t / note.attack)) / 1.22f;
        y *= trim;
    } else if (note.timbre >= Timbre::Tideglass) {
        // Retain articulation when switching to another lead while notes ring.
        if(timbre_==note.timbre) {
            const double step=2./(.04*sample_rate_);
            voice.morph+=std::clamp(parameters_.mallet-voice.morph,-step,step);
        }
        const auto field=horizons::sample(note,horizons_,voice.age/sample_rate_,phaseTime,voice.morph);
        y=static_cast<float>(field.mid);
        side_+=static_cast<float>(field.side*release_gain(voice)*(note.velocity/127.));
    } else y = tone::sample(note, voice.age/sample_rate_, phaseTime, sample_rate_);
    if (!tone::held(note.timbre) && voice.age > natural_frames_ - static_cast<std::uint64_t>(.25 * sample_rate_)) {
        const double remaining = static_cast<double>(natural_frames_ - voice.age) / (.25 * sample_rate_);
        y *= static_cast<float>(.5 - .5 * std::cos(pi * remaining));
    }
    y *= release_gain(voice);
    y *= static_cast<float>(note.velocity / 127.0);
    ++voice.age;
    if (finished(voice)) {
        if (voice.has_pending) {
            const Note pending = voice.pending;
            start(voice, pending);
        } else voice.active = false;
    }
    return y;
}
float MarimbaEngine::next_sample() noexcept {
    side_=0;
    for (auto& wheel : bend_) wheel.next();
    std::array<float, 16> dry{};
    for (auto& voice : voices_) {
        if (!voice.active) continue;
        const int channel = voice.note.channel;
        dry[channel] += voice_sample(voice);
    }
    float mono = 0, room = 0;
    for (std::size_t channel = 0; channel < dry.size(); ++channel) {
        const std::size_t base = channel * room_frames_;
        mono += dry[channel];
        for (std::size_t tap = 0; tap < taps_.size(); ++tap) {
            const auto position = (room_position_ + room_frames_ - taps_[tap]) % room_frames_;
            room += room_[base + position] * tap_gains[tap];
        }
        // Advance all rings, including silent channels, to prevent stale echoes.
        room_[base + room_position_] = dry[channel];
    }
    room_position_ = (room_position_ + 1) % room_frames_;
    mono += room * static_cast<float>(wet_.next());
    const auto level = static_cast<float>(gain_.next() * center);
    mono *= level;
    side_ *= level;
    if (!std::isfinite(mono) || !std::isfinite(side_)) { panic(); return 0; }
    if (std::abs(mono) + std::abs(side_) > limit_) peak_limited_ = true;
    return std::clamp(mono, -limit_, limit_);
}

bool MarimbaEngine::valid_event(const Event& event) noexcept {
    switch (event.type) {
    case EventType::NoteOn: case EventType::NoteOff: case EventType::Sustain: case EventType::Panic:
        return true;
    case EventType::ParameterChange: {
        Parameters defaults;
        return assign(defaults, event.parameter, event.value);
    }
    default: return false;
    }
}
void MarimbaEngine::apply(const Event& event) noexcept {
    switch (event.type) {
    case EventType::NoteOn: note_on(event.note, event.velocity, event.channel); break;
    case EventType::NoteOff: note_off(event.note, event.channel); break;
    case EventType::Sustain: sustain(event.channel, event.down); break;
    case EventType::Panic: panic(); break;
    case EventType::ParameterChange: set_parameter(event.parameter, event.value); break;
    }
}
bool MarimbaEngine::process(float* left, float* right, std::uint32_t frames,
                            const Event* events, std::size_t event_count) noexcept {
    if (!maximum_block_ || frames > maximum_block_ || (frames && (!left || !right))) return false;
    if (frames) { std::fill_n(left, frames, 0.0f); std::fill_n(right, frames, 0.0f); }
    if (event_count > event_capacity || (event_count && !events)) return false;
    std::uint32_t previous = 0;
    for (std::size_t index = 0; index < event_count; ++index) {
        if (events[index].offset < previous || events[index].offset > frames || !valid_event(events[index])) return false;
        previous = events[index].offset;
    }
    peak_limited_ = false;
    std::size_t index = 0;
    for (std::uint32_t frame = 0; frame < frames; ++frame) {
        while (index < event_count && events[index].offset == frame) apply(events[index++]);
        const float mid = next_sample();
        left[frame] = std::clamp(mid+side_, -limit_, limit_);
        right[frame] = std::clamp(mid-side_, -limit_, limit_);
    }
    while (index < event_count) apply(events[index++]);
    return true;
}

} // namespace mes
