// MES native marimba host adapter. Deliberately named Preview until full parity.
#include "public.sdk/source/vst/vstaudioeffect.h"
#include "public.sdk/source/vst/vsteditcontroller.h"
#include "public.sdk/source/main/pluginfactory.h"
#include "pluginterfaces/base/ibstream.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "mes/marimba.hpp"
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
constexpr double low[]={1,.25,0,0,0,-48}, high[]={120,2.5,2,2,2,-6}, defaults[]={7,1,1,1,1,-18};
const TChar* titles[]={STR16("Attack"),STR16("Decay"),STR16("Brightness"),STR16("Mallet"),STR16("Room"),STR16("Output")};
mes::Parameters unpack(const double* p) {return {p[0],p[1],p[2],p[3],p[4],p[5]};}
void pack(const mes::Parameters& p,double* a) {a[0]=p.attack_ms;a[1]=p.decay;a[2]=p.brightness;a[3]=p.mallet;a[4]=p.room;a[5]=p.output_db;}
bool readState(IBStream* stream,mes::Parameters& p) {mes::ParameterState bytes{};int32 read=0;return stream&&stream->read(bytes.data(),int32(bytes.size()),&read)==kResultOk&&read==bytes.size()&&mes::decode_parameters(bytes.data(),bytes.size(),p);}
class Processor final: public AudioEffect {
 mes::MarimbaEngine engine;
 mes::StateExchange state{{7,1,1,1,1,-18}};
 std::uint64_t appliedVersion=0;
 std::array<mes::Event,1024> events{};
 std::array<float,16384> scratchL{},scratchR{};
public:
 Processor(){setControllerClass(controllerId);}
 static FUnknown* create(void*){return static_cast<IAudioProcessor*>(new Processor);}
 tresult PLUGIN_API initialize(FUnknown* c) override {auto r=AudioEffect::initialize(c);if(r!=kResultOk)return r;addAudioOutput(STR16("Stereo"),SpeakerArr::kStereo);addEventInput(STR16("MIDI"),16);return kResultOk;}
 tresult PLUGIN_API setBusArrangements(SpeakerArrangement*,int32 ni,SpeakerArrangement* out,int32 no)override {return ni==0&&no==1&&out&&out[0]==SpeakerArr::kStereo?kResultOk:kResultFalse;}
 tresult PLUGIN_API canProcessSampleSize(int32 size)override{return size==kSample32?kResultOk:kResultFalse;}
 tresult PLUGIN_API setupProcessing(ProcessSetup& s)override {if(s.symbolicSampleSize!=kSample32||s.maxSamplesPerBlock<0||s.maxSamplesPerBlock>16384||!engine.prepare(s.sampleRate,std::max(1,s.maxSamplesPerBlock)))return kResultFalse;return AudioEffect::setupProcessing(s);}
 tresult PLUGIN_API setProcessing(TBool on)override{if(!on)engine.panic();return kResultOk;}
 tresult PLUGIN_API setActive(TBool on)override{if(!on)engine.panic();return AudioEffect::setActive(on);}
 uint32 PLUGIN_API getTailSamples()override{return uint32(processSetup.sampleRate*31);}
 tresult PLUGIN_API setState(IBStream* s)override {mes::Parameters p;if(!readState(s,p))return kResultFalse;mes::StateExchange::Values a{};pack(p,a.data());state.request(a);return kResultOk;}
 tresult PLUGIN_API getState(IBStream* s)override {if(!s)return kInvalidArgument;auto a=state.snapshot();auto b=mes::encode_parameters(unpack(a.data()));int32 written=0;return s->write(b.data(),int32(b.size()),&written)==kResultOk&&written==b.size()?kResultOk:kResultFalse;}
 tresult PLUGIN_API process(ProcessData& d)override {
  if(d.numSamples<0||d.numSamples>16384||d.symbolicSampleSize!=kSample32)return kResultFalse;
  mes::StateExchange::Values a{};if(state.consume(a,appliedVersion))engine.set_parameters(unpack(a.data()));
  size_t count=0;bool overflow=false;
  auto append=[&](mes::Event e){if(e.offset>uint32(d.numSamples))return;if(count==events.size()){overflow=true;return;}events[count++]=e;};
  if(d.inputParameterChanges)for(int32 q=0;q<std::min(64,d.inputParameterChanges->getParameterCount());++q){auto queue=d.inputParameterChanges->getParameterData(q);if(!queue||(queue->getParameterId()>=6 && (queue->getParameterId()<100 || queue->getParameterId()>115)))continue;auto id=queue->getParameterId();if(queue->getPointCount()>1024){overflow=true;break;}for(int32 j=0;j<queue->getPointCount();++j){int32 offset;ParamValue value;if(queue->getPoint(j,offset,value)!=kResultOk||offset<0||!std::isfinite(value))continue;mes::Event e;e.offset=uint32(offset);if(id>=100){e.type=mes::EventType::Sustain;e.channel=int(id-100);e.down=value>=.5;}else{e.type=mes::EventType::ParameterChange;e.parameter=mes::Parameter(id);e.value=low[id]+std::clamp(value,0.,1.)*(high[id]-low[id]);}append(e);}}
  if(d.inputEvents){if(d.inputEvents->getEventCount()>1024)overflow=true;for(int32 i=0;i<std::min(1024,d.inputEvents->getEventCount());++i){Event input{};if(d.inputEvents->getEvent(i,input)!=kResultOk||input.sampleOffset<0)continue;mes::Event e;e.offset=uint32(input.sampleOffset);if(input.type==Event::kNoteOnEvent){if(!std::isfinite(input.noteOn.velocity)||input.noteOn.velocity<0||input.noteOn.velocity>1)continue;e.type=mes::EventType::NoteOn;e.note=input.noteOn.pitch;e.channel=input.noteOn.channel;e.velocity=std::clamp(int(std::lround(input.noteOn.velocity*127)),1,127);}else if(input.type==Event::kNoteOffEvent){e.type=mes::EventType::NoteOff;e.note=input.noteOff.pitch;e.channel=input.noteOff.channel;}else continue;append(e);}}
  // Insertion sort is stable, bounded, and has no allocator or synchronization.
  for(size_t i=1;i<count;++i){auto e=events[i];size_t j=i;while(j&&events[j-1].offset>e.offset){events[j]=events[j-1];--j;}events[j]=e;}
  float* l=scratchL.data();float* r=scratchR.data();
  if(d.numOutputs&&d.outputs&&d.outputs[0].numChannels==2&&d.outputs[0].channelBuffers32){l=d.outputs[0].channelBuffers32[0];r=d.outputs[0].channelBuffers32[1];}
  if(!l||!r)return kInvalidArgument;
  if(overflow){engine.panic();std::fill_n(l,d.numSamples,0.f);std::fill_n(r,d.numSamples,0.f);return kResultOk;}
  if(!engine.process(l,r,uint32(d.numSamples),events.data(),count))return kResultFalse;
  pack(engine.parameters(),a.data());state.publish(a,appliedVersion);
  if(d.numOutputs&&d.outputs)d.outputs[0].silenceFlags=0;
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
 tresult PLUGIN_API getMidiControllerAssignment(int32 bus,int16 channel,CtrlNumber cc,ParamID& id)override{if(bus!=0||channel<0||channel>15||cc!=64)return kResultFalse;id=100+channel;return kResultOk;}
 static FUnknown* create(void*){return static_cast<IEditController*>(new Controller);}
 tresult PLUGIN_API initialize(FUnknown* c)override{auto r=EditController::initialize(c);if(r!=kResultOk)return r;for(ParamID i=0;i<6;++i)parameters.addParameter(new RangeParameter(titles[i],i,i==0?STR16("ms"):i==5?STR16("dB"):STR16(""),low[i],high[i],defaults[i]));for(ParamID c=0;c<16;++c)parameters.addParameter(STR16("Sustain"),nullptr,1,0,ParameterInfo::kIsHidden,100+c);return kResultOk;}
 tresult PLUGIN_API setComponentState(IBStream* s)override{mes::Parameters p;if(!readState(s,p))return kResultFalse;double a[6];pack(p,a);for(ParamID i=0;i<6;++i)setParamNormalized(i,(a[i]-low[i])/(high[i]-low[i]));return kResultOk;}
};
}
BEGIN_FACTORY_DEF("Moss Engine", "https://github.com/darinehughes/moss-engine-synth", "")
DEF_CLASS2(INLINE_UID_FROM_FUID(processorId),PClassInfo::kManyInstances,kVstAudioEffectClass,"MES Native Preview",Vst::kDistributable,"Instrument|Synth","0.1.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerId),PClassInfo::kManyInstances,kVstComponentControllerClass,"MES Native Preview Controller",0,"","0.1.0",kVstVersionString,Controller::create)
END_FACTORY
