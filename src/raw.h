/* ------------------------------------------------------------------ raw sound for everything
 * DirectSound, waveOut and the sound of films all end in WASAPI (IAudioClient::Initialize in AudioSes.dll)
 * inside the game's own process.  Here every such stream is asked to be "raw", so that the noise cancelling
 * for calls, which some laptops switch on while a recorder holds the microphone, leaves the game alone.
 * SoundRaw=0 in the settings switches this off. */
#include <mmdeviceapi.h>
#include <audioclient.h>
static const GUID r_enum = { 0xBCDE0395, 0xE52F, 0x467C, { 0x8E, 0x3D, 0xC4, 0x57, 0x92, 0x91, 0x69, 0x2E } }, r_ienum = { 0xA95664D2, 0x9614, 0x4F35, { 0xA7, 0x46, 0xDE, 0x8D, 0xB6, 0x36, 0x17, 0xE6 } },
    r_client = { 0x1CB9AD4C, 0xDBFA, 0x4C32, { 0xB1, 0x78, 0xC2, 0xF5, 0x68, 0xA7, 0x03, 0xB2 } }, r_client2 = { 0x726778CD, 0xF60A, 0x4EDA, { 0x82, 0xDE, 0xE4, 0x76, 0x10, 0xCD, 0x78, 0xAA } };
typedef HRESULT (WINAPI *RawInit)(IAudioClient *, AUDCLNT_SHAREMODE, DWORD, REFERENCE_TIME, REFERENCE_TIME, const WAVEFORMATEX *, LPCGUID);
static struct { void **v; RawInit f; } r_tab[4]; static int r_tabs; static volatile LONG r_off;
static const GUID r_client3 = { 0x7ED4EE07, 0x8E67, 0x4CD4, { 0x8C, 0x1A, 0x2B, 0x7A, 0x59, 0x87, 0xAD, 0x42 } };
static HRESULT raw_props(IAudioClient *c, int raw)
{
    struct { UINT32 cb; BOOL offload; int cat; int opt; } p = { 16, FALSE, raw ? 11 /* media */ : 0, raw }; IAudioClient2 *c2; HRESULT h = c->lpVtbl->QueryInterface(c, &r_client2, (void **)&c2);
    if (SUCCEEDED(h)) { h = c2->lpVtbl->SetClientProperties(c2, (void *)&p); c2->lpVtbl->Release(c2); } return h;
}
static HRESULT WINAPI h_rawinit(IAudioClient *c, AUDCLNT_SHAREMODE mode, DWORD fl, REFERENCE_TIME a, REFERENCE_TIME b, const WAVEFORMATEX *f, LPCGUID s)
{
    static LONG n; HRESULT h, p = E_FAIL; RawInit o_rawinit = r_tab[0].f; int i;
    for (i = 0; i < r_tabs; i++) if (r_tab[i].v == *(void ***)c) o_rawinit = r_tab[i].f;
    if (!r_off && mode == AUDCLNT_SHAREMODE_SHARED && !(fl & AUDCLNT_STREAMFLAGS_LOOPBACK)) p = raw_props(c, 1);
    h = o_rawinit(c, mode, fl, a, b, f, s);
    if (FAILED(h) && SUCCEEDED(p)) { p = h; r_off = 1;            /* refused: leave this and all later streams as they were */
        raw_props(c, 0); h = o_rawinit(c, mode, fl, a, b, f, s); }
    if (InterlockedIncrement(&n) <= 30) logmsg("sound stream %ld: %lu Hz, %s (%08lx)%s", n, f ? f->nSamplesPerSec : 0, SUCCEEDED(p) ? "raw" : "with effects", p, FAILED(h) ? ", refused" : "");
    return h;
}
static HRESULT raw_table(IUnknown *c)                     /* all these objects share their tables of functions; Initialize is the fourth */
{
    void **v = *(void ***)c; HMODULE m; DWORD o; int i;
    for (i = 0; i < r_tabs; i++) if (r_tab[i].v == v) return S_OK;
    if (r_tabs == 4 || v[3] == (void *)h_rawinit) return S_OK;
    GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, (LPCSTR)v, &m);
    if (!VirtualProtect(v + 3, sizeof *v, PAGE_READWRITE, &o)) return E_ACCESSDENIED;
    r_tab[r_tabs].v = v; r_tab[r_tabs].f = (RawInit)v[3]; r_tabs++; v[3] = (void *)h_rawinit; VirtualProtect(v + 3, sizeof *v, o, &o); return S_OK;
}
static DWORD WINAPI raw_thread(void *u)
{
    IMMDeviceEnumerator *e = NULL; IMMDevice *d = NULL; IAudioClient *c = NULL; HRESULT h;
    CoInitializeEx(NULL, COINIT_MULTITHREADED);
    h = CoCreateInstance(&r_enum, NULL, CLSCTX_ALL, &r_ienum, (void **)&e); if (SUCCEEDED(h)) h = e->lpVtbl->GetDefaultAudioEndpoint(e, eRender, eConsole, &d); if (SUCCEEDED(h)) h = d->lpVtbl->Activate(d, &r_client, CLSCTX_ALL, NULL, (void **)&c);
    if (SUCCEEDED(h)) {
        const GUID *g[2] = { &r_client2, &r_client3 }; IUnknown *k; int i;
        h = raw_table((IUnknown *)c);
        for (i = 0; i < 2; i++) if (SUCCEEDED(c->lpVtbl->QueryInterface(c, g[i], (void **)&k))) { raw_table(k); k->lpVtbl->Release(k); }
    }
    logmsg("raw sound %s (%08lx, %d)", SUCCEEDED(h) ? "ready" : "not possible", h, r_tabs);
    if (c) c->lpVtbl->Release(c); if (d) d->lpVtbl->Release(d); if (e) e->lpVtbl->Release(e); return 0;      /* COM stays: the table belongs to it */
}
static void raw_sound(void)                              /* before the game opens any sound */
{
    HANDLE t; if (!ini_get("SoundRaw", 1)) { logmsg("raw sound is off"); return; }
    t = CreateThread(NULL, 0, raw_thread, NULL, 0, NULL); if (t) { WaitForSingleObject(t, 3000); CloseHandle(t); }
}
