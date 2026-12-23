#pragma once
// Transcribed from the live MESI formulas in realtime.py, palette.py and
// expanded_voices.py. Oscillator time can bend independently of articulation.
#include "mes/marimba.hpp"
#include "travelling.hpp"
#include <algorithm>
#include <cmath>

namespace mes::tone {
constexpr double tau = 6.283185307179586;
constexpr double releaseSeconds[]{.2,.35,.4,1.2,.25,.25,.4,.38,.16,.85,.65,.24,.28,
                                  .34,.29,.52,.60,.26,.15,.25,.12,.65,.20,1.15,1.48,1.32,1.65};
inline bool held(Timbre t) noexcept {
    return t >= Timbre::Tideglass || t == Timbre::Pad || (t >= Timbre::Organ && t <= Timbre::Pulse)
        || (t >= Timbre::Sax && t <= Timbre::Harmonica);
}

template<class Note>
void prepare(Note& n) noexcept {
    if(n.timbre>=Timbre::Nylon) {travelling::prepare(n);return;}
    const double b=n.parameters.brightness, c=n.parameters.mallet;
    if (n.timbre==Timbre::Choir) {
        for (int h=1; h<=28; ++h) {
            auto resonance=[&](double hzCenter,double width) {
                const double distance=(n.hz*h-hzCenter)/width;
                return std::exp(-.5*distance*distance);
            };
            const double weight=resonance(350+225*c,180)+.65*resonance(900+500*c,280)+.35*resonance(2500+175*c,420);
            n.weights[h-1]=.14/h+b*weight/std::sqrt(double(h));
        }
    }
    if (n.timbre==Timbre::Bowed)
        for (int h=1;h<=16;++h)
            n.weights[h-1]=(h==1?1:b)*std::exp(-h/(4+5*b))/std::pow(h,.85);
    if (n.timbre==Timbre::Pulse)
        for (int h=1;h<=24;++h)
            n.weights[h-1]=4/tau*std::exp(-h/(2.5+8*b))/h;
}

struct Mode { double ratio,gain,decay; };
constexpr Mode keys[]={{1,1,2.65},{2,.21,1.45},{3,.065,.8},{4,.018,.45}};
constexpr Mode glass[]={{1,1,3.2},{2.756,.17,1.7},{5.404,.035,.9},{8.933,.008,.45}};
constexpr Mode pluck[]={{1,1,1.5},{2,.38,.8},{3,.20,.4},{4,.09,.22},{5,.04,.13},{7,.015,.08}};
constexpr Mode bass[]={{1,1,2.8},{2,.20,.7},{3,.08,.3},{4,.025,.15}};
constexpr Mode reed[]={{1,1,5},{3,.27,4},{5,.11,3},{7,.045,2},{9,.02,1}};
constexpr Mode stops[]={{.5,.24,0},{1,.62,0},{1.5,.14,0},{2,.22,0},{3,.16,0},{4,.12,0},{6,.06,0}};

template<class Note>
float sample(const Note& n, double t, double phaseTime, double rate) noexcept {
    const auto& p=n.parameters;
    const double b=p.brightness,c=p.mallet,d=p.decay,attack=p.attack_ms*.001;
    const double angle=tau*n.hz*phaseTime, theta=angle+.4;
    const double top=std::min(21000.,rate*.475)/1.12246204831;
    const double touch=.35+.65*n.velocity/127.;
    auto fade=[&](double time) {return .5-.5*std::cos(.5*tau*std::min(1.,t/time));};
    auto modes=[&](const auto& partials,bool articulated) {
        double value=0.;
        for (auto m:partials) {
            if (m.ratio*n.hz>=top) continue;
            const double speed=(!articulated || m.ratio==1)?1.:.65+.35*c;
            value+=m.gain*(m.ratio==1?1:b)*std::sin(m.ratio*angle+.4)*std::exp(-t*speed/(m.decay*d));
        }
        return value;
    };
    double y=0.;
    switch (n.timbre) {
    case Timbre::Keys: y=modes(keys,false)*fade(.006)/1.294; break;
    case Timbre::Glass: y=modes(glass,false)*fade(.003)/1.213; break;
    case Timbre::Pluck: y=modes(pluck,true)/2.45; break;
    case Timbre::Bass: y=modes(bass,true)/1.61; break;
    case Timbre::Reed: y=modes(reed,true)*(.94+.06*std::sin(tau*.73*t))/1.89; break;
    case Timbre::Pad: {
        constexpr double levels[]={1,.115,.065,.022,.012};
        for (int h=1;h<=5;++h) {
            const double offset=.4+.045*std::sin(tau*(.045+h*.002)*t+.4);
            y+=levels[h-1]*(h==1?1:b)*(.32*std::sin(angle*h*.99885+offset)
                +.36*std::sin(angle*h+offset)+.32*std::sin(angle*h*1.00091+offset));
        }
        return float(y*fade(attack)*(.83+.12*std::sin(tau*.031*t+.4)+.05*std::sin(tau*.077*t+.2))/1.214);
    }
    case Timbre::Tine: {
        double fm=std::clamp((top/n.hz-1)/12,0.,2.6)*b*.5*(.2+.4*c)*touch*std::exp(-t/(.16*d));
        y=.82*std::sin(theta+fm*std::sin(2*theta))*std::exp(-t/(2.4*d));
        if (3*n.hz<top) y+=.1*b*touch*std::sin(3*theta)*std::exp(-t/(.42*d));
        if (7*n.hz<top) y+=.04*b*touch*std::sin(7*theta)*std::exp(-t/(.06*d));
        break;
    }
    case Timbre::Organ:
        for (auto m:stops)
            if (m.ratio*n.hz<top) y+=m.gain*(m.ratio<=1?1:b*(.3+.35*c))*std::sin(m.ratio*theta);
        y=(y+.14*touch*std::sin(2*theta)*std::exp(-t/(.075*d)))/1.65;
        break;
    case Timbre::Choir: {
        const double drift=.045*std::sin(tau*.17*t/d);
        for (int h=1;h<=28 && n.hz*h<top;++h) y+=n.weights[h-1]*std::sin(h*(theta+drift));
        y*=(.94+.06*std::sin(tau*.43*t))/2.7;
        break;
    }
    case Timbre::Bowed: {
        const double detune=.0005+.001*c;
        for (int h=1;h<=16 && n.hz*h*(1+detune)<top;++h)
            y+=n.weights[h-1]*std::sin(h*theta)*std::cos(h*theta*detune);
        y*=(1+.6*touch*std::exp(-t/(.12*d)))/1.8;
        break;
    }
    case Timbre::Brass: {
        const double cutoff=2+3*b+(3+3.5*c)*b*touch*(1-std::exp(-t/.025))*std::exp(-t/(.28*d));
        for (int h=1;h<=24 && n.hz*h<top;++h)
            y+=std::exp(-h*h/(cutoff*cutoff))*std::sin(h*theta)/h;
        y*=(.72+.28*std::exp(-t/(.4*d)))/1.8;
        break;
    }
    case Timbre::Pulse: {
        const double duty=.5*tau*(.22+.06*c+.10*std::sin(tau*(.12+.22*c)*t/d));
        for (int h=1;h<=24 && n.hz*h<top;++h)
            y+=n.weights[h-1]*std::sin(h*duty)*std::cos(h*(theta-duty));
        y*=1.25;
        break;
    }
    default: y=travelling::sample(n,t,phaseTime,theta,rate);break;
    }
    return float(y*(1-std::exp(-t/attack)));
}
} // namespace mes::tone
