#pragma once
#include "mes/session.hpp"
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
namespace mes::resources {
// Loading is confined to the stopped setup phase. Windows maps the PCM into
// read-only DLL memory. Keep the selected zone fixed over pitch-wheel glides.
inline bool load(session::Session& engine) {
    struct Record { int id,kind,note; double hz; unsigned length; };
    static constexpr Record records[]={
#include "strings.inc"
    };
    HMODULE module=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                          reinterpret_cast<LPCWSTR>(records),&module)) return false;
    StringBank bank{};
    for(const auto& rec:records) {
        auto resource=FindResourceW(module,MAKEINTRESOURCEW(rec.id),MAKEINTRESOURCEW(10));
        if(!resource || SizeofResource(module,resource)!=rec.length) return false;
        const auto* data=static_cast<const unsigned char*>(LockResource(LoadResource(module,resource)));
        if(!data || std::memcmp(data+36,"data",4)) return false;
        for(int note=36;note<=96;++note) {
            auto& zone=bank[rec.kind][note-36];
            if(!zone.data || std::abs(note-rec.note)<std::abs(note-zone.root))
                zone={data+44,int((rec.length-44)/2),rec.note,rec.hz};
        }
    }
    engine.strings(bank);
    return true;
}
}
