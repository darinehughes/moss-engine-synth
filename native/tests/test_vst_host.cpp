// A device-free Windows host for the actual release DLL. No foreground desktop,
// DAW scanning, installed plugin, real MIDI, audio IO or input injection.
#include "mes/session.hpp"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/gui/iplugview.h"
#include "pluginterfaces/vst/ivstprocesscontext.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#define NOMINMAX
#include <windows.h>
#include <gdiplus.h>
#include <iostream>
#include <filesystem>
#include <fstream>

using namespace Steinberg;
using namespace Steinberg::Vst;
using namespace mes::session;
#define CHECK(x) do {if(!(x)) {std::cerr<<"Failed at "<<__LINE__<<": "<<#x<<'\n';return 1;}} while(0)
// Optional command line: plugin binary, hidden editor PNG, standalone
// .vstpreset, expected zero-based voice (16 for Angler's Steel Lagoon),
// and expected hybrid mode (default 0 for legacy presets).
int test(IPluginFactory* factory,const wchar_t* image,const wchar_t* preset,int expectedVoice,int expectedHybrid) {
    HostApplication host;
    PClassInfo info{};
    CHECK(factory->getClassInfo(0,&info)==kResultOk);
    IComponent* component=nullptr;
    CHECK(factory->createInstance(info.cid,IComponent::iid,(void**)&component)==kResultOk);
    CHECK(component->initialize(&host)==kResultOk);
    CHECK(component->getBusCount(kAudio,kOutput)==4);
    TUID cid{}; CHECK(component->getControllerClassId(cid)==kResultOk);
    IEditController* ui=nullptr;
    CHECK(factory->createInstance(cid,IEditController::iid,(void**)&ui)==kResultOk);
    CHECK(ui->initialize(&host)==kResultOk);
    CHECK(ui->getParameterCount()==Count+32);
    FUnknownPtr<IAudioProcessor> proc(component);
    CHECK(proc);
    ProcessSetup setup{kRealtime,kSample64,512,48000};
    CHECK(proc->setupProcessing(setup)==kResultOk);
    for(int i=0;i<4;++i) CHECK(component->activateBus(kAudio,kOutput,i,true)==kResultOk);
    CHECK(component->setActive(true)==kResultOk);
    CHECK(proc->setProcessing(true)==kResultOk);
    double samples[8][512]{};double* ptrs[8]{};
    AudioBusBuffers buses[4]{};
    for(int i=0;i<8;++i) ptrs[i]=samples[i];
    for(int i=0;i<4;++i) {buses[i].numChannels=2;buses[i].channelBuffers64=ptrs+2*i;}
    EventList events;
    Event note{};note.type=Event::kNoteOnEvent;note.sampleOffset=27;
    note.noteOn.pitch=60;note.noteOn.velocity=.84f;note.noteOn.noteId=-1;
    events.addEvent(note);
    ParameterChanges automation(8);
    auto change=[&](ParamID id,double value,int offset) {
        int32 index=0;
        auto* queue=automation.addParameterData(id,index);
        queue->addPoint(offset,normalized(id,value),index);
    };
    change(Voice,7,5);change(Circle,8,5);change(Echo,.31,65);
    ProcessData data{};
    data.numSamples=512;data.numOutputs=4;data.outputs=buses;
    data.inputEvents=&events;data.inputParameterChanges=&automation;data.symbolicSampleSize=kSample64;
    ProcessContext ctx{};
    ctx.tempo=120;ctx.sampleRate=48000;
    ctx.state=ProcessContext::kTempoValid|ProcessContext::kProjectTimeMusicValid|ProcessContext::kPlaying;
    data.processContext=&ctx;
    double energy[4]{};
    for(int block=0;block<150;++block) {
        ctx.projectTimeSamples=512*block;ctx.projectTimeMusic=ctx.projectTimeSamples/24000.;
        CHECK(proc->process(data)==kResultOk);
        if(block==0) for(int n=0;n<=27;++n) CHECK(samples[0][n]==0);
        for(int b=0;b<4;++b) for(int n=0;n<512;++n) {
            const auto value=samples[b*2][n];
            CHECK(std::isfinite(value) && std::abs(value)<=.502);
            energy[b]+=value*value;
        }
        events.clear();automation.clearQueue();
    }
    for(double e:energy) CHECK(e>.01);
    MemoryStream saved;
    CHECK(component->getState(&saved)==kResultOk && saved.getSize()==stateBytes(2));
    CHECK(saved.seek(0,IBStream::kIBSeekSet,nullptr)==kResultOk);
    CHECK(ui->setComponentState(&saved)==kResultOk);
    CHECK(ui->getParamNormalized(Circle)==1 && ui->getParamNormalized(Voice)==7./22);
    CHECK(saved.seek(0,IBStream::kIBSeekSet,nullptr)==kResultOk);
    CHECK(component->setState(&saved)==kResultOk);
    Values preview{};
    if(preset) {
        std::ifstream input(std::filesystem::path(preset),std::ios::binary|std::ios::ate);
        CHECK(input && input.tellg()>0 && input.tellg()<1024*1024);
        std::vector<char> file(static_cast<size_t>(input.tellg()));
        input.seekg(0);CHECK(input.read(file.data(),file.size()));
        MemoryStream external(file.data(),file.size());
        const FUID componentID=FUID::fromTUID(info.cid);
        CHECK(PresetFile::loadPreset(&external,componentID,component,ui));
        CHECK(std::abs(ui->getParamNormalized(Voice)-expectedVoice/22.)<1.e-12);
        // Process once to force the state through the lock-free restore path.
        auto flush=[&]() {
            ctx.projectTimeSamples+=512;ctx.projectTimeMusic=ctx.projectTimeSamples/24000.;
            return proc->process(data)==kResultOk;
        };
        CHECK(flush());
        MemoryStream applied;
        CHECK(component->getState(&applied)==kResultOk && applied.getSize()==stateBytes(expectedHybrid?3:2));
        Values values{};
        CHECK(decode(reinterpret_cast<unsigned char*>(applied.getData()),applied.getSize(),values));
        CHECK(values[Voice]==expectedVoice && values[Hybrid]==expectedHybrid);
        preview=values;
        CHECK(ui->getParamNormalized(Hybrid)==expectedHybrid/4.);
        for(int id=0;id<Count;++id)
            CHECK(std::abs(ui->getParamNormalized(id)-normalized(id,values[id]))<1.e-12);
        if(expectedHybrid) {
            // Exercise the actual embedded stereo bank. Each exported preset
            // must produce side information even before the first echo tap.
            CHECK(proc->setProcessing(false)==kResultOk && proc->setProcessing(true)==kResultOk);
            events.addEvent(note);
            double side=0,signal=0;
            for(int i=0;i<18;++i) {
                CHECK(flush());
                events.clear();
                for(int j=0;j<512;++j) {
                    side+=std::abs(samples[0][j]-samples[1][j]);
                    signal+=std::abs(samples[0][j]);
                }
            }
            CHECK(std::isfinite(signal+side) && signal>.1 && side>.001);
        }
        // Save using the SDK, switch back to the original project, reload the
        // SDK's file and compare every byte of the processor's current state.
        MemoryStream sdkFile;
        CHECK(PresetFile::savePreset(&sdkFile,componentID,component));
        auto restoreProject=[&]() {
            return saved.seek(0,IBStream::kIBSeekSet,nullptr)==kResultOk &&
                   component->setState(&saved)==kResultOk &&
                   saved.seek(0,IBStream::kIBSeekSet,nullptr)==kResultOk &&
                   ui->setComponentState(&saved)==kResultOk && flush() &&
                   ui->getParamNormalized(Voice)==7./22 && ui->getParamNormalized(Hybrid)==0;
        };
        CHECK(restoreProject());
        CHECK(sdkFile.seek(0,IBStream::kIBSeekSet,nullptr)==kResultOk);
        CHECK(PresetFile::loadPreset(&sdkFile,componentID,component,ui) && flush());
        MemoryStream reloaded;
        CHECK(component->getState(&reloaded)==kResultOk && reloaded.getSize()==applied.getSize());
        CHECK(std::memcmp(applied.getData(),reloaded.getData(),applied.getSize())==0);
        CHECK(restoreProject());
        MemoryStream original;
        CHECK(component->getState(&original)==kResultOk && original.getSize()==saved.getSize());
        CHECK(std::memcmp(saved.getData(),original.getData(),saved.getSize())==0);
        std::cout<<"Steinberg PresetFile: external voice "<<expectedVoice<<"/22, hybrid "<<expectedHybrid<<"/4, "
                 <<Count<<" controls, SDK save/load, byte-identical processor and prior project recall passed.\n";
    }
    CHECK(proc->setProcessing(false)==kResultOk);
    CHECK(component->setActive(false)==kResultOk);
    if(expectedHybrid) for(unsigned id=0;id<Count;++id)
        CHECK(ui->setParamNormalized(id,normalized(id,preview[id]))==kResultOk);
    auto parent=CreateWindowExW(0,L"STATIC",L"Offline host",WS_POPUP,0,0,1000,600,nullptr,nullptr,nullptr,nullptr);
    CHECK(parent && !IsWindowVisible(parent));
    for(int pass=0;pass<2;++pass) {
        auto* view=ui->createView(ViewType::kEditor);
        CHECK(view && view->attached(parent,kPlatformTypeHWND)==kResultOk);
        auto child=GetWindow(parent,GW_CHILD);
        CHECK(child && !IsWindowVisible(child));
        ViewRect size{};CHECK(view->getSize(&size)==kResultOk);
        HDC source=GetDC(parent),dc=CreateCompatibleDC(source);
        HBITMAP buffer=CreateCompatibleBitmap(source,size.getWidth(),size.getHeight());
        auto old=SelectObject(dc,buffer);
        SendMessageW(child,WM_PRINTCLIENT,(WPARAM)dc,PRF_CLIENT);
        CHECK(GetPixel(dc,50,80)!=GetPixel(dc,51,85));
        SelectObject(dc,old);
        if(pass==0 && image) {
            const CLSID png={0x557cf406,0x1a04,0x11d3,{0x9a,0x73,0,0,0xf8,0x1e,0xf3,0x2e}};
            Gdiplus::Bitmap bitmap(buffer,nullptr);
            CHECK(bitmap.Save(image,&png,nullptr)==Gdiplus::Ok);
        }
        DeleteObject(buffer);DeleteDC(dc);ReleaseDC(parent,source);
        CHECK(view->removed()==kResultOk);view->release();
        CHECK(!GetWindow(parent,GW_CHILD));
    }
    DestroyWindow(parent);
    ui->terminate();ui->release();proc=nullptr;
    component->terminate();component->release();
    std::cout<<"Release DLL: sample-offset note and parameter events, 64-bit buffers, four buses, state, two hidden editor lifecycles passed.\n";
    return 0;
}
int wmain(int argc,wchar_t** argv) {
    CHECK(argc>=2 && argc<=6);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    auto orig=GetThreadDesktop(GetCurrentThreadId());
    const auto name=std::wstring(L"MESI_test_")+std::to_wstring(GetCurrentProcessId());
    auto desk=CreateDesktopW(name.c_str(),nullptr,nullptr,0,GENERIC_ALL,nullptr);
    CHECK(desk && SetThreadDesktop(desk) && GetThreadDesktop(GetCurrentThreadId())!=orig);
    auto dll=LoadLibraryW(argv[1]); CHECK(dll);
    auto init=reinterpret_cast<bool(*)()>(GetProcAddress(dll,"InitDll"));
    auto exitDll=reinterpret_cast<bool(*)()>(GetProcAddress(dll,"ExitDll"));
    auto get=reinterpret_cast<IPluginFactory*(PLUGIN_API*)()>(GetProcAddress(dll,"GetPluginFactory"));
    CHECK(get && (!init || init()));
    auto* factory=get(); CHECK(factory);
    const int expectedVoice=argc>=5?_wtoi(argv[4]):16;
    CHECK(expectedVoice>=0 && expectedVoice<=22);
    const int expectedHybrid=argc>=6?_wtoi(argv[5]):0;
    CHECK(expectedHybrid>=0 && expectedHybrid<=4);
    int result=test(factory,argc>=3?argv[2]:nullptr,argc>=4?argv[3]:nullptr,expectedVoice,expectedHybrid);
    factory->release();CHECK(!exitDll || exitDll());FreeLibrary(dll);
    SetThreadDesktop(orig);CloseDesktop(desk);
    return result;
}
