// Windows editor. Only the controller's UI thread owns resources and controls.
#include "controls.hpp"
#define NOMINMAX
#include <windows.h>
#include <windowsx.h>
#include <commctrl.h>
#include <shlwapi.h>
#include <gdiplus.h>
#include <memory>
#include <cwchar>

namespace ui {
using namespace mes::session;
namespace {
constexpr int width=876,height=508;
constexpr int layout[]={Voice,Attack,Decay,Brightness,Character,Level,
                        Circle,Arp,Division,Gate,Tempo,Drums,
                        Echo,Feedback,Width,Room,Bass,Harmony};
constexpr int origin(int column) {return 16+column*286;}
constexpr int rowY(int row) {return 182+row*47;}
struct Program { const wchar_t* name; Values p; };
constexpr Program programs[]={
#include "horizon_programs.inc"
#include "programs.inc"
};
const wchar_t* wide(const TChar* text) {return reinterpret_cast<const wchar_t*>(text);}
void fill(HDC dc,int x,int y,int w,int h,COLORREF color) {
    RECT r{x,y,x+w,y+h}; SetDCBrushColor(dc,color);
    FillRect(dc,&r,static_cast<HBRUSH>(GetStockObject(DC_BRUSH)));
}
void label(HDC dc,int x,int y,int w,int h,const wchar_t* text,COLORREF color,int size,
           unsigned align=DT_LEFT,bool bold=false) {
    HFONT font=CreateFontW(-size,0,0,0,bold?FW_BOLD:FW_NORMAL,0,0,0,DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Segoe UI");
    auto old=SelectObject(dc,font);
    SetTextColor(dc,color); SetBkMode(dc,TRANSPARENT);
    RECT r{x,y,x+w,y+h};
    DrawTextW(dc,text,-1,&r,align|DT_SINGLELINE|DT_VCENTER|DT_NOPREFIX|DT_END_ELLIPSIS);
    SelectObject(dc,old);DeleteObject(font);
}
struct Card {
    IStream* stream=nullptr;
    std::unique_ptr<Gdiplus::Bitmap> bitmap;
    void load(int number) {
        HMODULE module=nullptr;
        GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            reinterpret_cast<LPCWSTR>(&width),&module);
        auto resource=FindResourceW(module,MAKEINTRESOURCEW(101+number),MAKEINTRESOURCEW(10));
        if(!resource) return;
        auto* bytes=static_cast<const BYTE*>(LockResource(LoadResource(module,resource)));
        stream=SHCreateMemStream(bytes,SizeofResource(module,resource));
        if(stream) bitmap.reset(Gdiplus::Bitmap::FromStream(stream));
    }
    void unload() {bitmap.reset();if(stream) stream->Release();stream=nullptr;}
};
class Board final : public EditorView {
    HWND window=nullptr;
    ULONG_PTR token=0;
    Card cards[3];
    Values seen{};
    int drag=-1,startY=0;
    double initial=0;
    static LRESULT CALLBACK callback(HWND hwnd,UINT msg,WPARAM w,LPARAM l,UINT_PTR,DWORD_PTR data) {
        auto* self=reinterpret_cast<Board*>(data);
        switch(msg) {
        case WM_ERASEBKGND:return 1;
        case WM_PAINT:{
            PAINTSTRUCT ps{};auto dc=BeginPaint(hwnd,&ps);
            self->paint(dc);EndPaint(hwnd,&ps);return 0;}
        case WM_PRINTCLIENT:self->paint(reinterpret_cast<HDC>(w));return 0;
        case WM_TIMER:
            for(int i=0;i<Count;++i) if(self->controller->getParamNormalized(i)!=self->seen[i]) {
                InvalidateRect(hwnd,nullptr,FALSE);break;
            }
            return 0;
        case WM_LBUTTONDOWN:case WM_LBUTTONDBLCLK:case WM_RBUTTONDOWN:
            self->select(GET_X_LPARAM(l),GET_Y_LPARAM(l),msg==WM_RBUTTONDOWN);return 0;
        case WM_MOUSEMOVE:
            if(self->drag>=0) self->change(self->drag,self->initial+(self->startY-GET_Y_LPARAM(l))/180.);
            return 0;
        case WM_LBUTTONUP:case WM_CAPTURECHANGED:case WM_CANCELMODE:self->finish();return 0;
        case WM_NCDESTROY:
            self->finish();RemoveWindowSubclass(hwnd,callback,1);self->window=nullptr;break;
        }
        return DefSubclassProc(hwnd,msg,w,l);
    }
    void change(int id,double normalizedValue) {
        double value=std::clamp(normalizedValue,0.,1.);
        controller->setParamNormalized(id,value);controller->performEdit(id,value);
        InvalidateRect(window,nullptr,FALSE);
    }
    void edit(int id,double value) {
        controller->beginEdit(id);change(id,normalized(id,value));controller->endEdit(id);
    }
    void finish() {
        if(drag<0) return;
        int id=drag;drag=-1;
        if(GetCapture()==window) ReleaseCapture();
        controller->endEdit(id);
    }
    void select(int x,int y,bool reset) {
        const bool preset=y>=14 && y<56 && x>=602 && x<860;
        const bool reply=y>=14 && y<56 && x>=110 && x<300;
        const bool partner=y>=14 && y<56 && x>=314 && x<586;
        int c=(x-16)/286,row=(y-rowY(0))/47;
        if(!preset && !partner && !reply && (x<16 || c>=3 || x>=origin(c)+272 || y<rowY(0) || row>=6)) return;
        int id=preset?-1:partner?Partner:reply?Reply:layout[c*6+row];
        if(!preset && reset) {
            if(id==Voice) edit(Hybrid,0);
            edit(id,defaults[id]);return;
        }
        if(preset || list(id)) {
            auto menu=CreatePopupMenu();
            const int count=preset?int(std::size(programs)):int(maximum[id])+1;
            if(id==Voice) {
                for(int i=1;i<=4;++i) AppendMenuW(menu,MF_STRING,100+i,wide(option(Hybrid,i)));
                AppendMenuW(menu,MF_SEPARATOR,0,nullptr);
            }
            for(int i=0;i<count;++i) {
                if(preset && i==4) AppendMenuW(menu,MF_SEPARATOR,0,nullptr);
                AppendMenuW(menu,MF_STRING,i+1,preset?programs[i].name:wide(option(id,i)));
            }
            POINT at{x,y};ClientToScreen(window,&at);
            const int choice=TrackPopupMenu(menu,TPM_RETURNCMD|TPM_NONOTIFY,at.x,at.y,0,window,nullptr)-1;
            DestroyMenu(menu);
            if(choice<0) return;
            if(id==Voice) {
                const int hybrid=choice>=100?choice-99:0;
                constexpr int fallback[]={1,10,8,19};
                controller->startGroupEdit();
                edit(Voice,hybrid?fallback[hybrid-1]:choice);
                edit(Hybrid,hybrid);
                controller->finishGroupEdit();
                return;
            }
            if(!preset) {edit(id,choice);return;}
            const auto& patch=programs[choice].p;
            controller->startGroupEdit();
            for(int i=0;i<Count;++i) edit(i,patch[i]);
            controller->finishGroupEdit();
        } else {
            drag=id;startY=y;initial=controller->getParamNormalized(id);
            controller->beginEdit(id);SetCapture(window);
        }
    }
    void paint(HDC dest) {
        auto dc=CreateCompatibleDC(dest);auto surface=CreateCompatibleBitmap(dest,width,height);
        auto old=SelectObject(dc,surface);
        constexpr auto gold=RGB(244,204,124),paper=RGB(241,238,222),dim=RGB(163,187,191);
        fill(dc,0,0,width,height,RGB(7,17,28));
        label(dc,17,10,100,43,L"MESI",gold,32,DT_LEFT,true);
        fill(dc,110,14,190,42,RGB(22,46,60));
        label(dc,123,14,70,42,L"Reply",paper,16);
        seen[Reply]=controller->getParamNormalized(Reply);
        label(dc,195,14,92,42,wide(option(Reply,int(plain(Reply,seen[Reply])))),gold,16,DT_RIGHT,true);
        fill(dc,314,14,272,42,RGB(22,46,60));
        label(dc,326,14,95,42,L"Partner",paper,16);
        seen[Partner]=controller->getParamNormalized(Partner);
        label(dc,414,14,157,42,wide(option(Partner,int(plain(Partner,seen[Partner])))),gold,16,DT_RIGHT,true);
        fill(dc,602,14,258,42,RGB(228,188,118));
        label(dc,605,14,252,42,L"Choose a starting sound    +",RGB(16,28,35),16,DT_CENTER,true);
        const int hybrid=int(plain(Hybrid,seen[Hybrid]=controller->getParamNormalized(Hybrid)));
        const wchar_t* brand[]={L"Moss Cathedral",L"Moss & Muse",L"Angler's Delay"};
        const COLORREF ink[]={RGB(163,220,181),RGB(244,196,141),RGB(122,216,213)};
        for(int c=0;c<3;++c) {
            int x=origin(c);
            fill(dc,x,70,272,397,ink[c]);fill(dc,x+1,71,270,395,RGB(15,33,46));
            auto& bmp=cards[c].bitmap;
            if(bmp && bmp->GetLastStatus()==Gdiplus::Ok) {
                Gdiplus::Graphics g(dc);
                g.SetInterpolationMode(Gdiplus::InterpolationModeHighQualityBicubic);
                const int sourceW=bmp->GetWidth(),sourceH=sourceW*73/270;
                g.DrawImage(bmp.get(),Gdiplus::Rect(x+1,71,270,73),0,(bmp->GetHeight()-sourceH)/2,
                    sourceW,sourceH,Gdiplus::UnitPixel);
            }
            label(dc,x+8,145,256,35,brand[c],ink[c],20,DT_CENTER,true);
            for(int row=0;row<6;++row) {
                int id=layout[c*6+row],y=rowY(row);
                double v=seen[id]=controller->getParamNormalized(id);
                fill(dc,x+9,y,254,39,RGB(22,46,60));
                const wchar_t* title=hybrid && id==Character?L"Morph":wide(titles[id]);
                label(dc,x+18,y,102,38,title,paper,15);
                wchar_t text[64]{};
                const double value=plain(id,v);
                if(id==Voice && hybrid) swprintf_s(text,L"%s  +",wide(option(Hybrid,hybrid)));
                else if(list(id)) swprintf_s(text,L"%s  +",wide(option(id,int(value))));
                else if(id==Attack) swprintf_s(text,L"%.1f ms",value);
                else if(id==Level) swprintf_s(text,L"%.1f dB",value);
                else if(id==Tempo) swprintf_s(text,L"%.1f BPM",value);
                else swprintf_s(text,L"%.2f",value);
                label(dc,x+116,y,137,38,text,ink[c],15,DT_RIGHT,true);
                if(!list(id)) fill(dc,x+9,y+37,int(254*v),2,ink[c]);
            }
        }
        label(dc,17,472,844,30,L"Drag up or down to adjust.   Right-click to reset.   Your DAW sets the tempo when available.",dim,14);
        BitBlt(dest,0,0,width,height,dc,0,0,SRCCOPY);SelectObject(dc,old);DeleteObject(surface);DeleteDC(dc);
    }
public:
    explicit Board(EditController* owner):EditorView(owner) {rect=ViewRect(0,0,width,height);}
    ~Board() override {if(isAttached()) removed();}
    tresult PLUGIN_API isPlatformTypeSupported(FIDString type) override {
        return type && !std::strcmp(type,kPlatformTypeHWND)?kResultTrue:kResultFalse;
    }
    tresult PLUGIN_API attached(void* parent,FIDString type) override {
        if(!parent || isAttached() || isPlatformTypeSupported(type)!=kResultTrue) return kResultFalse;
        window=CreateWindowExW(0,L"STATIC",L"MESI",WS_CHILD|SS_NOTIFY,0,0,width,height,
                                static_cast<HWND>(parent),nullptr,nullptr,nullptr);
        if(!window || !SetWindowSubclass(window,callback,1,reinterpret_cast<DWORD_PTR>(this))) {
            if(window) DestroyWindow(window);
            window=nullptr;return kResultFalse;
        }
        Gdiplus::GdiplusStartupInput info;
        if(Gdiplus::GdiplusStartup(&token,&info,nullptr)==Gdiplus::Ok)
            for(int i=0;i<3;++i) cards[i].load(i);
        SetTimer(window,1,67,nullptr);ShowWindow(window,SW_SHOWNOACTIVATE);
        return EditorView::attached(parent,type);
    }
    tresult PLUGIN_API removed() override {
        if(window) {finish();KillTimer(window,1);DestroyWindow(window);window=nullptr;}
        for(auto& card:cards) card.unload();
        if(token) Gdiplus::GdiplusShutdown(token);
        token=0;
        return EditorView::removed();
    }
};
}
IPlugView* editor(EditController* owner) {return new Board(owner);}
}
