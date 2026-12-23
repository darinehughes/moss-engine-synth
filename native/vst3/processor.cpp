#include "public.sdk/source/vst/vstaudioeffect.h"
#include "public.sdk/source/vst/vsteditcontroller.h"
#include "public.sdk/source/main/pluginfactory.h"
#include "pluginterfaces/base/ibstream.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "controls.hpp"
#include "strings.hpp"
#include "horizon_resources.hpp"
#include "pluginterfaces/vst/ivstprocesscontext.h"
#include "pluginterfaces/vst/ivstmidicontrollers.h"
#include "mes/state_exchange.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
const FUID processorId(0xA57C9341,0xCE564229,0x93484909,0x548E3401);
const FUID controllerId(0xA57C9341,0xCE564229,0x93484909,0x548E3402);
using namespace mes::session;
bool readState(IBStream* s,Values& p) {
    Bytes bytes{};
    auto read=[&](int32 start,int32 count) {
        int32 n=0;
        return s && s->read(bytes.data()+start,count,&n)==kResultOk && n==count;
    };
    if(!read(0,8)) return false;
    const int32 size=int32(stateBytes(bytes[4]));
    return size>8 && read(8,size-8) && decode(bytes.data(),size,p);
}
struct Change {
    int32 offset;
    ParamID id;
    double value;
    int pitch,velocity,channel;
};
constexpr ParamID midiNote=200;

class Processor final : public AudioEffect {
    Session engine;
    mes::StateMailbox<Count> state{defaults};
    std::uint64_t appliedVersion=0;
    std::array<Change,1024> changes{};
    void apply(const Change& e) noexcept {
        if(e.id==midiNote) engine.note(e.pitch,e.velocity,e.channel);
        else if(e.id>=116) engine.bend(int(e.id)-116,4*e.value-2);
        else if(e.id>=100) engine.pedal(int(e.id)-100,e.value>=.5);
        else engine.set(e.id,plain(e.id,e.value));
    }

    template<class T> void render(ProcessData& d,size_t count,bool overflow) noexcept {
        T* left[4]{},*right[4]{};
        bool split[4]{};
        for(int i=0;i<4 && i<d.numOutputs && d.outputs;++i) {
            auto& bus=d.outputs[i];
            T** channels=nullptr;
            if constexpr(sizeof(T)==4) channels=bus.channelBuffers32;
            else channels=bus.channelBuffers64;
            if(bus.numChannels!=2 || !channels || !channels[0] || !channels[1]) continue;
            left[i]=channels[0];right[i]=channels[1];
            split[i]=i>0 && getAudioOutput(i)->isActive();
            bus.silenceFlags=overflow || (i>0 && !split[i]) ? 3 : 0;
        }
        if(overflow) {
            engine.panic();
            for(int b=0;b<4;++b) if(left[b]) {
                std::fill_n(left[b],d.numSamples,T{});std::fill_n(right[b],d.numSamples,T{});
            }
            return;
        }
        size_t change=0;
        for(int32 i=0;i<d.numSamples;++i) {
            while(change<count && changes[change].offset==i) apply(changes[change++]);
            auto f=engine.tick();
            const float stems[]{0,f.bass,f.chords,f.drums};
            float folded=0;
            for(int b=1;b<4;++b) {
                if(!split[b]) folded+=stems[b];
                if(left[b]) left[b][i]=right[b][i]=split[b]?stems[b]:0.f;
            }
            if(left[0]) {
                left[0][i]=std::clamp(f.left+folded,-.5011872f,.5011872f);
                right[0][i]=std::clamp(f.right+folded,-.5011872f,.5011872f);
            }
        }
        while(change<count) apply(changes[change++]);
    }
public:
    Processor() {
        setControllerClass(controllerId);
        processContextRequirements.needTempo().needTransportState().needProjectTimeMusic();
    }
    static FUnknown* create(void*) {return static_cast<IAudioProcessor*>(new Processor);}
    tresult PLUGIN_API initialize(FUnknown* c) override {
        auto result=AudioEffect::initialize(c);
        if(result!=kResultOk) return result;
        addAudioOutput(STR16("Stereo"),SpeakerArr::kStereo);
        addAudioOutput(STR16("Bass"),SpeakerArr::kStereo,kAux,0);
        addAudioOutput(STR16("Chords"),SpeakerArr::kStereo,kAux,0);
        addAudioOutput(STR16("Drums"),SpeakerArr::kStereo,kAux,0);
        addEventInput(STR16("MIDI"),16);
        return kResultOk;
    }
    tresult PLUGIN_API setBusArrangements(SpeakerArrangement*,int32 ni,SpeakerArrangement* out,int32 no) override {
        if(ni!=0 || no<1 || no>4 || !out) return kResultFalse;
        for(int i=0;i<no;++i) if(out[i]!=SpeakerArr::kStereo) return kResultFalse;
        return kResultOk;
    }
    tresult PLUGIN_API canProcessSampleSize(int32 size) override {
        return size==kSample32 || size==kSample64 ? kResultOk : kResultFalse;
    }
    tresult PLUGIN_API setupProcessing(ProcessSetup& s) override {
        if(canProcessSampleSize(s.symbolicSampleSize)!=kResultOk || s.maxSamplesPerBlock<0 ||
           s.maxSamplesPerBlock>16384 || !mes::resources::load(engine) ||
           !mes::resources::loadHorizons(engine) || !engine.prepare(s.sampleRate,std::max(1,s.maxSamplesPerBlock)))
            return kResultFalse;
        return AudioEffect::setupProcessing(s);
    }
    tresult PLUGIN_API setProcessing(TBool on) override {if(!on) engine.panic();return kResultOk;}
    tresult PLUGIN_API setActive(TBool on) override {if(!on) engine.panic();return AudioEffect::setActive(on);}
    uint32 PLUGIN_API getTailSamples() override {return uint32(processSetup.sampleRate*90);}
    tresult PLUGIN_API setState(IBStream* s) override {
        Values incoming{};
        if(!readState(s,incoming)) return kResultFalse;
        state.request(incoming);
        return kResultOk;
    }
    tresult PLUGIN_API getState(IBStream* s) override {
        if(!s) return kInvalidArgument;
        auto bytes=encode(state.snapshot());int32 written=0;
        const int32 length=int32(stateBytes(bytes[4]));
        return s->write(bytes.data(),length,&written)==kResultOk && written==length?kResultOk:kResultFalse;
    }
    tresult PLUGIN_API process(ProcessData& d) override {
        if(d.numSamples<0 || d.numSamples>16384 || canProcessSampleSize(d.symbolicSampleSize)!=kResultOk ||
           (d.numSamples && d.numSamples>processSetup.maxSamplesPerBlock)) return kResultFalse;
        Values incoming{};
        if(state.consume(incoming,appliedVersion))
            for(unsigned i=0;i<Count;++i) engine.set(i,incoming[i]);
        const auto* ctx=d.processContext;
        const uint32 flags=ctx?ctx->state:0;
        const bool valid=flags&ProcessContext::kProjectTimeMusicValid;
        engine.clock(flags&ProcessContext::kTempoValid?ctx->tempo:0, flags&ProcessContext::kPlaying,
                     valid,valid?ctx->projectTimeMusic:0);
        size_t count=0;bool overflow=false;
        auto append=[&](Change event) {
            if(event.offset<0 || event.offset>d.numSamples) return;
            if(count==changes.size()) {overflow=true;return;}
            size_t i=count++;
            while(i && changes[i-1].offset>event.offset) {changes[i]=changes[i-1];--i;}
            changes[i]=event;
        };
        if(auto* input=d.inputParameterChanges) {
            const int32 total=input->getParameterCount();
            overflow=total>64;
            for(int32 q=0;q<total && !overflow;++q) {
                const auto queue=input->getParameterData(q);
                if(!queue) continue;
                const auto id=queue->getParameterId();
                if(id>=Count && (id<100 || id>131)) continue;
                const int32 n=queue->getPointCount();
                if(n>1024) {overflow=true;break;}
                for(int32 j=0;j<n && !overflow;++j) {
                    int32 offset;ParamValue value;
                    if(queue->getPoint(j,offset,value)==kResultOk && std::isfinite(value))
                        append({offset,id,std::clamp(value,0.,1.)});
                }
            }
        }
        if(auto* events=d.inputEvents) {
            const int32 n=events->getEventCount();
            if(n>1024) overflow=true;
            for(int32 i=0;i<n && !overflow;++i) {
                Event e{};
                if(events->getEvent(i,e)!=kResultOk || e.busIndex!=0) continue;
                if(e.type==Event::kNoteOnEvent) {
                    const auto& on=e.noteOn;
                    if(std::isfinite(on.velocity) && on.velocity>=0 && on.velocity<=1)
                        append({e.sampleOffset,midiNote,0,on.pitch,on.velocity==0?0:std::max(1,int(std::round(on.velocity*127))),on.channel});
                } else if(e.type==Event::kNoteOffEvent)
                    append({e.sampleOffset,midiNote,0,e.noteOff.pitch,0,e.noteOff.channel});
            }
        }
        if(d.symbolicSampleSize==kSample32) render<float>(d,count,overflow);
        else render<double>(d,count,overflow);
        state.publish(engine.values(),appliedVersion);
        return kResultOk;
    }
};
class Controller final:public EditController, public IMidiMapping {
public:
    OBJ_METHODS(Controller, EditController)
    DEFINE_INTERFACES
    DEF_INTERFACE(IMidiMapping)
    END_DEFINE_INTERFACES(EditController)
    REFCOUNT_METHODS(EditController)
    tresult PLUGIN_API getMidiControllerAssignment(int32 bus,int16 channel,CtrlNumber cc,ParamID& id) override {
        if(bus!=0 || channel<0 || channel>15 || (cc!=64 && cc!=kPitchBend)) return kResultFalse;
        id=(cc==64?100:116)+channel;
        return kResultOk;
    }
    static FUnknown* create(void*) {return static_cast<IEditController*>(new Controller);}
    tresult PLUGIN_API initialize(FUnknown* c) override {
        auto result=EditController::initialize(c);
        if(result!=kResultOk) return result;
        for(ParamID i=0;i<Count;++i) {
            if(list(i)) {
                auto* item=new StringListParameter(ui::titles[i],i);
                for(int j=0;j<=maximum[i];++j) item->appendString(ui::option(i,j));
                parameters.addParameter(item);
            } else {
                auto unit=i==Attack?STR16("ms"):i==Level?STR16("dB"):i==Tempo?STR16("BPM"):STR16("");
                parameters.addParameter(new RangeParameter(ui::titles[i],i,unit,minimum[i],maximum[i],defaults[i]));
            }
        }
        for(ParamID ch=0;ch<16;++ch) {
            parameters.addParameter(STR16("Sustain"),nullptr,1,0,ParameterInfo::kIsHidden,100+ch);
            parameters.addParameter(STR16("Pitch bend"),nullptr,0,.5,ParameterInfo::kIsHidden,116+ch);
        }
        return kResultOk;
    }
    IPlugView* PLUGIN_API createView(FIDString name) override {
        return name && !std::strcmp(name,ViewType::kEditor)?ui::editor(this):nullptr;
    }
    tresult PLUGIN_API setComponentState(IBStream* s) override {
        Values p{};
        if(!readState(s,p)) return kResultFalse;
        for(ParamID i=0;i<Count;++i) setParamNormalized(i,normalized(i,p[i]));
        return kResultOk;
    }
};
}
BEGIN_FACTORY_DEF("Moss Engine", "https://github.com/darinehughes/moss-engine-synth", "")
DEF_CLASS2(INLINE_UID_FROM_FUID(processorId),PClassInfo::kManyInstances,kVstAudioEffectClass,"MES Native Preview",Vst::kDistributable,"Instrument|Synth","0.3.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerId),PClassInfo::kManyInstances,kVstComponentControllerClass,"MES Native Preview Controller",0,"","0.3.0",kVstVersionString,Controller::create)
END_FACTORY
