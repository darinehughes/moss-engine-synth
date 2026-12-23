#pragma once
#include "mes/session.hpp"
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

namespace mes::resources {
// The data remains owned by the loaded module. All lookup, validation and
// zone preparation occurs in setupProcessing, before any render callbacks.
inline bool loadHorizons(session::Session& engine) {
    struct Record { int id,kind,note; double tuning; int frames,first,end; };
    static constexpr Record records[]={
#include "horizons.inc"
    };
    HMODULE module=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                          reinterpret_cast<LPCWSTR>(records),&module)) return false;
    const unsigned char* audio[std::size(records)]{};
    for(size_t i=0;i<std::size(records);++i) {
        const auto& rec=records[i];
        auto resource=FindResourceW(module,MAKEINTRESOURCEW(rec.id),MAKEINTRESOURCEW(10));
        if(!resource || SizeofResource(module,resource)!=44+4*rec.frames) return false;
        auto* data=static_cast<const unsigned char*>(LockResource(LoadResource(module,resource)));
        if(!data || std::memcmp(data,"RIFF",4) || std::memcmp(data+36,"data",4)) return false;
        audio[i]=data+44;
    }
    HorizonBank bank{};
    for(int kind=0;kind<BankCount;++kind) {
        // Keep the requested register at both edges. Folding by octaves
        // would turn a one-semitone ascent into a descending major seventh.
        for(int note=24;note<=108;++note) {
            int best=999,root=128;
            for(size_t i=0;i<std::size(records);++i) {
                const auto& rec=records[i];
                if(rec.kind!=kind) continue;
                const int distance=std::abs(rec.note-note);
                if(distance>best || (distance==best && rec.note>=root)) continue;
                best=distance;root=rec.note;
                bank[kind][note-24]={audio[i],rec.frames,rec.first,rec.end,
                    48000.*std::exp2((note-root-rec.tuning)/12.)};
            }
            if(best==999) return false;
        }
    }
    engine.horizons(bank);
    return true;
}
}
