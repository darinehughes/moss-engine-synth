#pragma once

#include "mes/horizons.hpp"
#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace mes {

// Stable parameter IDs for a future host adapter. Units match MES presets.
enum class Parameter : std::uint8_t { AttackMs = 0, Decay = 1, Brightness = 2, Mallet = 3, Room = 4, OutputDb = 5 };

struct Parameters {
    double attack_ms = 7.0;
    double decay = 1.0;
    double brightness = 1.0;
    double mallet = 1.0;
    double room = 1.0;
    double output_db = -18.0;
};

bool valid_parameters(const Parameters& parameters) noexcept;

// Explicit little-endian IEEE-754 binary64 values, magic MESM, version 1.
// Contains six parameters only: no notes, audio, device IDs, or process memory.
using ParameterState = std::array<std::uint8_t, 56>;
ParameterState encode_parameters(const Parameters& parameters) noexcept;
bool decode_parameters(const std::uint8_t* bytes, std::size_t size, Parameters& result) noexcept;

enum class EventType : std::uint8_t { NoteOn, NoteOff, Sustain, Panic, ParameterChange };

struct Event {
    std::uint32_t offset = 0;
    EventType type = EventType::NoteOn;
    int note = 60;
    int velocity = 72;
    int channel = 0;
    bool down = false;
    Parameter parameter = Parameter::AttackMs;
    double value = 7.0;
};

enum class Timbre { Marimba, Keys, Glass, Pad, Pluck, Bass, Reed, Tine, Organ, Choir, Bowed, Brass, Pulse,
    Nylon, Electric, Sitar, Handpan, Kalimba, Sax, Flute, Harmonica, Harp, Pizz, Tideglass, Velvet, Sanctuary, Undertow };
struct StringZone { const unsigned char* data=nullptr; int length=0, root=0; double hz=0; };
using StringBank = std::array<std::array<StringZone,61>,2>;

class MarimbaEngine {
public:
    static constexpr std::size_t voice_capacity = 16;
    static constexpr std::size_t event_capacity = 1024;

    // Allocate/reset while processing is stopped. Supports finite 44.1-192 kHz;
    // 44.1, 48, and 96 kHz are covered by the current console tests.
    bool prepare(double sample_rate = 48000.0, std::uint32_t maximum_block = 4096);
    bool set_parameters(const Parameters& parameters) noexcept;
    bool set_parameter(Parameter parameter, double value) noexcept;
    const Parameters& parameters() const noexcept { return parameters_; }
    double sample_rate() const noexcept { return sample_rate_; }
    std::size_t active_voice_count() const noexcept;
    bool peak_limited() const noexcept { return peak_limited_; }

    // All calls on an instance are serialized by its owner. These operations
    // allocate no memory and perform no locking, file, GUI, or device access.
    void set_timbre(Timbre value) noexcept {
        if (value >= Timbre::Marimba && value <= Timbre::Undertow) timbre_ = value;
    }
    void horizons(const HorizonBank& bank) noexcept { horizons_=bank; }
    void strings(const StringBank& bank) noexcept { strings_ = bank; }
    void bend(int channel, double semitones) noexcept;
    void note_on(int note, int velocity, int channel = 0) noexcept;
    void note_off(int note, int channel = 0) noexcept;
    void sustain(int channel, bool down) noexcept;
    void panic() noexcept;
    // Advance exactly one frame for the host-synced arrangement engine.
    float tick() noexcept { return maximum_block_ ? next_sample() : 0.f; }

    // Side for the frame just rendered by tick(). Legacy instruments are mono.
    float side() const noexcept {return side_;}
    // Planar float32 stereo. Events are already ordered by sample offset.
    // Offset==frames applies after the last sample; frames==0 can flush events.
    // Structural invalidity rejects the block before state changes; valid
    // writable outputs are silenced on rejection. Unsupported MIDI notes ignore.
    bool process(float* left, float* right, std::uint32_t frames,
                 const Event* events = nullptr, std::size_t event_count = 0) noexcept;

private:
    struct Note {
        Parameters parameters{};
        Timbre timbre{};
        double hz = 0;
        std::array<double,28> weights{},ratios{};
        double length=0;
        StringZone sample{};
        int pitch = 60, velocity = 72, channel = 0;
        std::uint64_t serial = 0;
        bool key_down = true;
        float frequency = 0, attack = 0, decay = 0;
        std::array<float, 5> angular{};
    };
    struct Voice {
        Note note{}, pending{};
        double phase_frames = 0, morph = 1;
        bool active = false, has_pending = false, releasing = false;
        std::uint64_t age = 0, release_at = 0;
        std::uint32_t release_frames = 1;
        float release_level = 1;
    };
    struct Smooth {
        double start = 0, target = 0;
        std::uint32_t elapsed = 0, length = 0;
        double value() const noexcept;
        double next() noexcept;
        void set(double value, std::uint32_t frames) noexcept;
        void reset(double value) noexcept;
    };
    static bool valid_note(int note, int channel) noexcept;
    static bool valid_event(const Event& event) noexcept;
    void apply(const Event& event) noexcept;
    Note make_note(int note, int velocity, int channel) noexcept;
    void start(Voice& voice, const Note& note) noexcept;
    float release_gain(const Voice& voice) const noexcept;
    void release(Voice& voice, bool steal = false) noexcept;
    bool finished(const Voice& voice) const noexcept;
    float voice_sample(Voice& voice) noexcept;
    float next_sample() noexcept;

    Parameters parameters_{};
    StringBank strings_{};
    HorizonBank horizons_{};
    float side_=0;
    Timbre timbre_{};
    std::array<Smooth, 16> bend_{};
    std::array<Voice, voice_capacity> voices_{};
    std::array<bool, 16> pedals_{};
    std::vector<float> room_;
    std::array<std::uint32_t, 3> taps_{};
    std::uint32_t room_frames_ = 0, room_position_ = 0, maximum_block_ = 0;
    std::uint32_t ramp_frames_ = 0, release_frames_ = 0, steal_frames_ = 0;
    std::uint64_t serial_ = 0, natural_frames_ = 0;
    double sample_rate_ = 48000.0;
    float limit_ = 0;
    bool peak_limited_ = false;
    Smooth gain_{}, wet_{};
};

} // namespace mes
