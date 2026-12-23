#pragma once
#include "mes/session.hpp"
#include "public.sdk/source/vst/vsteditcontroller.h"

namespace ui {
using namespace Steinberg;
using namespace Steinberg::Vst;
inline const TChar* titles[]={
    STR16("Attack"), STR16("Decay"), STR16("Brightness"), STR16("Character"),
    STR16("Room"), STR16("Lead level"), STR16("Voice"), STR16("Arpeggiator"),
    STR16("Jam Circle"), STR16("Arp rate"), STR16("Arp gate"), STR16("Free tempo"),
    STR16("Delay"), STR16("Feedback"), STR16("Width"), STR16("Bass"),
    STR16("Chords"), STR16("Drums"), STR16("Partner"), STR16("Reply"), STR16("Hybrid")
};
inline const TChar* voices[]={STR16("Wood marimba"),STR16("Soft keys"),STR16("Glass"),
    STR16("Warm pad"),STR16("Pluck"),STR16("Bass"),STR16("Reed"),STR16("Electric tines"),
    STR16("Organ"),STR16("Choir"),STR16("Bowed strings"),STR16("Brass"),STR16("Pulse"),
    STR16("Nylon guitar"), STR16("Electric guitar"), STR16("Sitar"), STR16("Handpan"),
    STR16("Kalimba"), STR16("Alto sax"), STR16("Bamboo flute"), STR16("Mouth harp"),
    STR16("Concert harp"), STR16("Pizzicato")};
inline const TChar* hybrids[]={STR16("Off"),STR16("Tideglass"),STR16("Velvet"),
    STR16("Sanctuary"),STR16("Undertow")};
inline const TChar* arps[]={STR16("Off"),STR16("Up"),STR16("Down"),STR16("Up & down")};
inline const TChar* styles[]={STR16("Off"),STR16("Jazz waltz"),STR16("Dub yard"),STR16("Bossa"),
    STR16("Afrobeat"),STR16("Six-eight"),STR16("Seven-step"),STR16("Desert blues"),STR16("House")};
inline const TChar* divisions[]={STR16("1/8"),STR16("1/16"),STR16("1/4")};
inline const TChar** choices[]={voices,arps,styles,divisions};
inline const TChar* option(int id,int index) {
    if(id==mes::session::Hybrid) return hybrids[index];
    if(id==mes::session::Reply) return index?STR16("One bar"):STR16("Off");
    if(id==mes::session::Partner) return index?voices[index-1]:STR16("From circle");
    return choices[id-mes::session::Voice][index];
}
IPlugView* editor(EditController* owner);
}
