/* ---- Direct3D 11, flip model
 * This is what Nvidia's recorder wants to see: it takes an unknown program for a game once its pictures
 * go straight to the display, which Windows only does for a flip-model swap chain that fills the screen
 * (C:\ProgramData\NVIDIA Corporation\ShadowPlay\CaptureCore.log: "bIFlip = 1", then "game[1]").
 * A window that has shown such pictures cannot go back to GDI or Direct3D 9. */
static struct {
    ID3D11Device *dev; ID3D11DeviceContext *ctx; IDXGISwapChain1 *sc; ID3D11Texture2D *tex, *ftex; ID3D11ShaderResourceView *srv, *fsrv;
    ID3D11VertexShader *vs; ID3D11PixelShader *ps, *fps; ID3D11SamplerState *smp; UINT flags; int flip, shown, w, h, tw, th, ftw, fth; DWORD wait;
} E;
#define DROP(T, p) do { if (p) T##_Release(p); p = NULL; } while (0)
static void e_gone(void)
{
    if (E.ctx) { ID3D11DeviceContext_ClearState(E.ctx); ID3D11DeviceContext_Flush(E.ctx); }
    DROP(ID3D11ShaderResourceView, E.fsrv); DROP(ID3D11Texture2D, E.ftex); DROP(ID3D11ShaderResourceView, E.srv); DROP(ID3D11Texture2D, E.tex); DROP(ID3D11SamplerState, E.smp); DROP(ID3D11PixelShader, E.fps); DROP(ID3D11PixelShader, E.ps); DROP(ID3D11VertexShader, E.vs);
    DROP(IDXGISwapChain1, E.sc); DROP(ID3D11DeviceContext, E.ctx); DROP(ID3D11Device, E.dev); E.w = E.h = E.tw = E.th = E.ftw = E.fth = 0;
}
static void e_shaders(void)                              /* without them the picture is simply copied */
{
    static const char vs[] = "void main(uint i : SV_VertexID, out float4 p : SV_Position, out float2 t : TEXCOORD0) { t = float2((i << 1) & 2, i & 2); p = float4(t.x * 2 - 1, 1 - t.y * 2, 0, 1); }";
    static const char ps[] = "Texture2D a : register(t0); float4 main(float4 p : SV_Position, float2 t : TEXCOORD0) : SV_Target { return float4(a.Load(int3(p.xy, 0)).rgb, 1); }";
    static const char fs[] = "Texture2D a : register(t0); SamplerState s : register(s0); float4 main(float4 p : SV_Position, float2 t : TEXCOORD0) : SV_Target { return float4(a.Sample(s, t).rgb, 1); }"; D3D11_SAMPLER_DESC sd;
    HMODULE m = LoadLibraryA("d3dcompiler_47.dll"); pD3DCompile c = m ? (pD3DCompile)(void *)GetProcAddress(m, "D3DCompile") : NULL; ID3DBlob *b = NULL;
    if (!c) return;
    if (SUCCEEDED(c(vs, sizeof vs - 1, NULL, NULL, NULL, "main", "vs_4_0", 0, 0, &b, NULL)) && b) { ID3D11Device_CreateVertexShader(E.dev, ID3D10Blob_GetBufferPointer(b), ID3D10Blob_GetBufferSize(b), NULL, &E.vs); ID3D10Blob_Release(b); b = NULL; }
    if (SUCCEEDED(c(ps, sizeof ps - 1, NULL, NULL, NULL, "main", "ps_4_0", 0, 0, &b, NULL)) && b) { ID3D11Device_CreatePixelShader(E.dev, ID3D10Blob_GetBufferPointer(b), ID3D10Blob_GetBufferSize(b), NULL, &E.ps); ID3D10Blob_Release(b); b = NULL; }
    if (SUCCEEDED(c(fs, sizeof fs - 1, NULL, NULL, NULL, "main", "ps_4_0", 0, 0, &b, NULL)) && b) { ID3D11Device_CreatePixelShader(E.dev, ID3D10Blob_GetBufferPointer(b), ID3D10Blob_GetBufferSize(b), NULL, &E.fps); ID3D10Blob_Release(b); }
    memset(&sd, 0, sizeof sd); sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sd.ComparisonFunc = D3D11_COMPARISON_NEVER; ID3D11Device_CreateSamplerState(E.dev, &sd, &E.smp);
}
static int e_fail(const char *why, HRESULT h)
{
    e_gone(); logmsg("Direct3D 11: %s (%08lx)%s", why, h, E.shown ? ", trying again" : "");
    if (E.shown) { E.wait = GetTickCount() + 1000; X.all = 1; } else X.api = 9;      /* nothing shown yet: Direct3D 9 can still take over */
    return 0;
}
static int e_ready(void)
{
    HRESULT h;
    if (!E.dev) {
        static const D3D_FEATURE_LEVEL fl[] = { D3D_FEATURE_LEVEL_11_0, D3D_FEATURE_LEVEL_10_1, D3D_FEATURE_LEVEL_10_0 };
        PFN_D3D11_CREATE_DEVICE make = NULL; HMODULE m; IDXGIDevice *gd = NULL; IDXGIAdapter *ad = NULL; IDXGIFactory2 *f = NULL; DXGI_SWAP_CHAIN_DESC1 d; DXGI_ADAPTER_DESC ds;
        static const struct { DXGI_SWAP_EFFECT e; UINT n; } way[] = { { DXGI_SWAP_EFFECT_FLIP_DISCARD, 3 }, { DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL, 3 } }; int i;
        if (E.wait && (int)(GetTickCount() - E.wait) < 0) return 0;
        m = LoadLibraryA("d3d11.dll"); if (m) make = (PFN_D3D11_CREATE_DEVICE)(void *)GetProcAddress(m, "D3D11CreateDevice"); if (!make) return e_fail("not available", 0);
        h = make(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0, fl, 3, D3D11_SDK_VERSION, &E.dev, NULL, &E.ctx); if (FAILED(h)) return e_fail("no device", h);
        if (SUCCEEDED(h = ID3D11Device_QueryInterface(E.dev, &IID_IDXGIDevice, (void **)&gd)) && SUCCEEDED(h = IDXGIDevice_GetAdapter(gd, &ad))) {
            IDXGIAdapter_GetDesc(ad, &ds); h = IDXGIAdapter_GetParent(ad, &IID_IDXGIFactory2, (void **)&f); }
        if (gd) IDXGIDevice_Release(gd); if (ad) IDXGIAdapter_Release(ad); if (!f) return e_fail("no factory", h);
        for (i = 0, h = E_FAIL; i < 2 && FAILED(h); i++) {
            memset(&d, 0, sizeof d); d.Width = X.cw; d.Height = X.ch; d.Format = DXGI_FORMAT_B8G8R8A8_UNORM; d.SampleDesc.Count = 1; d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
            d.BufferCount = way[i].n; d.SwapEffect = way[i].e; d.Scaling = DXGI_SCALING_STRETCH; d.AlphaMode = DXGI_ALPHA_MODE_UNSPECIFIED;
            h = IDXGIFactory2_CreateSwapChainForHwnd(f, (IUnknown *)E.dev, g_wnd, &d, NULL, NULL, &E.sc);
        }
        if (SUCCEEDED(h)) IDXGIFactory2_MakeWindowAssociation(f, g_wnd, DXGI_MWA_NO_WINDOW_CHANGES | DXGI_MWA_NO_ALT_ENTER);      /* Alt+Enter is ours */
        IDXGIFactory2_Release(f); if (FAILED(h)) return e_fail("no swap chain", h);
        e_shaders(); if (!E.vs || !E.ps || !E.fps || !E.smp) return e_fail("no shaders", 0);
        F.fresh = 1; E.w = X.cw; E.h = X.ch; X.all = 1;
        if (!X.born) { X.born = GetTickCount() | 1; logmsg("Direct3D 11 on %ls, %dx%d, flip model %d%s", ds.Description, X.cw, X.ch, i, ""); }
    }
    if (E.w != X.cw || E.h != X.ch) {
        ID3D11DeviceContext_ClearState(E.ctx); ID3D11DeviceContext_Flush(E.ctx);
        if (FAILED(h = IDXGISwapChain1_ResizeBuffers(E.sc, 0, X.cw, X.ch, DXGI_FORMAT_UNKNOWN, 0))) return e_fail("no new size", h);
        E.w = X.cw; E.h = X.ch; X.all = 1;
    }
    if (!E.tex || E.tw != X.cw || E.th != X.ch) {
        D3D11_TEXTURE2D_DESC t; DROP(ID3D11ShaderResourceView, E.srv); DROP(ID3D11Texture2D, E.tex);
        memset(&t, 0, sizeof t); t.Width = X.cw; t.Height = X.ch; t.MipLevels = t.ArraySize = 1; t.Format = DXGI_FORMAT_B8G8R8A8_UNORM; t.SampleDesc.Count = 1; t.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        if (FAILED(h = ID3D11Device_CreateTexture2D(E.dev, &t, NULL, &E.tex)) || FAILED(h = ID3D11Device_CreateShaderResourceView(E.dev, (ID3D11Resource *)E.tex, NULL, &E.srv))) return e_fail("no texture", h);
        E.tw = X.cw; E.th = X.ch; X.all = 1;
    }
    return 1;
}
static void e_mode(void)                                 /* for the log: how the pictures reach the display, whenever that changes */
{
    static int last = -1, n; IDXGISwapChainMedia *m; DXGI_FRAME_STATISTICS_MEDIA s; static DWORD t;
    static const char *const name[] = { "composed by Windows", "as an overlay plane", "directly", "failed" };
    if (n > 20 || GetTickCount() - t < 1000) return;
    t = GetTickCount(); if (FAILED(IDXGISwapChain1_QueryInterface(E.sc, &IID_IDXGISwapChainMedia, (void **)&m))) { n = 99; return; }
    if (SUCCEEDED(IDXGISwapChainMedia_GetFrameStatisticsMedia(m, &s)) && (int)s.CompositionMode != last) { last = s.CompositionMode; n++; logmsg("pictures reach the display %s (%d)%s", (unsigned)last < 4 ? name[last] : "?", last, GetWindowLongA(g_wnd, GWL_STYLE) & WS_CAPTION ? ", in a window" : ", full screen"); }
    IDXGISwapChainMedia_Release(m);
}
static void e_flip(void)
{
    ID3D11Texture2D *back = NULL; ID3D11RenderTargetView *rt = NULL; RECT r, fr; HRESULT h; D3D11_BOX b; int film = 0; D3D11_VIEWPORT v = { 0, 0, 0, 0, 0, 1 };
    if (!e_ready()) return;
    EnterCriticalSection(&g_cs);
    if (!X.px || X.w != E.tw || X.h != E.th) { LeaveCriticalSection(&g_cs); return; }      /* the size has just changed: next time */
    if (out_part(&r)) {
        b.left = r.left; b.top = r.top; b.front = 0; b.right = r.right; b.bottom = r.bottom; b.back = 1;
        out_caret(); ID3D11DeviceContext_UpdateSubresource(E.ctx, (ID3D11Resource *)E.tex, 0, &b, X.px + r.top * X.w + r.left, X.w * 4, 0); out_caret();
    }
    if (F.vis && F.px) {
        int w = F.crop.right - F.crop.left, hh = F.crop.bottom - F.crop.top; film = 1; fr = F.dst;
        if (!E.fsrv || E.ftw != w || E.fth != hh) {
            D3D11_TEXTURE2D_DESC t; DROP(ID3D11ShaderResourceView, E.fsrv); DROP(ID3D11Texture2D, E.ftex);
            memset(&t, 0, sizeof t); t.Width = w; t.Height = hh; t.MipLevels = t.ArraySize = 1; t.Format = DXGI_FORMAT_B8G8R8A8_UNORM; t.SampleDesc.Count = 1; t.BindFlags = D3D11_BIND_SHADER_RESOURCE;
            if (FAILED(ID3D11Device_CreateTexture2D(E.dev, &t, NULL, &E.ftex)) || FAILED(ID3D11Device_CreateShaderResourceView(E.dev, (ID3D11Resource *)E.ftex, NULL, &E.fsrv))) film = 0;
            E.ftw = w; E.fth = hh; F.fresh = 1;
        }
        if (film && F.fresh) { ID3D11DeviceContext_UpdateSubresource(E.ctx, (ID3D11Resource *)E.ftex, 0, NULL, F.px + F.crop.top * F.fw + F.crop.left, F.fw * 4, 0); F.fresh = 0; }
    }
    LeaveCriticalSection(&g_cs);
    if (FAILED(h = IDXGISwapChain1_GetBuffer(E.sc, 0, &IID_ID3D11Texture2D, (void **)&back))) { e_fail("no picture", h); return; }
    if (FAILED(h = ID3D11Device_CreateRenderTargetView(E.dev, (ID3D11Resource *)back, NULL, &rt))) { ID3D11Texture2D_Release(back); e_fail("no target", h); return; }
    v.Width = E.tw; v.Height = E.th;
    ID3D11DeviceContext_ClearState(E.ctx); ID3D11DeviceContext_OMSetRenderTargets(E.ctx, 1, &rt, NULL); ID3D11DeviceContext_RSSetViewports(E.ctx, 1, &v);
    ID3D11DeviceContext_IASetPrimitiveTopology(E.ctx, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); ID3D11DeviceContext_VSSetShader(E.ctx, E.vs, NULL, 0); ID3D11DeviceContext_PSSetShader(E.ctx, E.ps, NULL, 0);
    ID3D11DeviceContext_PSSetShaderResources(E.ctx, 0, 1, &E.srv); ID3D11DeviceContext_Draw(E.ctx, 3, 0);
    if (film && fr.right > fr.left && fr.bottom > fr.top) {
        v.TopLeftX = fr.left; v.TopLeftY = fr.top; v.Width = fr.right - fr.left; v.Height = fr.bottom - fr.top; ID3D11DeviceContext_RSSetViewports(E.ctx, 1, &v);
        ID3D11DeviceContext_PSSetShader(E.ctx, E.fps, NULL, 0); ID3D11DeviceContext_PSSetSamplers(E.ctx, 0, 1, &E.smp); ID3D11DeviceContext_PSSetShaderResources(E.ctx, 0, 1, &E.fsrv); ID3D11DeviceContext_Draw(E.ctx, 3, 0);
    }
    ID3D11RenderTargetView_Release(rt); ID3D11Texture2D_Release(back);
    h = IDXGISwapChain1_Present(E.sc, 0, 0);
    if (FAILED(h)) { e_fail("device lost", h); return; }
    E.shown = 1; X.frames++; e_mode();
}
