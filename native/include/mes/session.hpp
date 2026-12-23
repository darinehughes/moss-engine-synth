#pragma once
#include "mes/marimba.hpp"
#include <array>
#include <algorithm>
#include <cmath>
#include <cstring>

namespace mes::session {
enum Id { Attack, Decay, Brightness, Character, Room, Level, Voice, Arp, Circle,
          Division, Gate, Tempo, Echo, Feedback, Width, Bass, Harmony, Drums, Partner, Reply, Hybrid, Count };
using Values = std::array<double,Count>;
constexpr Values minimum{1,.25,0,0,0,-48,0,0,0,0,.1,40,0,0,0,0,0,0,0,0,0};
constexpr Values maximum{120,2.5,2,2,2,-6,22,3,8,2,.95,240,.8,.75,1,1,1,1,23,1,4};
constexpr Values defaults{7,1,1,1,1,-18,0,0,0,0,.65,96,0,.34,.75,.68,.55,.68,0,0,0};
constexpr bool list(unsigned id) {return (id>=Voice && id<=Division) || id==Partner || id==Reply || id==Hybrid;}
inline double normalized(unsigned id,double plain) noexcept {
    return (plain-minimum[id])/(maximum[id]-minimum[id]);
}
inline double plain(unsigned id,double normalized) noexcept {
    double value=minimum[id]+(maximum[id]-minimum[id])*std::clamp(normalized,0.,1.);
    return list(id)?std::round(value):value;
}
// The VST3 target is Windows x64, little endian IEEE-754. No struct padding or
// transient keyboard/transport state enters the byte stream.
static_assert(Hybrid==20 && Count==21, "Legacy parameter IDs and state offsets are permanent.");
using Bytes = std::array<unsigned char,8+Count*8>;
inline constexpr size_t stateBytes(unsigned version) noexcept {
    return version==1?56:version==2?168:version==3?176:0;
}
inline Bytes encode(const Values& settings) noexcept {
    static_assert(sizeof(double)==8);
    // A project with no hybrid layer remains readable by preview 0.2.
    const bool hybrid=settings[Hybrid]!=0;
    Bytes result{'M','E','S','M'};
    result[4]=hybrid?3:2;
    result[5]=static_cast<unsigned char>(hybrid?Count:Hybrid);
    std::memcpy(result.data()+8,settings.data(),sizeof(double)*result[5]);
    return result;
}
inline bool decode(const unsigned char* bytes,size_t size,Values& settings) noexcept {
    if(!bytes || size<8 || std::memcmp(bytes,"MESM",4)!=0) return false;
    Values copy=defaults;
    if(bytes[4]==1) {
        Parameters p;
        if(!decode_parameters(bytes,size,p)) return false;
        std::memcpy(copy.data(),bytes+8,48);
    } else {
        if(size!=stateBytes(bytes[4]) || bytes[6] || bytes[7] ||
           bytes[5]!=(bytes[4]==2?Hybrid:Count)) return false;
        std::memcpy(copy.data(),bytes+8,bytes[5]*sizeof(double));
        for(unsigned i=0;i<Count;++i)
            if(!std::isfinite(copy[i]) || copy[i]<minimum[i] || copy[i]>maximum[i] ||
               (list(i) && copy[i]!=std::round(copy[i]))) return false;
    }
    settings=copy;
    return true;
}
struct Frame { float left,right,bass,chords,drums; };
class Session {
public:
    bool prepare(double sampleRate, unsigned block);
    void horizons(const HorizonBank& bank) noexcept { lead_.horizons(bank); }
    void strings(const StringBank& bank) noexcept { lead_.strings(bank); chords_.strings(bank); }
    void panic() noexcept;
    void set(unsigned id,double value) noexcept;
    void note(int note,int velocity,int channel) noexcept;
    void pedal(int channel,bool down) noexcept;
    void bend(int channel,double semitones) noexcept { lead_.bend(channel,semitones); }
    void clock(double tempo, bool playing, bool ppqValid, double position) noexcept;
    Frame tick() noexcept;
    const Values& values() const noexcept {return p_;}
private:
    struct Key { int pitch,channel,velocity; bool down; };
    void silenceBand() noexcept;
    void finishPhrase(const Key& root) noexcept;
    void endReply() noexcept;
    void stopArp() noexcept;
    void pulse(std::int64_t index) noexcept;
    void drumStep(unsigned step,int style,double accent) noexcept;
    float drumAudio() noexcept;
    Values p_=defaults;
    MarimbaEngine lead_,bass_,chords_;
    std::array<Key,61*16> held_{};
    std::array<bool,16> pedals_{};
    std::array<int,4> harmony_{};
    std::array<int,4> phrase_{};
    Key replyRoot_{};
    int gestures_=0,replyStep_=-1,answer_=0;
    std::uint64_t frame_=0,lastGesture_=0;
    int size_=0,arpPitch_=-1,arpChannel_=0,bassPitch_=-1;
    std::int64_t last_=-1;
    double rate_=48000,ppq_=0,bpm_=96,hostBpm_=0,gateLeft_=0,chordLeft_=0,bassLeft_=0;
    double kick_=0,snare_=0,hat_=0,kickPhase_=0,decay_[3]{},smooth_=0;
    std::uint32_t noise_=1;
    bool playing_=false,aligned_=false;
    std::vector<float> delay_;
    unsigned write_=0,filled_=0;
    double delayFrames_=0;
    Values gain_=defaults;
};
}
