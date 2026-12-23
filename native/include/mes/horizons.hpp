#pragma once
#include <array>

namespace mes {
// Each zone points into immutable stereo 16-bit, 48 kHz source PCM mapped
// during preparation. A zero loopEnd marks a one-shot. The last included
// sustain frame interpolates into loopStart, exactly once per wrap.
struct HorizonZone {
    const unsigned char* pcm=nullptr;
    int frames=0,loopStart=0,loopEnd=0;
    double framesPerSecond=0;
};
enum Bank { Felt, Hammer, Bow, Air, Pipe, BankCount };
using HorizonBank=std::array<std::array<HorizonZone,85>,BankCount>;
struct StereoField {double mid=0,side=0;};
}
