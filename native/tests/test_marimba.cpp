#include "mes/marimba.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <limits>
#include <new>
#include <string>
#include <vector>

namespace {
bool track_allocations = false;
std::size_t allocation_count = 0;
int checks = 0;
void check(bool condition, const char* message) {
    ++checks;
    if (!condition) { std::cerr << "FAIL: " << message << '\n'; std::exit(1); }
}
mes::Event note(std::uint32_t offset, int pitch, int velocity = 72, int channel = 0) {
    mes::Event result;
    result.offset = offset; result.note = pitch; result.velocity = velocity; result.channel = channel;
    return result;
}
mes::Event off(std::uint32_t offset, int pitch, int channel = 0) {
    auto result = note(offset, pitch, 0, channel);
    result.type = mes::EventType::NoteOff;
    return result;
}
mes::Event pedal(std::uint32_t offset, bool down, int channel = 0) {
    auto result = note(offset, 60, 0, channel);
    result.type = mes::EventType::Sustain; result.down = down;
    return result;
}
mes::Event parameter(std::uint32_t offset, mes::Parameter id, double value) {
    auto result = note(offset, 60);
    result.type = mes::EventType::ParameterChange; result.parameter = id; result.value = value;
    return result;
}
std::vector<float> render(mes::MarimbaEngine& engine, std::uint32_t frames, std::uint32_t block = 480) {
    std::vector<float> result(frames), right(block);
    for (std::uint32_t offset = 0; offset < frames; offset += block) {
        const auto count = std::min(block, frames - offset);
        check(engine.process(result.data() + offset, right.data(), count), "valid render accepted");
        check(std::equal(right.begin(), right.begin() + count, result.begin() + offset), "centered stereo channels agree");
    }
    return result;
}
void bounded(const std::vector<float>& samples) {
    for (float value : samples)
        if (!std::isfinite(value) || std::abs(value) > std::pow(10.0, -6.0 / 20)) {
            check(false, "finite conservative peak ceiling"); return;
        }
    check(true, "finite conservative peak ceiling");
}

std::vector<float> timeline(std::uint32_t block) {
    mes::MarimbaEngine engine;
    check(engine.prepare(48000, 4096), "timeline prepare");
    const std::array<mes::Event, 12> score{{
        note(37, 60, 91, 1), note(123, 67, 64, 2), pedal(400, true, 1), off(530, 60, 1),
        parameter(12345, mes::Parameter::OutputDb, -13),
        parameter(17121, mes::Parameter::Room, .25), pedal(20000, false, 1),
        note(22111, 60, 72, 2), off(26000, 67, 2),
        parameter(31001, mes::Parameter::Brightness, 1.7), note(31500, 72, 96), off(34000, 60, 2)
    }};
    std::vector<float> output(72000), right(block);
    std::size_t event_index = 0;
    for (std::uint32_t offset = 0; offset < output.size(); offset += block) {
        const auto count = std::min(block, static_cast<std::uint32_t>(output.size()) - offset);
        std::array<mes::Event, 12> events{};
        std::size_t used = 0;
        while (event_index < score.size() && score[event_index].offset < offset + count) {
            events[used] = score[event_index++];
            events[used++].offset -= offset;
        }
        check(engine.process(output.data() + offset, right.data(), count, events.data(), used), "scheduled block accepted");
    }
    check(std::all_of(output.begin(), output.begin() + 38, [](float x) { return x == 0; }), "sample-offset onset silence");
    check(std::any_of(output.begin() + 38, output.begin() + 100, [](float x) { return x != 0; }), "onset occurs at scheduled frame");
    bounded(output);
    return output;
}

void test_silence_offsets_and_partitions() {
    mes::MarimbaEngine engine;
    check(!engine.prepare(0) && !engine.prepare(std::numeric_limits<double>::quiet_NaN())
          && !engine.prepare(48000, 0), "bad preparation rejected");
    check(engine.prepare(), "default prepare");
    auto silence = render(engine, 1024);
    check(std::all_of(silence.begin(), silence.end(), [](float x) { return x == 0; }), "unplayed synth is silent");
    const auto baseline = timeline(127);
    for (auto size : {240u, 480u, 960u}) check(timeline(size) == baseline, "sample-exact host block partition invariance");
    auto onset = note(0, 60);
    check(engine.process(nullptr, nullptr, 0, &onset, 1), "zero-length parameter/event flush");
    check(engine.active_voice_count() == 1, "flush does not require an audio frame");
    std::array<float, 8> left{}, right{};
    std::array<mes::Event, 2> invalid{{note(4, 64), note(3, 67)}};
    check(!engine.process(left.data(), right.data(), 8, invalid.data(), invalid.size()), "unsorted events rejected atomically");
    check(engine.active_voice_count() == 1, "invalid block does not trigger notes");
    check(!engine.process(left.data(), right.data(), 8, nullptr, 1), "null event buffer rejected");
}

void test_sample_rates_and_velocity() {
    for (double rate : {44100.0, 48000.0, 96000.0}) {
        mes::MarimbaEngine engine;
        mes::Parameters p; p.room = 0;
        check(engine.set_parameters(p) && engine.prepare(rate), "parameters before prepare");
        engine.note_on(60, 72);
        const auto samples = render(engine, static_cast<std::uint32_t>(rate / 2));
        bounded(samples);
        int crossings = 0;
        const auto first = static_cast<std::size_t>(rate * .15), end = static_cast<std::size_t>(rate * .45);
        for (auto index = first + 1; index < end; ++index)
            if (samples[index - 1] <= 0 && samples[index] > 0) ++crossings;
        const double frequency = crossings / .3;
        check(frequency > 250 && frequency < 275, "C4 pitch remains consistent at host sample rate");
        engine.note_off(60);
        render(engine, static_cast<std::uint32_t>(rate * .25));
        check(engine.active_voice_count() == 0, "release time scales with host sample rate");
    }
    mes::MarimbaEngine quiet, loud;
    check(quiet.prepare() && loud.prepare(), "velocity prepare");
    quiet.note_on(60, 72); loud.note_on(60, 127);
    const auto a = render(quiet, 24000), b = render(loud, 24000);
    double error = 0;
    for (std::size_t i = 0; i < a.size(); ++i) error = std::max(error, std::abs(a[i] - b[i] * (72.0 / 127)));
    check(error < 2e-8, "velocity scales without normalization");
}

void test_sustain_retrigger_stealing_panic() {
    mes::MarimbaEngine engine;
    check(engine.prepare(), "sustain prepare");
    engine.note_on(60, 90, 1); engine.sustain(1, true); engine.note_off(60, 1);
    render(engine, 16000);
    check(engine.active_voice_count() == 1, "channel sustain holds released note");
    engine.sustain(0, false);
    check(engine.active_voice_count() == 1, "other channel sustain is independent");
    engine.sustain(1, false);
    render(engine, 12000);
    check(engine.active_voice_count() == 0, "pedal release ends voice");
    engine.note_on(60, 72); engine.note_on(60, 80);
    check(engine.active_voice_count() == 2, "retrigger preserves smooth old release");
    engine.note_on(60, 0);
    render(engine, 12000);
    check(engine.active_voice_count() == 0, "velocity zero releases repeats");
    engine.panic();
    for (int pitch = 36; pitch < 52; ++pitch) engine.note_on(pitch, 127);
    check(engine.active_voice_count() == 16, "fixed voice capacity");
    engine.note_on(72, 127);
    engine.note_off(72);
    render(engine, 300);
    check(engine.active_voice_count() == 15, "pending stolen note can be cancelled");
    for (int pitch = 36; pitch <= 96; ++pitch) {
        engine.note_on(pitch, 127);
        check(engine.active_voice_count() <= 16, "dense input stays bounded");
    }
    bounded(render(engine, 5000));
    engine.panic();
    check(engine.active_voice_count() == 0, "panic clears all voices");
    const auto after = render(engine, 18000);
    check(std::all_of(after.begin(), after.end(), [](float value) { return value == 0; }), "panic clears room tails and pending notes");
    engine.note_on(35, 100); engine.note_on(97, 100); engine.note_on(60, 128); engine.note_on(60, 72, 16);
    check(engine.active_voice_count() == 0, "unsupported notes and malformed MIDI ignored");
}

void test_state_and_validation() {
    mes::Parameters p{12, .8, 1.5, .7, 1.8, -20};
    const auto state = mes::encode_parameters(p);
    mes::Parameters decoded;
    check(mes::decode_parameters(state.data(), state.size(), decoded), "state roundtrip decode");
    check(mes::encode_parameters(decoded) == state, "portable parameter state roundtrip");
    const auto defaults = mes::encode_parameters(mes::Parameters{});
    check(defaults[0] == 'M' && defaults[4] == 1 && defaults[14] == 0x1c && defaults[15] == 0x40,
          "version and little-endian binary64 attack encoded explicitly");
    auto corrupt = state; corrupt[4] = 2;
    check(!mes::decode_parameters(corrupt.data(), corrupt.size(), decoded), "unknown version rejected");
    check(!mes::decode_parameters(state.data(), state.size() - 1, decoded), "truncated state rejected");
    check(!mes::decode_parameters(nullptr, state.size(), decoded), "null state rejected");
    corrupt = state;
    std::fill(corrupt.begin() + 8, corrupt.begin() + 16, 0);
    corrupt[14] = 0xf8; corrupt[15] = 0x7f;
    check(!mes::decode_parameters(corrupt.data(), corrupt.size(), decoded), "non-finite state rejected");
    check(mes::encode_parameters(decoded) == state, "rejected state leaves parameters intact");
    mes::MarimbaEngine engine;
    check(!engine.set_parameter(mes::Parameter::OutputDb, 0), "unsafe output gain rejected");
    check(!engine.set_parameter(mes::Parameter::AttackMs, std::numeric_limits<double>::infinity()), "non-finite parameter rejected");
    check(engine.parameters().output_db == -18, "bad parameters do not change defaults");
}

void test_process_allocations() {
    mes::MarimbaEngine engine;
    check(engine.prepare(48000, 960), "allocation prepare");
    std::array<float, 960> left{}, right{};
    for (int pitch = 48; pitch < 64; ++pitch) engine.note_on(pitch, 127);
    auto change = parameter(123, mes::Parameter::OutputDb, -10);
    bool ok = true;
    allocation_count = 0; track_allocations = true;
    for (int block = 0; block < 10; ++block) ok &= engine.process(left.data(), right.data(), 960, &change, 1);
    engine.panic();
    track_allocations = false;
    check(ok, "allocation-instrumented process succeeds");
    check(allocation_count == 0, "no C++ heap allocations in process/parameter/panic paths");
}

int fixture(int argc, char** argv) {
    if (argc != 7) { std::cerr << "--fixture PATH NOTE FRAMES RATE ROOM\n"; return 2; }
    const int pitch = std::stoi(argv[3]);
    const auto frames = static_cast<std::uint32_t>(std::stoul(argv[4]));
    const double rate = std::stod(argv[5]);
    if (frames > 192000 * 2) return 2;
    mes::MarimbaEngine engine;
    mes::Parameters p; p.room = std::stod(argv[6]);
    if (!engine.set_parameters(p) || !engine.prepare(rate) || pitch < 36 || pitch > 96) return 2;
    engine.note_on(pitch, 72);
    const auto mono = render(engine, frames, 257);
    std::vector<float> stereo(static_cast<std::size_t>(frames) * 2);
    for (std::size_t index = 0; index < mono.size(); ++index) stereo[index * 2] = stereo[index * 2 + 1] = mono[index];
    std::ofstream stream(argv[2], std::ios::binary);
    stream.write(reinterpret_cast<const char*>(stereo.data()), static_cast<std::streamsize>(stereo.size() * sizeof(float)));
    return stream ? 0 : 2;
}
} // namespace

void* operator new(std::size_t bytes) {
    if (track_allocations) ++allocation_count;
    if (void* memory = std::malloc(bytes ? bytes : 1)) return memory;
    throw std::bad_alloc();
}
void* operator new[](std::size_t bytes) { return ::operator new(bytes); }
void operator delete(void* memory) noexcept { std::free(memory); }
void operator delete[](void* memory) noexcept { std::free(memory); }
void operator delete(void* memory, std::size_t) noexcept { std::free(memory); }
void operator delete[](void* memory, std::size_t) noexcept { std::free(memory); }

int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "--fixture") return fixture(argc, argv);
    test_silence_offsets_and_partitions();
    test_sample_rates_and_velocity();
    test_sustain_retrigger_stealing_panic();
    test_state_and_validation();
    test_process_allocations();
    std::cout << "MES native core: 5 test groups passed (" << checks << " checks); no audio/devices.\n";
    return 0;
}
