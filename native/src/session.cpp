#include "mes/session.hpp"
#include <new>

namespace mes::session {
namespace {
struct Pattern {
    int ticks, chords, bass[8];
    double gate, bassGate;
    Timbre instrument;
    int seventh, key, scale[7], kick[16], snare[16], top[16];
};
#include "circles.inc"
constexpr double tau=6.283185307179586;
int mod(std::int64_t n,int base) noexcept {return int((n%base+base)%base);}
}

bool Session::prepare(double rate, unsigned block) {
    if(!lead_.prepare(rate,block) || !bass_.prepare(rate,block) || !chords_.prepare(rate,block)) return false;
    try {delay_.assign(unsigned(rate*2)+2,0.f);} catch(const std::bad_alloc&) {return false;}
    rate_=rate;
    bass_.set_timbre(Timbre::Bass);
    bass_.set_parameters({5,1,.85,.8,.12,-18});
    chords_.set_parameters({8,1,.8,1,.28,-21});
    decay_[0]=std::exp(-1/(.15*rate)); decay_[1]=std::exp(-1/(.085*rate));
    decay_[2]=std::exp(-1/(.028*rate));
    smooth_=1-std::exp(-1/(.012*rate));
    gain_=p_;
    panic();
    return true;
}

void Session::panic() noexcept {
    lead_.panic(); bass_.panic(); chords_.panic(); pedals_.fill(false);
    frame_=lastGesture_=0;gestures_=answer_=0;replyStep_=-1;
    size_=0; arpPitch_=bassPitch_=-1; harmony_.fill(0);
    kick_=snare_=hat_=kickPhase_=0; noise_=1;
    gateLeft_=chordLeft_=bassLeft_=0;
    write_=filled_=0; last_=-1; ppq_=0; aligned_=playing_=false;
    hostBpm_=0; bpm_=p_[Tempo]; delayFrames_=.75*60*rate_/bpm_;
}

void Session::finishPhrase(const Key& root) noexcept {
    stopArp();
    if(p_[Circle] && p_[Reply] && gestures_>=3 && frame_-lastGesture_<rate_*4) {
        replyRoot_=root;replyStep_=0;
    } else silenceBand();
}
void Session::endReply() noexcept {
    if(answer_) chords_.note_off(answer_,1);
    answer_=0;replyStep_=-1;
}
void Session::silenceBand() noexcept {
    if(bassPitch_>=0) bass_.note_off(bassPitch_);
    bassPitch_=-1;
    for(int& pitch:harmony_) { if(pitch) chords_.note_off(pitch); pitch=0; }
    chordLeft_=bassLeft_=0;
}
void Session::stopArp() noexcept {
    if(arpPitch_>=0) lead_.note_off(arpPitch_,arpChannel_);
    arpPitch_=-1;
    gateLeft_=0;
}
void Session::set(unsigned id,double value) noexcept {
    if(id>=Count || !std::isfinite(value)) return;
    value=std::clamp(value,minimum[id],maximum[id]);
    if(list(id)) value=std::round(value);
    if(value==p_[id]) return;
    if(id==Arp) {
        stopArp();
        for(int i=0;i<size_;++i) {
            const auto& k=held_[i];
            if(!p_[Arp]) lead_.note_off(k.pitch,k.channel);
            if(!value) lead_.note_on(k.pitch,k.velocity,k.channel);
        }
    }
    if(id==Circle || (id==Reply && !value && replyStep_>=0)) {
        endReply();silenceBand();gestures_=0;
    }
    p_[id]=value;
    if(id<=Level) lead_.set_parameter(mes::Parameter(id),value);
    if(id==Voice || id==Hybrid) {
        const int selected=p_[Hybrid]?int(Timbre::Tideglass)+int(p_[Hybrid])-1:int(p_[Voice]);
        lead_.set_timbre(Timbre(selected));
    }
    if(id==Tempo && !hostBpm_) bpm_=value;
}
void Session::note(int pitch,int velocity,int channel) noexcept {
    if(pitch<36 || pitch>96 || channel<0 || channel>15 || velocity<0 || velocity>127) return;
    const auto root=held_[0];
    int i=0;
    while(i<size_ && (held_[i].pitch!=pitch || held_[i].channel!=channel)) ++i;
    if(!velocity && i==size_) return;
    if(i<size_) {
        if(!velocity && pedals_[channel]) {held_[i].down=false; return;}
        for(int j=i+1;j<size_;++j) held_[j-1]=held_[j];
        --size_;
    }
    if(!velocity) {
        if(!p_[Arp]) lead_.note_off(pitch,channel);
        if(!size_) finishPhrase(root);
        return;
    }
    const bool reclaim=replyStep_>=0;
    if(reclaim) {endReply();gestures_=0;}
    if(!size_ && !aligned_ && !reclaim) {ppq_=0;last_=-1;}
    if(frame_-lastGesture_>rate_*2) gestures_=0;
    if(!gestures_ || frame_-lastGesture_>rate_*.03) {
        for(int j=0;j<3;++j) phrase_[j]=phrase_[j+1];
        phrase_[3]=pitch;gestures_=std::min(4,gestures_+1);lastGesture_=frame_;
    }
    i=size_++;
    while(i && held_[i-1].pitch>pitch) {held_[i]=held_[i-1]; --i;}
    held_[i]={pitch,channel,velocity,true};
    if(!p_[Arp]) lead_.note_on(pitch,velocity,channel);
}
void Session::pedal(int channel,bool down) noexcept {
    if(channel<0 || channel>15 || pedals_[channel]==down) return;
    pedals_[channel]=down;
    if(down) return;
    const int previous=size_;
    const auto root=held_[0];
    int keep=0;
    for(int i=0;i<size_;++i) {
        const auto k=held_[i];
        if(k.channel==channel && !k.down) {
            if(!p_[Arp]) lead_.note_off(k.pitch,k.channel);
        } else held_[keep++]=k;
    }
    size_=keep;
    if(previous && !size_) finishPhrase(root);
}
void Session::clock(double tempo,bool playing,bool ppqValid,double position) noexcept {
    if(playing_ && !playing) panic();
    playing_=playing;
    hostBpm_=std::isfinite(tempo) && tempo>=20 && tempo<=400 ? tempo : 0;
    bpm_=hostBpm_?hostBpm_:p_[Tempo];
    aligned_=playing && ppqValid && std::isfinite(position) && std::abs(position)<1.e12;
    if(aligned_) {
        if(std::abs(position-ppq_)>.01) {stopArp();endReply();silenceBand();}
        ppq_=position;
    }
}
void Session::drumStep(unsigned step,int style,double accent) noexcept {
    const auto& pattern=circles[style-1];
    if(pattern.kick[step]) {kick_=pattern.kick[step]*accent/127; kickPhase_=0;}
    if(pattern.snare[step]) snare_=pattern.snare[step]*accent/127;
    if(pattern.top[step]) hat_=pattern.top[step]*accent/127;
}
float Session::drumAudio() noexcept {
    if(kick_+hat_+snare_<1.e-7) return 0;
    kickPhase_+=tau*(49+95*kick_*kick_*kick_)/rate_;
    noise_=1664525u*noise_+1013904223u;
    const double noise=(noise_>>8)/8388608.-1;
    const double signal=.24*kick_*std::sin(kickPhase_)+(.12*snare_+.061*hat_)*noise;
    kick_*=decay_[0];snare_*=decay_[1];hat_*=decay_[2];
    return float(signal);
}
void Session::pulse(std::int64_t index) noexcept {
    if(!size_ && replyStep_<0) return;
    const int division=p_[Division]==0?2:p_[Division]==1?1:4;
    if(size_ && p_[Arp] && index%division==0) {
        stopArp();
        int slot=mod(index/division,size_);
        if(p_[Arp]==2) slot=size_-1-slot;
        if(p_[Arp]==3 && size_>1) slot=size_-1-std::abs(mod(index/division,2*(size_-1))-(size_-1));
        const auto& k=held_[slot];
        arpPitch_=k.pitch;arpChannel_=k.channel;
        lead_.note_on(k.pitch,k.velocity,k.channel);
        gateLeft_=division*.25*p_[Gate];
    }
    if(!p_[Circle]) return;
    const auto& pattern=circles[int(p_[Circle])-1];
    const int step=mod(index,2*pattern.ticks);
    const auto& k=size_?held_[0]:replyRoot_;
    if(replyStep_>=0) {
        if(replyStep_>=2*pattern.ticks) {endReply();silenceBand();gestures_=0;return;}
        // Give the player's contour back in reverse order, then resolve home.
        // Only external key gestures enter phrase_. Channel 1 isolates the reply.
        if(replyStep_%4==0) {
            if(answer_) chords_.note_off(answer_,1);
            const int gesture=replyStep_/4;
            const int shape=gesture>=2?0:phrase_[2-gesture]-phrase_[3];
            int home=60+k.pitch%12;
            int target=home+std::clamp(shape,-7,7);
            int best=home;
            for(int pitch=53;pitch<=82;++pitch) for(int n:pattern.scale)
                if(mod(pitch-pattern.key,12)==n && std::abs(pitch-target)<std::abs(best-target)) best=pitch;
            answer_=best;
            chords_.set_timbre(p_[Partner] ? Timbre(int(p_[Partner])-1) : pattern.instrument);
            chords_.note_on(answer_,std::min(92,46+k.velocity/3),1);
        } else if(replyStep_%4==3 && answer_) {chords_.note_off(answer_,1);answer_=0;}
        ++replyStep_;
    }
    drumStep(step,int(p_[Circle]),.55+.45*k.velocity/127.);
    if(step%2) return;
    const int tick=step/2;
    // The lowest held key sets the root. Held chord tones override the supplied
    // diatonic voicing, so a player can explicitly lead the harmony.
    int degree=0;
    for(int i=0;i<7;++i)
        if(pattern.scale[i]==mod(k.pitch-pattern.key,12)) degree=i;
    auto interval=[&](int offset) {
        int d=degree+offset;
        return pattern.scale[d%7]+12*(d/7)-pattern.scale[degree];
    };
    const int base=48+k.pitch%12;
    int notes[]{base,base+interval(2),base+interval(4),base+interval(6)};
    int total=3+pattern.seventh;
    if(size_>=2) {
        total=std::min(4,size_);
        for(int i=0;i<total;++i) notes[i]=base+mod(held_[i].pitch-k.pitch,12);
    }
    if(pattern.chords&(1<<tick)) {
        for(int& pitch:harmony_) {if(pitch) chords_.note_off(pitch);pitch=0;}
        chords_.set_timbre(p_[Partner] ? Timbre(int(p_[Partner])-1) : pattern.instrument);
        for(int i=0;i<total;++i) {
            harmony_[i]=notes[i];chords_.note_on(notes[i],35+k.velocity/3);
        }
        chordLeft_=pattern.gate;
    }
    const int move=pattern.bass[tick];
    if(move>=0) {
        if(bassPitch_>=0) bass_.note_off(bassPitch_);
        bassPitch_=36+notes[move%total]%12;
        bass_.note_on(bassPitch_,45+k.velocity/2);
        bassLeft_=pattern.bassGate;
    }
}
Frame Session::tick() noexcept {
    ++frame_;
    const double delta=bpm_/(60*rate_);
    if(arpPitch_>=0 && gateLeft_<=0) stopArp();
    if(bassPitch_>=0 && bassLeft_<=0) {bass_.note_off(bassPitch_);bassPitch_=-1;}
    if(harmony_[0] && chordLeft_<=0) {
        for(int& n:harmony_) {if(n) chords_.note_off(n);n=0;}
    }
    const auto step=std::int64_t(std::floor(ppq_*4+delta*2));
    if(last_!=step) {pulse(step);last_=step;}
    ppq_+=delta;gateLeft_-=delta;chordLeft_-=delta;bassLeft_-=delta;
    for(int i=Echo;i<=Drums;++i) gain_[i]+=smooth_*(p_[i]-gain_[i]);
    const float lead=lead_.tick();
    Frame frame{lead+lead_.side(),lead-lead_.side(),float(bass_.tick()*gain_[Bass]),float(chords_.tick()*gain_[Harmony]),float(drumAudio()*gain_[Drums])};
    // Fractional stereo taps with time smoothing for host tempo automation.
    const double target=std::min(.75/delta, double(delay_.size()-2));
    delayFrames_+=smooth_*(target-delayFrames_);
    auto tap=[&](double frames) {
        const unsigned n=unsigned(frames);
        if(filled_<=n) return 0.;
        const auto i=(write_+delay_.size()-n)%delay_.size();
        const auto j=i?i-1:delay_.size()-1;
        return delay_[i]+(frames-n)*(delay_[j]-delay_[i]);
    };
    const double left=tap(delayFrames_);
    const double right=tap(delayFrames_*(1.-gain_[Width]/3));
    const double feedback=lead+gain_[Feedback]*(left+right)*.5;
    delay_[write_]=std::abs(feedback)<1.e-14?0.f:float(feedback);
    if(++write_==delay_.size()) write_=0;
    if(filled_<delay_.size()) ++filled_;
    frame.left+=float(gain_[Echo]*left);frame.right+=float(gain_[Echo]*right);
    return frame;
}
} // namespace mes::session
