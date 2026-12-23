#include "mes/session.hpp"
#ifdef MES_STRING_RESOURCES
#include "../vst3/strings.hpp"
#endif
#include <cmath>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>

using namespace mes::session;
#define CHECK(x) do {if(!(x)) {std::cerr<<"Failed at "<<__LINE__<<": "<<#x<<'\n';return 1;}} while(0)
int main(int argc,char** argv) {
    auto instance=std::make_unique<Session>();
    auto& s=*instance;
    CHECK(s.prepare(48000,512));
    struct Program {const wchar_t* name;Values values;};
    constexpr Program programs[]={
#include "../vst3/programs.inc"
    };
    for(auto patch:programs) {
        auto data=encode(patch.values);Values restored;
        CHECK(decode(data.data(),data.size(),restored) && restored==patch.values);
    }
    auto old=mes::encode_parameters({8,1.2,.9,.7,.5,-21});
    Values v{};
    CHECK(decode(old.data(),old.size(),v));
    CHECK(v[Attack]==8 && v[Level]==-21 && !v[Circle] && !v[Arp]);
    v[Circle]=8;v[Voice]=11;v[Arp]=2;v[Echo]=.56;
    auto bytes=encode(v);
    Values recovered{};
    CHECK(decode(bytes.data(),bytes.size(),recovered) && recovered==v);
    CHECK(!decode(bytes.data(),bytes.size()-1,recovered));
    v[Gate]=std::numeric_limits<double>::quiet_NaN();
    auto bad=encode(v);
    CHECK(!decode(bad.data(),bad.size(),recovered));
    v[Gate]=.8;v[Voice]=4.5;bad=encode(v);
    CHECK(!decode(bad.data(),bad.size(),recovered));
    std::ofstream fixtures;
    if(argc==2) fixtures.open(argv[1],std::ios::binary);
#ifdef MES_STRING_RESOURCES
    CHECK(mes::resources::load(s));
    constexpr int voices=23;
#else
    constexpr int voices=21;
#endif
    for(int i=0;i<voices;++i) {
        s.panic();s.set(Voice,i);s.set(Room,0);
        for(int n=0;n<1024;++n) CHECK(s.tick().left==0);
        s.note(60,72,0);
        double peak=0;
        for(int n=0;n<24000;++n) {
            auto f=s.tick();CHECK(std::isfinite(f.left) && f.left==f.right);
            peak=std::max(peak,std::abs(double(f.left)));
            if(fixtures.is_open()) fixtures.write(reinterpret_cast<char*>(&f.left),sizeof(float));
        }
        CHECK(peak>.002 && peak<.5);
        s.note(60,0,0);
    }
    for(int i=1;i<=8;++i) {
        s.panic();s.set(Circle,i);s.set(Voice,7);s.set(Arp,i%4);s.set(Echo,.42);
        s.clock(120,true,true,0);s.note(60,92,0);s.note(64,76,0);s.note(67,88,0);
        double lead=0,bass=0,chords=0,drums=0,stereo=0;
        for(int n=0;n<96000;++n) {
            auto f=s.tick();
            lead+=f.left*f.left;bass+=f.bass*f.bass;chords+=f.chords*f.chords;
            drums+=f.drums*f.drums;stereo+=std::abs(f.left-f.right);
            CHECK(std::isfinite(lead+bass+chords+drums));
        }
        CHECK(lead>.1 && bass>.1 && chords>.1 && drums>.1 && stereo>.1);
        s.clock(120,false,true,4);
        auto f=s.tick();CHECK(f.left==0 && f.bass==0 && f.chords==0 && f.drums==0);
    }
    // Offbeat dub chords must start on the host grid, including a mid-beat start.
    for(int tempo : {80,120,160}) {
        s.panic();s.set(Circle,2);s.set(Arp,0);s.set(Echo,0);
        s.clock(tempo,true,true,.25);s.note(60,96,0);
        for(int n=0;n<48000*15/tempo;++n) CHECK(s.tick().chords==0);
        double sum=0;
        for(int n=0;n<2400;++n) sum+=std::abs(s.tick().chords);
        CHECK(sum>1);
    }
    // A phrase can receive one bounded answer. Single notes never latch;
    // re-entry and DAW stop clear the temporary answer without swallowing keys.
    s.panic();s.set(Circle,8);s.set(Reply,1);s.set(Partner,9);s.set(Arp,1);
    s.clock(120,true,true,0);
    for(int note : {60,64,67}) {
        s.note(note,96,0);
        for(int i=0;i<12000;++i) s.tick();
        s.note(note,0,0);
    }
    for(int i=0;i<48000;++i) s.tick();
    double reply=0;
    for(int i=0;i<24000;++i) reply+=std::abs(s.tick().chords);
    CHECK(reply>1);
    for(int i=0;i<140000;++i) s.tick();
    CHECK(s.tick().chords==0 && s.tick().bass==0 && s.tick().drums==0);
    s.panic();
    for(int note: {60,64,67}) {
        s.note(note,88,3);
        for(int i=0;i<4800;++i) s.tick();
        s.note(note,0,3);
    }
    s.note(69,87,3);s.set(Arp,0);
    for(int i=0;i<2400;++i) s.tick();
    s.set(Circle,2);s.set(Voice,8);s.set(Arp,2);s.set(Arp,0);
    s.pedal(3,true);s.note(69,0,3);s.pedal(3,false);
    s.set(Reply,0);
    for(int i=0;i<150000;++i) s.tick();
    auto silent=s.tick();
    CHECK(silent.left==0 && silent.bass==0 && silent.chords==0 && silent.drums==0);
    // Sustain survives physical note-off. Bending a held note moves its pitch.
    s.panic();s.set(Voice,8);s.set(Circle,0);s.set(Brightness,0);s.set(Room,0);
    s.pedal(3,true);s.note(69,90,3);s.note(69,0,3);
    auto crossings=[&]() {
        int count=0;float previous=0;
        for(int n=0;n<24000;++n) {float y=s.tick().left;if(y>0 && previous<=0) ++count;previous=y;}
        return count;
    };
    crossings();int center=crossings();
    s.bend(3,2);crossings();int raised=crossings();
    CHECK(center>=219 && center<=221 && raised>=246 && raised<=248);
    s.pedal(3,false);crossings();CHECK(crossings()==0);
    std::cout<<voices<<" voices, 8 circles, state v1/v2, tempo, PPQ, expression, sustain and stop passed\n";
}
