#pragma once
// See synth_workshop/travelling_voices.py for the corresponding standalone DSP.
#include "mes/marimba.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
namespace mes::travelling {
constexpr double pi=3.141592653589793;
template<class Note>
void prepare(Note& n) noexcept {
    const auto t=n.timbre;
    const auto& p=n.parameters;
    const double touch=n.velocity/127.;
    if(t>=Timbre::Nylon && t<=Timbre::Sitar) {
        const bool electric=t==Timbre::Electric,sitar=t==Timbre::Sitar;
        const double point=(electric?.27:.34)-.11*p.mallet;
        const double stiffness=electric?.00008:sitar?.00021:.000028;
        n.length=(electric?2.35:sitar?1.55:1.08)*p.decay*std::pow(261.6256/n.hz,.21);
        for(int h=1;h<=14;++h) {
            n.ratios[h]=h*std::sqrt((1+stiffness*h*h)/(1+stiffness));
            double w=std::sin(pi*h*point)/std::sin(pi*point)/std::pow(h,sitar?1.32:electric?1.46:1.75);
            if(h>1) w*=p.brightness*(.28+.72*touch);
            if(electric) w*=std::sin(h*.48)/std::sin(.48);
            else if(sitar && h>1) w*=1.3;
            n.weights[h]=w;
        }
    } else if(t==Timbre::Sax || t==Timbre::Harmonica) {
        for(int h=1;h<=11;++h) {
            const double filter=(h*n.hz-860)/390;
            const double gain=t==Timbre::Sax?(.33+.77*std::exp(-.5*filter*filter))/std::pow(h,.58):
                                                 (h%2?1.:.68)/std::pow(h,.72);
            n.weights[h]=gain*(h==1?1:p.brightness*(.3+.7*touch));
        }
    }
}
inline double read(const StringZone& sample,int index) noexcept {
    std::int16_t value=0;
    if(index>=0 && index<sample.length) std::memcpy(&value,sample.data+2*index,2);
    return value/32768.;
}
template<class Note>
double sample(const Note& n,double t,double clock,double theta,double rate) noexcept {
    const auto& p=n.parameters;
    const auto voice=n.timbre;
    const double b=p.brightness,c=p.mallet,d=p.decay,touch=n.velocity/127.;
    const double top=std::min(20500.,rate*.475)/1.12246204831;
    double y=0;
    if(voice>=Timbre::Harp) {
        const auto& zone=n.sample;
        if(!zone.data) return 0.;
        const double position=std::min(clock*48000*n.hz/zone.hz,double(zone.length));
        const int i=int(position);
        const double fraction=position-i;
        auto at=[&](int index) {
            return (1-fraction)*read(zone,index)+fraction*read(zone,index+1);
        };
        const double direct=at(i);
        const double mellow=.5*direct+.25*(at(std::max(0,i-3))+at(std::min(zone.length,i+3)));
        const double shade=b*(.18+.32*touch);
        const bool harp=voice==Timbre::Harp;
        const double tone=(mellow+shade*(direct-mellow))*std::exp(-t*std::max(0.,1/d-1)*(harp?.9:3.2));
        return 1.25*tone+.095*c*(.6+.4*touch)*std::sin(theta)*std::exp(-t/((harp?1.6:.24)*d));
    }
    if(voice<=Timbre::Sitar) {
        if(voice==Timbre::Electric) theta+=std::min(1.1,n.hz*.0018)*touch*(1-std::exp(-t/.055));
        for(int h=1;h<=14 && n.ratios[h]*n.hz<top;++h)
            y+=n.weights[h]*std::sin(n.ratios[h]*theta)*std::exp(-t*(1+.045*h*h)/n.length);
        if(voice==Timbre::Sitar) {
            double buzz=b*c*touch*std::exp(-t/(.29*d));
            y+=(.22*std::sin(5.01*theta)+.14*std::sin(7.02*theta))*buzz;
            double ring=(1-std::exp(-t/.072))*std::exp(-t/(2.3*d));
            return .51*(y+ring*(.26*std::sin(1.499*theta)+.19*std::sin(2.004*theta)));
        }
        if(voice==Timbre::Electric) return .41*y;
        return .69*y+(.12*std::sin(2*pi*104*t)+.08*std::sin(2*pi*209*t))*std::exp(-t/.068)*touch;
    }
    if(voice==Timbre::Handpan || voice==Timbre::Kalimba) {
        struct Mode {double ratio,level,seconds;};
        constexpr Mode dome[]={{1,.68,1.64},{1.997,.22,1.12},{2.003,.18,1.03},
                                {3.01,.26,.69},{4.29,.075,.094},{5.54,.042,.032}};
        constexpr Mode tine[]={{1,.71,.62},{2.008,.11,.19},{5.93,.41,.085},{8.21,.13,.041}};
        auto metal=[&](const auto& modes) {
            for(auto m:modes) {
                double color=m.ratio==1?1:b*(.3+.7*touch)*(.32+.68*c);
                y+=m.level*color*std::sin(m.ratio*theta)*std::exp(-t/(m.seconds*d));
            }
        };
        if(voice==Timbre::Handpan) metal(dome); else metal(tine);
        return y;
    }
    const double opening=1-std::exp(-t/(.23*d));
    const double shimmer=opening*std::sin(2*pi*(4.65+.44*touch)*t);
    theta+=std::min(.29,n.hz*.0006)*c*shimmer;
    if(voice==Timbre::Flute) {
        double cloud=0;
        for(auto r:{2.847,3.151,3.793,4.159,5.285,5.43}) cloud+=std::sin(r*theta);
        const double air=(.02+.07*std::exp(-t/.082))*c*cloud;
        const double body=.66*std::sin(theta)+(.09+.21*opening)*touch*b*std::sin(2*theta);
        return (body+.046*b*std::sin(3*theta)+air)*(.965+.035*shimmer);
    }
    const bool sax=voice==Timbre::Sax;
    if(sax) theta-=std::min(1.65,n.hz*.0035)*c*(1-std::exp(-t/.04));
    for(int h=1;h<=11 && n.hz*h*1.005<top;++h)
        y+=n.weights[h]*(sax?std::sin(h*theta+.17*h*h):
                         .55*std::sin(h*theta)+.45*std::sin(h*theta*(1+.0017*c)));
    return y*(.86+.14*opening+.14*touch*std::exp(-t/(.11*d)))*(sax?.71:.52);
}
}
