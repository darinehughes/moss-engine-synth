#pragma once
#include "mes/marimba.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>

namespace mes::horizons {
// Mirrors synth_workshop/horizon_voice.py. The sample clock follows the pitch
// wheel. Envelope movement follows elapsed seconds even through a held bend.
constexpr double tau=6.283185307179586;
struct Score {
    Bank first,second;
    int shift;
    double rise,strength,spread,partial;
};
constexpr Score scores[]={
    {Felt,Bow,0,.89,1.04,.00150,2.},
    {Bow,Air,12,1.45,.68,.00255,3.},
    {Pipe,Felt,12,.24,.85,.00097,4.},
    {Air,Bow,-12,1.22,1.02,.00189,2.}
};
inline StereoField read(const HorizonZone& zone,double clock) noexcept {
    if(!zone.pcm || zone.frames<=0) return {};
    double x=clock*zone.framesPerSecond;
    if(zone.loopEnd) {
        if(x>=zone.loopEnd) x=zone.loopStart+std::fmod(x-zone.loopStart,zone.loopEnd-zone.loopStart);
    } else if(x>=zone.frames) return {};
    const int i=std::min(int(x),(zone.loopEnd?zone.loopEnd:zone.frames)-1);
    const int j=zone.loopEnd && i+1==zone.loopEnd?zone.loopStart:std::min(i+1,zone.frames-1);
    std::int16_t a[2],b[2];
    std::memcpy(a,zone.pcm+4*i,4);
    std::memcpy(b,zone.pcm+4*j,4);
    const double left=a[0]+(x-i)*(b[0]-a[0]),right=a[1]+(x-i)*(b[1]-a[1]);
    return {(left+right)/65536.,(left-right)/65536.};
}
template<class Note>
StereoField sample(const Note& n,const HorizonBank& zones,double t,double clock,double morph) noexcept {
    const auto& p=n.parameters;
    const auto& score=scores[int(n.timbre)-int(Timbre::Tideglass)];
    const double touch=n.velocity/127., color=p.brightness, depth=morph*.5;
    auto direct=read(zones[score.first][n.pitch-24],clock);
    if(score.first==Felt) {
        const auto loud=read(zones[Hammer][n.pitch-24],clock);
        direct.mid=n.weights[0]*direct.mid+n.weights[1]*loud.mid;
        direct.side=n.weights[0]*direct.side+n.weights[1]*loud.side;
    }
    const auto layer=read(zones[score.second][n.pitch+score.shift-24],clock);
    const double theta=(tau*n.hz)*clock;
    const double motion=(tau*(.064+.0013*(n.pitch%12))/p.decay)*t+n.pitch*.73;
    const double bloom=1-std::exp(-t/(score.rise*p.decay));
    const double opening=1-std::exp(-t/(p.attack_ms*.001));
    const double breath=.82+.18*std::sin(motion);
    const double swelled=score.second==Felt?.55+.45*bloom:.14+.86*bloom;
    const double blend=score.strength*(.7+.3*touch)*swelled*breath;
    const double drift=theta*score.spread+.43*std::sin(1.73*motion);
    double body=.207*std::sin(theta);
    if(n.timbre==Timbre::Undertow && n.hz>=125) body+=.119*std::sin(.5*theta);
    const double halo=(.19+.81*bloom)*(.79+.21*std::cos(.81*motion));
    const double top=.054*color*(.5+.5*touch)*std::sin(score.partial*theta+.55*std::sin(motion));
    const double synthMid=body+.215*std::sin(theta)*std::cos(drift)+top;
    const double synthSide=.208*std::cos(theta)*std::sin(drift)+.049*color*std::cos(2*theta+.78*motion);
    const double primary=1.36-.83*depth,gain=opening*(1.22-.26*touch);
    return {gain*(direct.mid*primary+depth*(blend*layer.mid+halo*synthMid)),
            gain*(direct.side*primary+depth*(blend*layer.side+halo*synthSide))};
}
}
