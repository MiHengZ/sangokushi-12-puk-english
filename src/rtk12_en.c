/* RTK12_EN.dll - add-on of the English patch for Sangokushi 12 with Power Up Kit.
 *
 * The game makes its whole picture itself and copies it to its window with GDI, and shows films in an MCI window.
 * Steam's overlay and the recorders of graphics drivers see neither.  This add-on
 *   1. catches the finished picture at the one place where the game copies it (0x1d840f0) and shows it through
 *      Direct3D 11 with a flip-model swap chain (or Direct3D 9),
 *   2. plays the films itself (decoded with FFmpeg, see film.h) and shows them as part of that picture,
 *   3. brings Steam's overlay into the game, which Steam itself only puts into the launcher,
 *   4. asks Windows for "raw" sound, so that noise cancelling for calls does not spoil it during a recording.
 * San12WPK_EN.exe loads it just before it makes its window; without this file the game runs as it always did.
 * Settings: San12WPK_EN_Launcher.ini, section [Output]:  Direct3D=1 (11), 2 (9), 0 (GDI, as the original)
 *           SoundRaw=1/0   SteamOverlay=1/0.      Log: RTK12_EN.log
 * Method and most of the Direct3D code: RTK4 / RTK9 add-ons (OVERLAY_RECORDING_FIX.md). */
#define _WIN32_WINNT 0x0601
#define CINTERFACE
#define COBJMACROS
#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include <math.h>
#include <d3d9.h>
#include <d3d11.h>
#include <dxgi1_3.h>
#include <d3dcompiler.h>

static char g_dir[MAX_PATH]; static HWND g_wnd; static CRITICAL_SECTION g_cs; static HANDLE g_ev; static WNDPROC g_proc;
static void logmsg(const char *f, ...)
{
    char p[MAX_PATH + 32], b[700]; va_list a; FILE *h; static volatile LONG first; int n;
    va_start(a, f); n = _vsnprintf(b, sizeof b - 1, f, a); va_end(a); b[n < 0 ? (int)sizeof b - 1 : n] = 0;
    _snprintf(p, sizeof p, "%s\\RTK12_EN.log", g_dir); h = fopen(p, InterlockedExchange(&first, 1) ? "a" : "w");
    if (h) { fprintf(h, "%7lu %s\n", GetTickCount() % 10000000, b); fclose(h); }
}
static void ini_path(char *p) { _snprintf(p, MAX_PATH + 32, "%s\\San12WPK_EN_Launcher.ini", g_dir); }
static int ini_get(const char *k, int d) { char p[MAX_PATH + 32]; ini_path(p); return GetPrivateProfileIntA("Output", k, d, p); }
static void ini_set(const char *k, int v) { char p[MAX_PATH + 32], b[16]; ini_path(p); _snprintf(b, 16, "%d", v); WritePrivateProfileStringA("Output", k, b, p); }

/* the film that is being shown, if any (film.h); pixels under g_cs */
static struct {
    HWND wnd; int vis, fw, fh, fresh, got; RECT crop, dst; uint32_t *px;
    volatile int state; volatile long vol;
} F;
static HWND g_oldfilm;                                   /* a film that had to stay in Windows' own film window */

#include "raw.h"
static int caret_rect(RECT *r);
#include "output.h"
#include "film.h"

/* ------------------------------------------------------------------ the game's picture */
static HDC WINAPI my_getdc(HWND w)                       /* 0x1d84110: the window's device context -> our canvas */
{
    HDC d; if (w != g_wnd || !X.on) return GetDC(w);
    EnterCriticalSection(&g_cs); d = canvas(); if (!d) { LeaveCriticalSection(&g_cs); return GetDC(w); }
    return d;                                            /* my_reldc leaves */
}
static int WINAPI my_reldc(HWND w, HDC d)                /* 0x1d8416b */
{
    if (!d || d != X.dc) return ReleaseDC(w, d);
    GdiFlush(); X.fresh = 0; LeaveCriticalSection(&g_cs); SetEvent(g_ev); return 1;
}
static BOOL WINAPI my_blit(HDC d, int x, int y, int w, int h, HDC s, int sx, int sy, DWORD op)      /* 0x1d84150 */
{
    if (d == X.dc && d) { RECT r; SetRect(&r, x, y, x + w, y + h); UnionRect(&X.dirty, &X.dirty, &r); }
    return BitBlt(d, x, y, w, h, s, sx, sy, op);
}
static void *p_getdc = my_getdc, *p_reldc = my_reldc, *p_blit = my_blit;

/* ------------------------------------------------------------------ the text cursor: Windows draws it into the window, where nobody would see it */
static struct { int have, w, h, x, y, hide; DWORD t; } C;
static void c_touch(void) { C.t = GetTickCount(); X.all = 1; SetEvent(g_ev); }
static BOOL WINAPI my_create(HWND w, HBITMAP b, int cx, int cy) { EnterCriticalSection(&g_cs); C.have = 1; C.hide = 1; C.w = cx > 0 ? cx : 2; C.h = cy; c_touch(); LeaveCriticalSection(&g_cs); return CreateCaret(w, b, cx, cy); }
static BOOL WINAPI my_destroy(void) { EnterCriticalSection(&g_cs); C.have = 0; c_touch(); LeaveCriticalSection(&g_cs); return DestroyCaret(); }
static BOOL WINAPI my_place(int x, int y) { EnterCriticalSection(&g_cs); C.x = x; C.y = y; c_touch(); LeaveCriticalSection(&g_cs); return SetCaretPos(x, y); }
static BOOL WINAPI my_show(HWND w) { EnterCriticalSection(&g_cs); if (C.hide) C.hide--; c_touch(); LeaveCriticalSection(&g_cs); return ShowCaret(w); }
static BOOL WINAPI my_hide(HWND w) { EnterCriticalSection(&g_cs); C.hide++; c_touch(); LeaveCriticalSection(&g_cs); return HideCaret(w); }
static int caret_rect(RECT *r)                           /* is it to be seen right now, and where */
{
    UINT b = GetCaretBlinkTime(); if (!C.have || C.hide || C.h <= 0) return 0;
    if (b && b != INFINITE && ((GetTickCount() - C.t) / b & 1)) return 0;
    SetRect(r, C.x, C.y, C.x + C.w, C.y + C.h); return 1;
}

/* ------------------------------------------------------------------ into the game */
static int put(DWORD at, const void *want, const void *with, int n)
{
    DWORD o; if (want && memcmp((void *)at, want, n)) { logmsg("unexpected program at %08lx", at); return 0; }
    if (!VirtualProtect((void *)at, n, PAGE_EXECUTE_READWRITE, &o)) return 0;
    memcpy((void *)at, with, n); VirtualProtect((void *)at, n, o, &o); FlushInstructionCache(GetCurrentProcess(), (void *)at, n); return 1;
}
static int put_ptr(DWORD at, DWORD was, DWORD is) { return put(at, &was, &is, 4); }
static int import(const char *dll, const char *name, void *f)      /* the program's own table of Windows functions */
{
    BYTE *b = (BYTE *)GetModuleHandleA(NULL); IMAGE_NT_HEADERS *n = (void *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_IMPORT_DESCRIPTOR *d = (void *)(b + n->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress); DWORD *t, v = (DWORD)f; void *real = (void *)GetProcAddress(GetModuleHandleA(dll), name);
    for (; d->Name; d++) if (!lstrcmpiA((char *)b + d->Name, dll)) for (t = (DWORD *)(b + d->FirstThunk); *t; t++) {
        IMAGE_IMPORT_BY_NAME *q; DWORD *o = d->OriginalFirstThunk ? (DWORD *)(b + d->OriginalFirstThunk) + (t - (DWORD *)(b + d->FirstThunk)) : NULL;
        if (o && !(*o & IMAGE_ORDINAL_FLAG)) { q = (void *)(b + *o); if (!strcmp((char *)q->Name, name)) return put((DWORD)t, NULL, &v, 4); }
        else if (!o && (void *)*t == real) return put((DWORD)t, NULL, &v, 4); }
    logmsg("%s not found", name); return 0;
}
static LRESULT CALLBACK my_proc(HWND w, UINT m, WPARAM a, LPARAM b)
{
    if (m == WM_DESTROY) out_stop();
    if (m == WM_ERASEBKGND && X.on && !g_oldfilm) return 1;
    if (m == WM_SIZE || m == WM_ACTIVATEAPP || m == WM_DISPLAYCHANGE) { X.all = 1; SetEvent(g_ev); }
    return CallWindowProcA(g_proc, w, m, a, b);
}
static HWND WINAPI my_window(DWORD ex, LPCSTR cls, LPCSTR name, DWORD st, int x, int y, int w, int h, HWND p, HMENU m, HINSTANCE i, LPVOID v)
{
    static int once; HWND r; int d3d = ini_get("Direct3D", 1);
    if (!g_wnd && !once++) { out_room(); steam_overlay(); raw_sound(); }
    r = CreateWindowExA(ex, cls, name, st, x, y, w, h, p, m, i, v);
    if (r && !g_wnd && once) {
        g_wnd = r;
        if (!d3d) logmsg("Direct3D is off, using GDI");
        else {
            static const DWORD G = 0x1df43e4, R = 0x1df43e8, B = 0x1df4074; DWORD t;
            if (memcmp((void *)0x1d84112, &G, 4) || memcmp((void *)0x1d8416d, &R, 4) || memcmp((void *)0x1d84152, &B, 4)) { logmsg("another program, using GDI"); return r; }
            import("MSVFW32.dll", "MCIWndCreateA", my_mciwnd); import("USER32.dll", "ShowWindow", my_showwindow);
            import("USER32.dll", "CreateCaret", my_create); import("USER32.dll", "DestroyCaret", my_destroy); import("USER32.dll", "SetCaretPos", my_place); import("USER32.dll", "ShowCaret", my_show); import("USER32.dll", "HideCaret", my_hide);
            put_ptr(0x1d84112, G, (DWORD)&p_getdc); put_ptr(0x1d8416d, R, (DWORD)&p_reldc); put_ptr(0x1d84152, B, (DWORD)&p_blit);
            X.api = d3d == 2 ? 9 : 11; X.on = 1; g_proc = (WNDPROC)SetWindowLongA(r, GWL_WNDPROC, (LONG)my_proc);
            CloseHandle(CreateThread(NULL, 0, out_thread, NULL, 0, &t));
        }
    }
    return r;
}
BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID v)
{
    char *p;
    if (why == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h); GetModuleFileNameA(h, g_dir, sizeof g_dir - 1); p = strrchr(g_dir, '\\'); if (p) *p = 0;
        InitializeCriticalSection(&g_cs); g_ev = CreateEventA(NULL, FALSE, FALSE, NULL);
        logmsg("RTK12_EN.dll 1.1b"); import("USER32.dll", "CreateWindowExA", my_window);
    }
    return TRUE;
}
