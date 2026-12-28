/* ------------------------------------------------------------------ films as part of our picture
 * The game plays films with an MCI window (MCIWndCreateA) and steers it with messages.  Our own hidden window answers the
 * same messages.  Pictures and sound are decoded here with FFmpeg (LGPL 2.1, only the parts for these files): most of
 * these .wmv files are really AVI files (WMV3 with IMA ADPCM sound), which Windows' own WMV reader refuses.  One thread per film does all the work; the sound goes out
 * with waveOut and gives the time, the pictures are drawn by the presenting thread. */
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#define ALIGNED __attribute__((force_align_arg_pointer))      /* Windows calls with 4-byte aligned stacks, SSE wants 16 */
#define ABUF 10                                       /* sound buffers of ... */
#define ABUF_MS 40                                    /* ... each */
typedef struct PK { struct PK *next; AVPacket *p; } PK;
static struct {
    CRITICAL_SECTION cs; int ready; HANDLE th; volatile int quit; volatile LONG pos;      /* pos: milliseconds */
    AVFormatContext *fc; AVCodecContext *vc, *ac; int vs, as, eof, veof, aeof, pend, first, len, drop, skipped; AVFrame *vf, *af; PK *vq, *aq; double vpts, vlast, step;
    DWORD *back; HWAVEOUT wo; WAVEHDR hd[ABUF]; short *buf; int bufn, fill, rate, nb, going, queued; double t0, wrote; int clk; LARGE_INTEGER q0, qf; double stuck_v; DWORD stuck_t;
} M;                                                  /* clk: 0 the sound gives the time (t0 + played), 1 the PC's clock (t0 + since q0) */

static void pk_free(PK **q) { while (*q) { PK *n = (*q)->next; av_packet_free(&(*q)->p); free(*q); *q = n; } }
static AVPacket *pk_get(int video)                    /* the next packet of one track; the other track's are kept */
{
    for (;;) {
        PK **q = video ? &M.vq : &M.aq, *n; AVPacket *p;
        if ((n = *q)) { *q = n->next; p = n->p; free(n); return p; }
        if (M.eof || !(p = av_packet_alloc())) return NULL;
        if (av_read_frame(M.fc, p) < 0) { av_packet_free(&p); M.eof = 1; return NULL; }
        q = p->stream_index == M.vs ? &M.vq : p->stream_index == M.as && M.ac ? &M.aq : NULL;
        if (!q || !(n = calloc(1, sizeof *n))) { av_packet_free(&p); continue; }
        n->p = p; while (*q) q = &(*q)->next; *q = n;
    }
}
static int dec_next(AVCodecContext *c, AVFrame *f, int video)      /* 1 = f holds something new, 0 = the end */
{
    int e, bad = 0; for (;;) {
        AVPacket *p; e = avcodec_receive_frame(c, f); if (!e) return 1; if (e != AVERROR(EAGAIN)) return 0;
        p = pk_get(video); e = avcodec_send_packet(c, p); if (p) av_packet_free(&p); if (e < 0 && e != AVERROR_EOF && ++bad > 200) return 0;
    }
}
static double stamp(AVFrame *f, int s) { int64_t t = f->best_effort_timestamp; return t == AV_NOPTS_VALUE ? -1 : t * 1000. * av_q2d(M.fc->streams[s]->time_base) - (M.fc->start_time == AV_NOPTS_VALUE ? 0 : M.fc->start_time / 1000.); }

static double clock_ms(void)
{
    LARGE_INTEGER n; if (!M.going) return M.t0;
    if (!M.clk) { MMTIME t; t.wType = TIME_SAMPLES; if (waveOutGetPosition(M.wo, &t, sizeof t) || t.wType != TIME_SAMPLES) return M.t0; return M.t0 + t.u.sample * 1000. / M.rate; }
    QueryPerformanceCounter(&n); return M.t0 + (n.QuadPart - M.q0.QuadPart) * 1000. / M.qf.QuadPart;
}
static void to_pc_clock(double now) { M.t0 = now; QueryPerformanceCounter(&M.q0); M.clk = 1; }
static void snd_feed(void)
{
    int i, k; for (i = 0; i < ABUF; i++) {
        WAVEHDR *h = &M.hd[i]; short *o = (short *)h->lpData; int want = M.rate * ABUF_MS / 1000; if (!(h->dwFlags & WHDR_DONE)) continue;
        for (k = 0; k < want; ) {
            if (M.fill >= M.bufn) {
                int n, c, ch = M.ac->ch_layout.nb_channels; if (M.aeof) break; if (!dec_next(M.ac, M.af, 0)) { M.aeof = 1; break; }
                M.fill = 0; M.bufn = M.af->nb_samples; { short *t = realloc(M.buf, M.bufn * 4 + 4); if (!t) { M.bufn = 0; M.aeof = 1; break; } M.buf = t; }
                for (c = 0; c < 2; c++) { int s = c < ch ? c : 0; void *d = M.af->extended_data[s];
                    if (M.af->format == AV_SAMPLE_FMT_FLTP) for (n = 0; n < M.bufn; n++) { float v = ((float *)d)[n] * 32768.f; M.buf[n * 2 + c] = v > 32767 ? 32767 : v < -32768 ? -32768 : (short)v; }
                    else if (M.af->format == AV_SAMPLE_FMT_S16P) for (n = 0; n < M.bufn; n++) M.buf[n * 2 + c] = ((short *)d)[n];
                    else if (M.af->format == AV_SAMPLE_FMT_S16) for (n = 0; n < M.bufn; n++) M.buf[n * 2 + c] = ((short *)M.af->data[0])[n * ch + s];
                    else memset(M.buf, 0, M.bufn * 4); }
            }
            { int n = min(want - k, M.bufn - M.fill), j, v = F.vol; for (j = 0; j < n * 2; j++) o[k * 2 + j] = M.buf[M.fill * 2 + j] * v / 1000; k += n; M.fill += n; }
        }
        if (!k) return;
        h->dwBufferLength = k * 4; h->dwFlags &= ~WHDR_DONE; if (waveOutWrite(M.wo, h, sizeof *h)) { h->dwFlags |= WHDR_DONE; return; } M.wrote += k * 1000. / M.rate;
    }
}
static BYTE clip8(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }
static void show_frame(void)                          /* YUV 4:2:0 to 32 bits, then swap it in */
{
    static int ty[256], rv[256], gu[256], gv[256], bu[256], done; static BYTE cl[1024]; int x, y, i; DWORD *t;
    if (!done) { for (i = 0; i < 256; i++) { ty[i] = (int)((i - 16) * 76309.); rv[i] = (int)((i - 128) * 104597.); gu[i] = (int)((i - 128) * 25675.); gv[i] = (int)((i - 128) * 53279.); bu[i] = (int)((i - 128) * 132201.); } for (i = 0; i < 1024; i++) cl[i] = clip8(i - 384); done = 1; }
    if (M.vf->width < F.fw || M.vf->height < F.fh) return;
    for (y = 0; y < F.fh; y++) {
        const BYTE *a = M.vf->data[0] + y * M.vf->linesize[0], *u = M.vf->data[1] + y / 2 * M.vf->linesize[1], *v = M.vf->data[2] + y / 2 * M.vf->linesize[2]; DWORD *o = M.back + y * F.fw;
        for (x = 0; x < F.fw; x++) { int l = ty[a[x]] + 32768, p = u[x / 2], q = v[x / 2]; o[x] = cl[((l + rv[q]) >> 16) + 384] << 16 | cl[((l - gu[p] - gv[q]) >> 16) + 384] << 8 | cl[((l + bu[p]) >> 16) + 384]; }
    }
    EnterCriticalSection(&g_cs); t = F.px; F.px = M.back; M.back = t; F.fresh = 1; F.got++; LeaveCriticalSection(&g_cs); SetEvent(g_ev);
}
static void film_seek(double ms)
{
    if (M.wo) waveOutReset(M.wo); M.going = 0; pk_free(&M.vq); pk_free(&M.aq); M.eof = M.veof = M.aeof = M.pend = M.first = 0; M.bufn = M.fill = 0; M.wrote = 0; M.vlast = ms;
    avformat_seek_file(M.fc, -1, INT64_MIN, (int64_t)(ms * 1000) + (M.fc->start_time == AV_NOPTS_VALUE ? 0 : M.fc->start_time), INT64_MAX, AVSEEK_FLAG_BACKWARD);
    avcodec_flush_buffers(M.vc); if (M.ac) avcodec_flush_buffers(M.ac);
    M.t0 = ms; M.pos = (LONG)ms; M.clk = !M.wo;
    if (M.wo && ms > 0) {                             /* sound from before that point is left out */
        while (dec_next(M.ac, M.af, 0)) { double t = stamp(M.af, M.as); if (t < 0 || t + M.af->nb_samples * 1000. / M.rate > ms) { M.t0 = t < 0 ? ms : t; break; } }
    }
}
static void film_go(int on)
{
    if (on == M.going) return;
    if (on) { if (M.wo && !M.clk) { waveOutPause(M.wo); snd_feed(); waveOutRestart(M.wo); } QueryPerformanceCounter(&M.q0); M.stuck_t = GetTickCount(); M.stuck_v = -1; M.going = 1; }
    else { double n = clock_ms(); if (M.clk) M.t0 = n; if (M.wo) waveOutPause(M.wo); M.going = 0; M.pos = (LONG)n; }
}
static void film_step(void)
{
    double now; int n;
    film_go(F.state == 1); if (M.going && M.wo) snd_feed();
    now = M.going || M.clk ? clock_ms() : M.pos;
    if (M.going && !M.clk) {                          /* sound over, or the loudspeakers do not move: on with the PC's clock */
        if (now != M.stuck_v) { M.stuck_v = now; M.stuck_t = GetTickCount(); }
        if (M.aeof && M.fill >= M.bufn && now >= M.t0 + M.wrote - 5) to_pc_clock(now);
        else if ((int)(GetTickCount() - M.stuck_t) > 1000) { logmsg("film: the sound does not move at %d ms, on without it", (int)now); waveOutReset(M.wo); M.aeof = 1; M.bufn = M.fill = 0; to_pc_clock(now); }
    }
    for (n = 0; n < 60; n++) {
        if (!M.pend && !M.veof) { if (dec_next(M.vc, M.vf, 1)) { double t = stamp(M.vf, M.vs); M.vpts = t < 0 ? M.vlast + M.step : t; M.vlast = M.vpts; M.pend = 1; } else M.veof = 1; }
        if (!M.pend || (M.first && M.vpts > now)) break;
        if (M.first && now > M.vpts + 2 * M.step && M.skipped < 4) { M.skipped++; M.drop++; }       /* late: leave it out */
        else if (!M.first && M.vpts + M.step <= M.pos) ;                                           /* before the wanted point */
        else { show_frame(); M.first = 1; M.skipped = 0; if (!M.going) { M.pend = 0; break; } }
        M.pend = 0;
    }
    if (M.going) M.pos = (LONG)min(now, (double)M.len);
    if (M.going && M.veof && !M.pend && now >= M.vlast + M.step && (M.clk || now >= M.len + 500)) { film_go(0); M.pos = M.len; F.state = 0; }      /* the last picture stays */
}
static DWORD WINAPI ALIGNED film_thread(void *x)
{
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_ABOVE_NORMAL); timeBeginPeriod(1);
    while (!M.quit) { EnterCriticalSection(&M.cs); film_step(); LeaveCriticalSection(&M.cs); Sleep(4); }
    timeEndPeriod(1); return 0;
}
static ALIGNED void film_close(void)
{
    int i; if (!M.ready) return;
    M.quit = 1; if (M.th) { WaitForSingleObject(M.th, INFINITE); CloseHandle(M.th); M.th = NULL; }
    if (M.wo) { waveOutReset(M.wo); for (i = 0; i < ABUF; i++) { waveOutUnprepareHeader(M.wo, &M.hd[i], sizeof(WAVEHDR)); free(M.hd[i].lpData); } waveOutClose(M.wo); M.wo = NULL; }
    memset(M.hd, 0, sizeof M.hd); free(M.buf); M.buf = NULL; pk_free(&M.vq); pk_free(&M.aq);
    av_frame_free(&M.vf); av_frame_free(&M.af); avcodec_free_context(&M.vc); avcodec_free_context(&M.ac); if (M.fc) avformat_close_input(&M.fc); F.state = 0;
    EnterCriticalSection(&g_cs); if (F.px) logmsg("film: over at %ld of %d ms, %d pictures, %d left out", M.pos, M.len, F.got, M.drop); free(F.px); F.px = NULL; free(M.back); M.back = NULL; F.vis = 0; X.all = 1; LeaveCriticalSection(&g_cs); SetEvent(g_ev);
}
static AVCodecContext *film_codec(int s)
{
    AVCodecParameters *c = M.fc->streams[s]->codecpar; const AVCodec *d = avcodec_find_decoder(c->codec_id); AVCodecContext *x = d ? avcodec_alloc_context3(d) : NULL;
    if (x && (avcodec_parameters_to_context(x, c) < 0 || avcodec_open2(x, d, NULL) < 0)) avcodec_free_context(&x); return x;
}
static ALIGNED int film_open(const char *file)
{
    WCHAR wf[MAX_PATH]; char u[MAX_PATH * 3]; const char *step; int i, e = 0, w, h; AVRational r;
#define TRY(what, x) step = what; if (!(x)) goto fail
    if (!M.ready) { InitializeCriticalSection(&M.cs); QueryPerformanceFrequency(&M.qf); av_log_set_level(AV_LOG_QUIET); M.ready = 1; }
    M.quit = 0; M.eof = M.veof = M.aeof = M.pend = M.first = M.drop = M.skipped = M.going = 0; M.bufn = M.fill = 0; M.wrote = M.t0 = M.vlast = 0; M.pos = 0; F.state = 0; F.got = 0; F.vol = 1000;
    MultiByteToWideChar(CP_ACP, 0, file, -1, wf, MAX_PATH); WideCharToMultiByte(CP_UTF8, 0, wf, -1, u, sizeof u, NULL, NULL);
    TRY("open", (e = avformat_open_input(&M.fc, u, NULL, NULL)) >= 0); TRY("tracks", (e = avformat_find_stream_info(M.fc, NULL)) >= 0);
    M.vs = av_find_best_stream(M.fc, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0); M.as = av_find_best_stream(M.fc, AVMEDIA_TYPE_AUDIO, -1, -1, NULL, 0);
    TRY("picture track", M.vs >= 0 && (M.vc = film_codec(M.vs))); if (M.as >= 0) M.ac = film_codec(M.as);
    w = M.vc->width; h = M.vc->height; TRY("picture size", w > 0 && h > 0 && w <= 4096 && h <= 4096 && M.fc->streams[M.vs]->codecpar->format == AV_PIX_FMT_YUV420P);
    r = av_guess_frame_rate(M.fc, M.fc->streams[M.vs], NULL); M.step = r.num > 0 && r.den > 0 ? 1000. * r.den / r.num : 33.3; if (M.step < 10 || M.step > 200) M.step = 33.3; M.len = (int)(M.fc->duration / 1000);
    TRY("memory", (M.vf = av_frame_alloc()) && (M.af = av_frame_alloc()) && (M.back = calloc(w * h, 4)));
    EnterCriticalSection(&g_cs); F.px = calloc(w * h, 4); F.fw = w; F.fh = h; F.fresh = 1; F.vis = 0; SetRect(&F.crop, 0, 0, w, h); LeaveCriticalSection(&g_cs); TRY("memory", F.px);
    if (M.ac) {
        WAVEFORMATEX f; MMRESULT m; memset(&f, 0, sizeof f); M.rate = M.ac->sample_rate; f.wFormatTag = WAVE_FORMAT_PCM; f.nChannels = 2; f.nSamplesPerSec = M.rate; f.wBitsPerSample = 16; f.nBlockAlign = 4; f.nAvgBytesPerSec = M.rate * 4;
        if ((m = waveOutOpen(&M.wo, WAVE_MAPPER, &f, 0, 0, CALLBACK_NULL))) { logmsg("film: no sound (%d)", m); M.wo = NULL; }
        else { waveOutPause(M.wo); for (i = 0; i < ABUF; i++) { M.hd[i].dwBufferLength = M.rate * ABUF_MS / 1000 * 4; M.hd[i].lpData = calloc(1, M.hd[i].dwBufferLength); waveOutPrepareHeader(M.wo, &M.hd[i], sizeof(WAVEHDR)); M.hd[i].dwFlags |= WHDR_DONE; } }
        if (!M.wo) avcodec_free_context(&M.ac);
    } else logmsg("film: no sound track that we can play");
    M.clk = !M.wo; if (!M.clk) M.t0 = 0;
    logmsg("film: %s, %dx%d, %d ms, sound %d Hz", file, w, h, M.len, M.wo ? M.rate : 0);
    TRY("thread", (M.th = CreateThread(NULL, 1 << 20, film_thread, NULL, 0, NULL))); return 1;
fail:
    logmsg("film: %s cannot be played (%s, %d)", file, step, e); film_close(); return 0;
#undef TRY
}
static LONGLONG film_ms(int len) { return !M.fc ? 0 : len ? M.len : M.pos; }
static void film_volume(long b) { F.vol = b < 0 ? 0 : b > 1000 ? 1000 : b; }
static void film_state(int s) { if (!M.th) return; EnterCriticalSection(&M.cs); F.state = s; film_go(s == 1); LeaveCriticalSection(&M.cs); }
static ALIGNED LRESULT film_play(LONGLONG from)       /* milliseconds, or -1: from here */
{
    if (!M.th) return MCIERR_INVALID_DEVICE_ID; if (from > M.len) from = M.len;
    EnterCriticalSection(&M.cs); if (from < 0 && F.state == 0 && F.got && M.pos + 50 >= M.len) from = 0;
    if (from > 0 || (from == 0 && M.pos)) film_seek((double)from);
    F.state = 1; film_go(1); LeaveCriticalSection(&M.cs); return 0;
}
static LRESULT CALLBACK film_proc(HWND w, UINT m, WPARAM a, LPARAM b)
{
    RECT *r = (RECT *)b; POINT o = { 0, 0 };
    if (w != F.wnd && m != WM_NCCREATE && m != WM_CREATE) return DefWindowProcA(w, m, a, b);
    switch (m) {
    case WM_USER + 106: if (a && b) lstrcpynA((char *)b, F.state == 1 ? "playing" : F.state == 2 ? "paused" : "stopped", a); return F.state == 1 ? MCI_MODE_PLAY : F.state == 2 ? MCI_MODE_PAUSE : MCI_MODE_STOP;
    case WM_USER + 102: if (a && b) *(char *)b = 0; return film_ms(0);
    case WM_USER + 103: return 0;
    case WM_USER + 104: case WM_USER + 105: return film_ms(1);
    case WM_USER + 110: film_volume(b); return 0;
    case WM_USER + 119: return 0;                        /* time format: milliseconds is all that the game asks for */
    case WM_USER + 122: return film_play(b);
    case WM_USER + 140: if (r) SetRect(r, 0, 0, F.fw, F.fh); return 0;
    case WM_USER + 141: if (r) { RECT all; EnterCriticalSection(&g_cs); SetRect(&all, 0, 0, F.fw, F.fh); if (!IntersectRect(&F.crop, r, &all)) F.crop = all; F.fresh = 1; LeaveCriticalSection(&g_cs); } return 0;
    case MCI_PLAY: return film_play(-1);
    case MCI_STOP: film_state(0); return 0;
    case MCI_PAUSE: if (F.state == 1) film_state(2); return 0;
    case MCI_RESUME: if (F.state == 2) film_state(1); return 0;
    case MCI_CLOSE: film_close(); return 0;
    case WM_WINDOWPOSCHANGING: ((WINDOWPOS *)b)->flags &= ~SWP_SHOWWINDOW; return 0;      /* it is never really shown */
    case WM_WINDOWPOSCHANGED: { RECT c; GetWindowRect(w, &c); MapWindowPoints(NULL, g_wnd, (POINT *)&c, 2); EnterCriticalSection(&g_cs); F.dst = c; X.all = 1; LeaveCriticalSection(&g_cs); return 0; }
    case WM_NCDESTROY: film_close(); F.wnd = NULL; break;
    default: if (m >= WM_USER && m < WM_USER + 0x500) logmsg("film: message %x unknown (%x, %lx)", m, a, b);
    }
    (void)o; return DefWindowProcA(w, m, a, b);
}
static HWND WINAPIV my_mciwnd(HWND p, HINSTANCE i, DWORD st, LPCSTR file)
{
    static HWND (WINAPIV *real)(HWND, HINSTANCE, DWORD, LPCSTR); static ATOM cls; HWND w;
    if (F.wnd) DestroyWindow(F.wnd);
    if (X.on && file && film_open(file)) {
        if (!cls) { WNDCLASSA c; memset(&c, 0, sizeof c); c.lpfnWndProc = film_proc; c.hInstance = i; c.lpszClassName = "RTK12Film"; cls = RegisterClassA(&c); }
        w = CreateWindowExA(WS_EX_NOPARENTNOTIFY, "RTK12Film", "", WS_CHILD, 0, 0, 16, 16, p, NULL, i, NULL);
        if (w) { F.wnd = w; return w; }
        film_close();
    }
    if (!real) real = (void *)GetProcAddress(GetModuleHandleA("msvfw32.dll"), "MCIWndCreateA");
    w = real(p, i, st, file); g_oldfilm = w; return w;
}
static BOOL WINAPI my_showwindow(HWND w, int how)
{
    int was; if (w != F.wnd || !w) return ShowWindow(w, how);
    EnterCriticalSection(&g_cs); was = F.vis; F.vis = how != SW_HIDE; X.all = 1; LeaveCriticalSection(&g_cs); SetEvent(g_ev); return was;
}
