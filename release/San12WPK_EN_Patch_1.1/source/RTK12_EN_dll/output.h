/* ------------------------------------------------------------------ the way to the desktop
 * The game's picture is kept in the canvas (X.px, under g_cs).  A thread of its own shows it through Direct3D 11 or 9,
 * at least 60 times a second even when nothing changes; films and the text cursor are put on top while showing.
 * Direct3D objects belong to that thread alone.  It never holds g_cs while it calls something that may wait for the
 * game's window (making devices, Present). */
static struct {
    volatile int on, stop, stopped; int api, fresh, all, fails, told, w, h, cw, ch; LONG frames; RECT dirty, caret; DWORD born; LARGE_INTEGER shown;
    HDC dc; HBITMAP bmp, old; uint32_t *px;
    IDirect3D9 *d3d; IDirect3DDevice9 *dev; IDirect3DTexture9 *sys, *tex, *ftex; int tw, th, ftw, fth;
} X;      /* w,h: size of the canvas; cw,ch: the same, as the presenting thread knows it */
static void e_gone(void);
static HDC canvas(void)                                  /* g_cs is held */
{
    RECT c; BITMAPINFO bi; int w, h;
    GetClientRect(g_wnd, &c); w = c.right; h = c.bottom; if (w < 1 || h < 1) { if (X.dc) return X.dc; w = h = 1; }      /* minimised: keep what there is */
    if (X.dc && w == X.w && h == X.h) return X.dc;
    if (X.dc) { SelectObject(X.dc, X.old); DeleteObject(X.bmp); DeleteDC(X.dc); X.dc = NULL; X.px = NULL; }
    memset(&bi, 0, sizeof bi); bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -h; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
    X.dc = CreateCompatibleDC(NULL); X.bmp = CreateDIBSection(X.dc, &bi, DIB_RGB_COLORS, (void **)&X.px, NULL, 0);
    if (!X.bmp) { DeleteDC(X.dc); X.dc = NULL; X.on = 0; logmsg("no memory for the picture, using GDI"); return NULL; }
    X.old = SelectObject(X.dc, X.bmp); X.w = w; X.h = h; X.fresh = X.all = 1; logmsg("picture %dx%d", w, h); InvalidateRect(g_wnd, NULL, FALSE); return X.dc;
}
static void out_textures_gone(void)
{
    if (X.ftex) IDirect3DTexture9_Release(X.ftex); if (X.tex) IDirect3DTexture9_Release(X.tex); if (X.sys) IDirect3DTexture9_Release(X.sys); X.tex = X.sys = X.ftex = NULL; X.tw = X.th = X.ftw = X.fth = 0;
}
static void out_device_gone(void) { e_gone(); out_textures_gone(); if (X.dev) IDirect3DDevice9_Release(X.dev); X.dev = NULL; }
static void out_gdi(const char *why, HRESULT h)          /* give up on Direct3D for this session */
{
    logmsg("Direct3D: %s (%08lx), using GDI instead", why, h);
    out_device_gone(); if (X.d3d) IDirect3D9_Release(X.d3d); X.d3d = NULL; X.on = 0; InvalidateRect(g_wnd, NULL, FALSE);
}
/* Under g_cs: which part has to go up to the graphics card; cursor included */
static int out_part(RECT *r)
{
    RECT c, k; SetRect(&c, 0, 0, X.w, X.h); if (!caret_rect(&k) || !IntersectRect(&k, &k, &c)) SetRectEmpty(&k);
    if (!EqualRect(&k, &X.caret)) { UnionRect(&X.dirty, &X.dirty, &k); UnionRect(&X.dirty, &X.dirty, &X.caret); X.caret = k; }
    *r = X.dirty; if (X.all) *r = c; SetRectEmpty(&X.dirty); X.all = 0; return IntersectRect(r, r, &c);
}
static void out_caret(void)                              /* turns the colours below the cursor round; twice = as it was */
{
    int x, y; for (y = X.caret.top; y < X.caret.bottom; y++) for (x = X.caret.left; x < X.caret.right; x++) X.px[y * X.w + x] ^= 0xffffff;
}
static void out_params(D3DPRESENT_PARAMETERS *p)
{
    memset(p, 0, sizeof *p); p->Windowed = TRUE; p->SwapEffect = D3DSWAPEFFECT_DISCARD; p->hDeviceWindow = g_wnd; p->BackBufferCount = 1;
    p->BackBufferWidth = X.cw; p->BackBufferHeight = X.ch; p->BackBufferFormat = D3DFMT_X8R8G8B8; p->PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
}
static int out_ready(void)                               /* a working device and textures of the right size */
{
    D3DPRESENT_PARAMETERS p; HRESULT h; int i;
    if (!X.d3d) {
        IDirect3D9 *(WINAPI *make)(UINT) = NULL; HMODULE m = LoadLibraryA("d3d9.dll"); if (m) make = (void *)GetProcAddress(m, "Direct3DCreate9");
        if (!make || !(X.d3d = make(D3D_SDK_VERSION))) { out_gdi("not available", 0); return 0; }
    }
    if (X.dev && (h = IDirect3DDevice9_TestCooperativeLevel(X.dev)) != D3D_OK) {
        if (h == D3DERR_DEVICELOST) return 0;             /* locked screen and the like: wait */
        out_textures_gone(); out_params(&p);
        if (h != D3DERR_DEVICENOTRESET || FAILED(IDirect3DDevice9_Reset(X.dev, &p))) out_device_gone();
        X.all = 1; F.fresh = 1;
    }
    if (!X.dev) {
        static const DWORD vp[2] = { D3DCREATE_HARDWARE_VERTEXPROCESSING, D3DCREATE_SOFTWARE_VERTEXPROCESSING };
        UINT a = 0, n = IDirect3D9_GetAdapterCount(X.d3d), k; HMONITOR mon = MonitorFromWindow(g_wnd, MONITOR_DEFAULTTONEAREST); D3DADAPTER_IDENTIFIER9 id;
        for (k = 0; k < n; k++) if (IDirect3D9_GetAdapterMonitor(X.d3d, k) == mon) a = k;
        for (i = 0, h = E_FAIL; i < 2 && FAILED(h); i++) { out_params(&p);
            h = IDirect3D9_CreateDevice(X.d3d, a, D3DDEVTYPE_HAL, g_wnd, vp[i] | D3DCREATE_FPU_PRESERVE | D3DCREATE_MULTITHREADED | D3DCREATE_NOWINDOWCHANGES, &p, &X.dev); }
        if (FAILED(h)) { X.dev = NULL; if (++X.fails > 20) out_gdi("no device", h); return 0; }
        X.all = 1; F.fresh = 1;
        if (!X.born) { X.born = GetTickCount() | 1; if (SUCCEEDED(IDirect3D9_GetAdapterIdentifier(X.d3d, a, 0, &id))) logmsg("Direct3D 9 on %s, %dx%d", id.Description, X.cw, X.ch); }
        out_textures_gone();
    } else if (X.tw && (X.tw != X.cw || X.th != X.ch)) {
        out_textures_gone(); out_params(&p); h = IDirect3DDevice9_Reset(X.dev, &p); X.all = 1; F.fresh = 1;
        if (FAILED(h)) { out_device_gone(); if (++X.fails > 20) out_gdi("no new size", h); return 0; }
    }
    if (!X.tex) {
        if (FAILED(h = IDirect3DDevice9_CreateTexture(X.dev, X.cw, X.ch, 1, 0, D3DFMT_X8R8G8B8, D3DPOOL_SYSTEMMEM, &X.sys, NULL)) ||
            FAILED(h = IDirect3DDevice9_CreateTexture(X.dev, X.cw, X.ch, 1, 0, D3DFMT_X8R8G8B8, D3DPOOL_DEFAULT, &X.tex, NULL))) {
            out_device_gone(); if (++X.fails > 20) out_gdi("no texture", h); return 0; }
        X.tw = X.cw; X.th = X.ch; X.all = 1;
    }
    return 1;
}
#include "output11.h"
static void out_room(void);
static void out_modules(void)                            /* for the log: which of them came along */
{
    static const char *const m[][2] = { { "GameOverlayRenderer.dll", "Steam overlay" }, { "nvspcap.dll", "Nvidia capture" }, { "graphics-hook32.dll", "OBS game capture" }, { "RTSSHooks.dll", "RivaTuner" } }; int i;
    if (X.told || (int)(GetTickCount() - X.born) < 8000) return;
    X.told = 1; for (i = 0; i < 4; i++) if (i < 2 || GetModuleHandleA(m[i][0])) logmsg("%s: %s", m[i][1], GetModuleHandleA(m[i][0]) ? "loaded in the game" : "not loaded in the game");
    out_room();
}
static void out_room(void)                               /* for the log: the game is a 2 GB program and takes 0.9 GB at once */
{
    MEMORY_BASIC_INFORMATION m; char *p = NULL; SIZE_T all = 0, big = 0; while (VirtualQuery(p, &m, sizeof m)) { if (m.State == MEM_FREE) { all += m.RegionSize; if (m.RegionSize > big) big = m.RegionSize; } p = (char *)m.BaseAddress + m.RegionSize; if (!p) break; }
#ifdef MAP
    { char *a = NULL, *b0 = NULL; SIZE_T sum = 0; DWORD ty = 0, st = 0; p = NULL; while (VirtualQuery(p, &m, sizeof m)) { if (m.State != MEM_FREE && m.AllocationBase == b0) { sum += m.RegionSize; if (m.State == MEM_COMMIT) st += m.RegionSize; } else { if (sum >= 8 << 20) { char fn[MAX_PATH] = ""; if (ty == MEM_IMAGE) GetModuleFileNameA((HMODULE)b0, fn, sizeof fn); logmsg("   %p %5lu MB (%lu used) %s %s", b0, (DWORD)(sum >> 20), st >> 20, ty == MEM_IMAGE ? "image" : ty == MEM_MAPPED ? "mapped" : "private", fn); } b0 = m.State == MEM_FREE ? NULL : m.AllocationBase; ty = m.Type; sum = m.State == MEM_FREE ? 0 : m.RegionSize; st = m.State == MEM_COMMIT ? m.RegionSize : 0; } a = p; p = (char *)m.BaseAddress + m.RegionSize; if (!p) break; } (void)a; }
#endif
    logmsg("free addresses: %lu MB, largest piece %lu MB", (DWORD)(all >> 20), (DWORD)(big >> 20));
}
static void quad9(IDirect3DTexture9 *t, const RECT *r)
{
    struct { float x, y, z, r, u, v; } q[4]; int i;
    for (i = 0; i < 4; i++) { q[i].x = (i & 1 ? r->right : r->left) - .5f; q[i].y = (i & 2 ? r->bottom : r->top) - .5f; q[i].z = 0; q[i].r = 1; q[i].u = i & 1; q[i].v = i >> 1; }
    IDirect3DDevice9_SetTexture(X.dev, 0, (IDirect3DBaseTexture9 *)t); IDirect3DDevice9_DrawPrimitiveUP(X.dev, D3DPT_TRIANGLESTRIP, 2, q, sizeof q[0]);
}
static void out_flip9(void)
{
    IDirect3DDevice9 *d; D3DLOCKED_RECT l; RECT r, fr; HRESULT h; int y, up = 0, film = 0;
    if (!out_ready()) return;
    d = X.dev;
    EnterCriticalSection(&g_cs);
    if (!X.px || X.w != X.tw || X.h != X.th) { LeaveCriticalSection(&g_cs); return; }
    if (out_part(&r) && SUCCEEDED(IDirect3DTexture9_LockRect(X.sys, 0, &l, &r, 0))) {
        out_caret(); for (y = r.top; y < r.bottom; y++) memcpy((char *)l.pBits + (y - r.top) * l.Pitch, X.px + y * X.w + r.left, (r.right - r.left) * 4);
        out_caret(); IDirect3DTexture9_UnlockRect(X.sys, 0); up = 1;
    }
    if (F.vis && F.px) {
        int w = F.crop.right - F.crop.left, hh = F.crop.bottom - F.crop.top; film = 1; fr = F.dst;
        if (!X.ftex || X.ftw != w || X.fth != hh) { if (X.ftex) IDirect3DTexture9_Release(X.ftex); X.ftex = NULL; if (FAILED(IDirect3DDevice9_CreateTexture(d, w, hh, 1, D3DUSAGE_DYNAMIC, D3DFMT_X8R8G8B8, D3DPOOL_DEFAULT, &X.ftex, NULL))) film = 0; X.ftw = w; X.fth = hh; F.fresh = 1; }
        if (film && F.fresh && SUCCEEDED(IDirect3DTexture9_LockRect(X.ftex, 0, &l, NULL, D3DLOCK_DISCARD))) {
            for (y = 0; y < hh; y++) memcpy((char *)l.pBits + y * l.Pitch, F.px + (y + F.crop.top) * F.fw + F.crop.left, w * 4); IDirect3DTexture9_UnlockRect(X.ftex, 0); F.fresh = 0; }
    }
    LeaveCriticalSection(&g_cs);
    if (up) IDirect3DDevice9_UpdateTexture(d, (IDirect3DBaseTexture9 *)X.sys, (IDirect3DBaseTexture9 *)X.tex);
    IDirect3DDevice9_Clear(d, 0, NULL, D3DCLEAR_TARGET, 0, 1, 0);
    if (SUCCEEDED(IDirect3DDevice9_BeginScene(d))) {
        RECT c; SetRect(&c, 0, 0, X.tw, X.th);
        IDirect3DDevice9_SetRenderState(d, D3DRS_ZENABLE, FALSE); IDirect3DDevice9_SetRenderState(d, D3DRS_LIGHTING, FALSE); IDirect3DDevice9_SetRenderState(d, D3DRS_CULLMODE, D3DCULL_NONE);
        IDirect3DDevice9_SetRenderState(d, D3DRS_ALPHABLENDENABLE, FALSE); IDirect3DDevice9_SetRenderState(d, D3DRS_ALPHATESTENABLE, FALSE); IDirect3DDevice9_SetRenderState(d, D3DRS_SCISSORTESTENABLE, FALSE);
        IDirect3DDevice9_SetTextureStageState(d, 0, D3DTSS_COLOROP, D3DTOP_SELECTARG1); IDirect3DDevice9_SetTextureStageState(d, 0, D3DTSS_COLORARG1, D3DTA_TEXTURE);
        IDirect3DDevice9_SetSamplerState(d, 0, D3DSAMP_MINFILTER, D3DTEXF_POINT); IDirect3DDevice9_SetSamplerState(d, 0, D3DSAMP_MAGFILTER, D3DTEXF_POINT);
        IDirect3DDevice9_SetSamplerState(d, 0, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP); IDirect3DDevice9_SetSamplerState(d, 0, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
        IDirect3DDevice9_SetVertexShader(d, NULL); IDirect3DDevice9_SetPixelShader(d, NULL); IDirect3DDevice9_SetFVF(d, D3DFVF_XYZRHW | D3DFVF_TEX1);
        quad9(X.tex, &c);
        if (film) { IDirect3DDevice9_SetSamplerState(d, 0, D3DSAMP_MINFILTER, D3DTEXF_LINEAR); IDirect3DDevice9_SetSamplerState(d, 0, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR); quad9(X.ftex, &fr); }
        IDirect3DDevice9_EndScene(d);
    }
    h = IDirect3DDevice9_Present(d, NULL, NULL, NULL, NULL); if (SUCCEEDED(h)) { X.fails = 0; X.frames++; }   /* a lost device is dealt with next time */
}
static void out_flip(void)
{
    int go;
    if (g_oldfilm) { if (IsWindow(g_oldfilm) && (IsWindowVisible(g_oldfilm) || X.api == 9)) return; if (!IsWindow(g_oldfilm)) { g_oldfilm = NULL; X.all = 1; } }
    if (!X.on || IsIconic(g_wnd) || !IsWindowVisible(g_wnd)) return;
    EnterCriticalSection(&g_cs); go = X.px && !X.fresh; X.cw = X.w; X.ch = X.h; LeaveCriticalSection(&g_cs);
    if (!go) return;
    QueryPerformanceCounter(&X.shown);
    if (X.api == 11) e_flip(); if (X.api == 9 && X.on) out_flip9();
    if (X.born) out_modules();
}
static DWORD out_wait(void)                              /* how long to sleep before the same picture is shown again */
{
    static LARGE_INTEGER f; LARGE_INTEGER n; double left;
    if (!X.on) return INFINITE;
    if (IsIconic(g_wnd)) return 100;
    if (!f.QuadPart) QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&n); left = 1000 / 60. - (double)(n.QuadPart - X.shown.QuadPart) * 1000 / f.QuadPart;
    return left > 0 && left < 17 ? (DWORD)(left + .5) : 0;
}
static DWORD WINAPI out_thread(void *u)
{
    DWORD t = 0; LONG n = 0; CoInitializeEx(NULL, COINIT_MULTITHREADED); timeBeginPeriod(1);
    while (!X.stop) {
        WaitForSingleObject(g_ev, out_wait()); if (X.stop) break;
        out_flip(); if (!X.on) break;
        if (X.frames == n) Sleep(5);                     /* nothing to show yet: do not spin */
        n = X.frames;
        if (X.born && GetTickCount() - t > 60000) { static LONG was; static int n; if (t && n < 5) { n++; logmsg("%ld pictures in the last minute", X.frames - was); out_room(); } was = X.frames; t = GetTickCount(); }
    }
    out_device_gone(); if (X.d3d) IDirect3D9_Release(X.d3d); X.d3d = NULL; X.stopped = 1; return 0;
}
static void out_stop(void)                               /* the window goes away: end Direct3D first, but never hang on it */
{
    DWORD t = GetTickCount(); MSG m; if (!X.on) return;
    X.on = 0; X.stop = 1; SetEvent(g_ev);
    while (!X.stopped && GetTickCount() - t < 1000) { PeekMessageA(&m, NULL, 0, 0, PM_NOREMOVE | PM_QS_SENDMESSAGE); Sleep(2); }
    logmsg("the end, %ld pictures", X.frames);
}
/* Steam puts its overlay into the program that it starts, here the launcher, but it does not reach the game
 * that the launcher starts.  So fetch it from Steam's own folder, before the window and Direct3D exist. */
static void steam_overlay(void)
{
    char id[32], p[MAX_PATH + 40]; DWORD n = MAX_PATH; HKEY k; LONG e; HMODULE m;
    if (!ini_get("Direct3D", 1) || !ini_get("SteamOverlay", 1)) return;
    if (GetModuleHandleA("GameOverlayRenderer.dll")) { logmsg("Steam overlay: came with the game"); return; }
    if (!GetEnvironmentVariableA("SteamOverlayGameId", id, sizeof id) && !GetEnvironmentVariableA("SteamGameId", id, sizeof id)) { logmsg("Steam overlay: not started by Steam"); return; }
    if (RegOpenKeyExA(HKEY_CURRENT_USER, "Software\\Valve\\Steam", 0, KEY_READ, &k)) { logmsg("Steam overlay: Steam not found"); return; }
    e = RegQueryValueExA(k, "SteamPath", NULL, NULL, (BYTE *)p, &n); RegCloseKey(k); if (e || !n) { logmsg("Steam overlay: Steam's folder not found"); return; }
    p[n < MAX_PATH ? n : MAX_PATH - 1] = 0; for (n = 0; p[n]; n++) if (p[n] == '/') p[n] = '\\';
    lstrcatA(p, "\\GameOverlayRenderer.dll"); m = LoadLibraryA(p); logmsg("Steam overlay: %s for game %s (%lu)", m ? "loaded" : "could not be loaded", id, m ? 0 : GetLastError());
}
