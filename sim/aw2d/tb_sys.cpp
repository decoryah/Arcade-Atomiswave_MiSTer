// tb_sys.cpp: bench for aw2d_sys, the 2D renderer's frame player. A frame image (tools/aw2d_player/mkimg.py) is put in a
// model of the DDR3 port (as MiSTer's fast load would put it), or streamed in as a download; the player builds the lists
// and draws field after field; the bench captures the video output and writes the picture both fields make.
//
// usage: Vaw2d_sys <image.awp> <out.ppm> [-p240] [-filt] [-fields n] [-stream] [-busy percent] [-lat clocks] [-ref ref.ppm]
//   -filt       480i with the flicker filter: the reference (the unfiltered -ta picture) is filtered here, each row a
//               quarter of the row above, half itself and a quarter of the row below (the edge rows stand in)
//   -fields n   fields shown before the picture is taken (default 8)
//   -stream     the image comes as a streamed download instead
//   -busy, -lat the DDR3 port: how often it is busy, clocks to a read's first beat
//   -ref        compare the picture with this one (the tile core bench's -ta picture): pixels that differ
//   -reload img2.awp ref2.ppm [-reloadat clocks]: then, while the player draws (clocks after the first picture is
//               taken), a second image comes as a streamed download, as Main_MiSTer sends one when a file is chosen
//               again; its picture is taken and compared with ref2.ppm the same way
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <deque>
#include <string>
#include <vector>
#include "Vaw2d_sys.h"
#include "verilated.h"

static Vaw2d_sys *top;
static std::vector<uint64_t> mem(0x800000);     // 64 MB of the core's DDR3 window, in 64-bit words
static uint32_t rngState = 12345;
static uint32_t rnd() { rngState ^= rngState << 13; rngState ^= rngState >> 17; rngState ^= rngState << 5; return rngState; }
static int busyPct = 10, lat = 20;
static uint64_t cycles;

struct Rd { uint32_t addr; int left, wait; };
static std::deque<Rd> rq;
static int wleft; static uint32_t waddr;           // a write burst in progress
static uint64_t rdBeats, wrBeats;

#ifdef TACHECK
// built with --public-flat-rw and -DTACHECK (run_sys.sh: EXTRA): every word the list builder takes, against the image's
// stream
#include "Vaw2d_sys___024root.h"
static const std::vector<uint8_t> *taImg;
static uint32_t taIdx, taBad;
static void taCheck()
{
    auto *r = top->rootp;
    if (!taImg || !r->aw2d_sys__DOT__ta_valid || !r->aw2d_sys__DOT__ta_ready) return;
    const uint8_t *p = taImg->data() + 0x2000 + 4 * taIdx;
    const uint32_t want = p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24;
    if (r->aw2d_sys__DOT__ta_data != want && taBad++ < 6)
        printf("  stream word %u: the list builder took %08x, the image has %08x (clock %llu)\n", taIdx,
               (unsigned)r->aw2d_sys__DOT__ta_data, want, (unsigned long long)cycles);
    taIdx++;
}
#else
static void taCheck() {}
#endif

static void tick()
{
    // the port's outputs for this clock
    top->ddr_dout_ready = 0;
    for (auto& r : rq) if (r.wait > 0) r.wait--;
    if (!rq.empty() && rq.front().wait == 0 && (int)(rnd() % 100) >= busyPct / 2) {
        Rd& r = rq.front();
        top->ddr_dout = mem[r.addr & 0x7fffff];
        top->ddr_dout_ready = 1;
        r.addr++; rdBeats++;
        if (--r.left == 0) rq.pop_front();
    }
    top->ddr_busy = (int)(rnd() % 100) < busyPct;
    top->clk = 0; top->eval();
    taCheck();
    // what the core asks this clock
    if (!top->ddr_busy) {
        const uint32_t a = top->ddr_addr & 0x1ffffff;
        if (top->ddr_rd) {
            if ((top->ddr_addr >> 25) != 3) { fprintf(stderr, "read outside the window: %08x\n", (unsigned)top->ddr_addr); exit(2); }
            rq.push_back({ a, top->ddr_burst ? top->ddr_burst : 256, lat });
        }
        if (top->ddr_we) {
            if (wleft == 0) { waddr = a; wleft = top->ddr_burst ? top->ddr_burst : 256; }
            uint64_t& w = mem[waddr & 0x7fffff];
            for (int b = 0; b < 8; b++)
                if ((top->ddr_be >> b) & 1) w = (w & ~(0xffull << (8 * b))) | (top->ddr_din & (0xffull << (8 * b)));
            waddr++; wleft--; wrBeats++;
        }
    }
    top->clk = 1; top->eval();
    cycles++;
}

static bool p240, filt;

static bool readImage(const char *path, std::vector<uint8_t>& img, size_t& n)
{
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); return false; }
    img.assign(0x900000, 0);
    n = fread(img.data(), 1, img.size(), f);
    fclose(f);
    return true;
}

// the download: a byte at a time, waiting while the core says so (dl_wait is ioctl_wait: held up for long, Main_MiSTer
// would hang)
static bool streamIn(const std::vector<uint8_t>& img, size_t n)
{
    uint64_t waited = 0, maxWait = 0;
    top->dl_active = 1;
    for (size_t i = 0; i < n; ) {
        top->dl_wr = 0;
        if (top->dl_wait) {
            if (++waited > 1000000) { fprintf(stderr, "download: the core held the transfer up for 1,000,000 clocks at byte %zu\n", i); return false; }
        } else {
            maxWait = std::max(maxWait, waited);
            waited = 0;
            if ((rnd() & 3) == 0) { top->dl_wr = 1; top->dl_addr = (uint32_t)i; top->dl_data = img[i]; i++; }
        }
        tick();
    }
    top->dl_wr = 0;
    for (int i = 0; i < 4; i++) tick();
    top->dl_active = 0;
    for (int i = 0; i < 40; i++) tick();
    for (size_t i = 0; i < n; i += 8) {
        uint64_t w = 0;
        for (int b = 0; b < 8 && i + b < n; b++) w |= (uint64_t)img[i + b] << (8 * b);
        if (mem[i / 8] != w) { fprintf(stderr, "download: word %zu wrong\n", i / 8); return false; }
    }
    printf("download: %zu bytes, all in place; held up at most %llu clocks at a time\n", n, (unsigned long long)maxWait);
    return true;
}

// the video: capture each field's active lines into the rows it shows
static void capture(int fields, std::vector<uint32_t>& pic)
{
    pic.assign(640 * 480, 0);
    int shown = 0, line = -1, x = 0;
    bool prevVb = true, prevHb = true;
    int fieldOf = 0;
    const uint64_t c0 = cycles;
    while (shown < fields + 1 && cycles - c0 < 100000000ull) {
        tick();
        if (!top->ce_pix) continue;
        const bool vb = top->vblank, hb = top->hblank;
        if (prevVb && !vb) { shown++; line = -1; fieldOf = top->field; }
        if (!vb && prevHb && !hb) { line++; x = 0; }
        if (!vb && !hb && line >= 0 && line < 240 && x < 640) {
            const int row = p240 ? 2 * line : 2 * line + fieldOf;
            pic[row * 640 + x] = top->rgb;
            if (p240) pic[(row + 1) * 640 + x] = top->rgb;
            x++;
        }
        prevVb = vb; prevHb = hb;
    }
    const auto *d = &top->dbg;      // [159:128] row 0 .. [31:0] row 4
    auto row = [&](int r) { return (uint32_t)d->m_storage[4 - r]; };
    printf("%llu clocks, %d fields shown; fields drawn %u, late %u; last field %u clocks; lists %u clocks; state %u; "
           "lines late %u; stream %u words; DDR3 %llu beats read, %llu written\n",
           (unsigned long long)(cycles - c0), shown, row(0) >> 24, (row(0) >> 16) & 255, row(1) >> 8, row(2) >> 8,
           (row(0) >> 12) & 15, row(3) & 0xffff, row(4) >> 8, (unsigned long long)rdBeats, (unsigned long long)wrBeats);
}

static void writePpm(const char *path, const std::vector<uint32_t>& pic)
{
    FILE *f = fopen(path, "wb");
    fprintf(f, "P6\n640 480\n255\n");
    for (int i = 0; i < 640 * 480; i++) { uint8_t c[3] = { (uint8_t)(pic[i] >> 16), (uint8_t)(pic[i] >> 8), (uint8_t)pic[i] }; fwrite(c, 1, 3, f); }
    fclose(f);
}

// pixels that differ from the reference picture (filtered here for -filt); -1 if it cannot be read
static int compare(const char *refPath, const std::vector<uint32_t>& pic)
{
    FILE *r = fopen(refPath, "rb");
    if (!r) { fprintf(stderr, "cannot open %s\n", refPath); return -1; }
    char hdr[32]; int w, h, mx;
    if (fscanf(r, "%2s %d %d %d", hdr, &w, &h, &mx) != 4 || w != 640 || h != 480) { fclose(r); return -1; }
    fgetc(r);
    std::vector<uint8_t> rp((size_t)w * h * 3);
    const bool ok = fread(rp.data(), 1, rp.size(), r) == rp.size();
    fclose(r);
    if (!ok) return -1;
    if (filt) {
        std::vector<uint8_t> fp(rp.size());
        for (int y = 0; y < 480; y++)
            for (int x = 0; x < 640 * 3; x++) {
                const int a = rp[(y ? y - 1 : 0) * 1920 + x], c = rp[y * 1920 + x], b = rp[(y < 479 ? y + 1 : 479) * 1920 + x];
                fp[y * 1920 + x] = (uint8_t)((a + 2 * c + b) >> 2);
            }
        rp.swap(fp);
    }
    int differ = 0;
    for (int i = 0; i < 640 * 480; i++) {
        const uint32_t c = (uint32_t)rp[3 * i] << 16 | rp[3 * i + 1] << 8 | rp[3 * i + 2];
        if (c != (pic[i] & 0xffffff)) {
            if (differ < 5) printf("  (%d,%d): video %06x reference %06x\n", i % 640, i / 640, pic[i] & 0xffffff, c);
            differ++;
        }
    }
    printf("against the reference: %d pixels differ\n", differ);
    return differ;
}

int main(int argc, char **argv)
{
    Verilated::commandArgs(argc, argv);
    if (argc < 3) { fprintf(stderr, "usage: Vaw2d_sys <image.awp> <out.ppm> [options]\n"); return 2; }
    const char *imgPath = argv[1], *outPath = argv[2], *refPath = nullptr, *img2Path = nullptr, *ref2Path = nullptr;
    bool stream = false;
    int fields = 8;
    uint64_t reloadAt = 300000;
    for (int i = 3; i < argc; i++) {
        if (!strcmp(argv[i], "-p240")) p240 = true;
        else if (!strcmp(argv[i], "-filt")) filt = true;
        else if (!strcmp(argv[i], "-stream")) stream = true;
        else if (!strcmp(argv[i], "-fields")) fields = atoi(argv[++i]);
        else if (!strcmp(argv[i], "-busy")) busyPct = atoi(argv[++i]);
        else if (!strcmp(argv[i], "-lat")) lat = atoi(argv[++i]);
        else if (!strcmp(argv[i], "-ref")) refPath = argv[++i];
        else if (!strcmp(argv[i], "-reload") && i + 2 < argc) { img2Path = argv[++i]; ref2Path = argv[++i]; }
        else if (!strcmp(argv[i], "-reloadat")) reloadAt = strtoull(argv[++i], nullptr, 10);
    }
    std::vector<uint8_t> img;
    size_t n;
    if (!readImage(imgPath, img, n)) return 2;

    top = new Vaw2d_sys;
    top->rst = 1; top->hold = 1; top->go = 0; top->p240 = p240; top->swap = 0; top->filt = filt;
    top->dl_wr = 0; top->dl_active = 0; top->dl_addr = 0; top->dl_data = 0;
    for (int i = 0; i < 8; i++) tick();
    top->rst = 0;
    for (int i = 0; i < 8; i++) tick();
    if (stream) {
        if (!streamIn(img, n)) return 1;
    } else
        for (size_t i = 0; i < n; i += 8) {
            uint64_t w = 0;
            for (int b = 0; b < 8 && i + b < n; b++) w |= (uint64_t)img[i + b] << (8 * b);
            mem[i / 8] = w;
        }
    top->hold = 0; top->go = 1;
#ifdef TACHECK
    taImg = &img; taIdx = 0; taBad = 0;
#endif

    std::vector<uint32_t> pic;
    capture(fields, pic);
    writePpm(outPath, pic);
    int bad = 0;
    if (refPath) { const int d = compare(refPath, pic); if (d) bad = 1; }

    if (img2Path) {
        // a second file, chosen while the player draws: Atomiswave.sv holds the player and drops `go` for the download
        if (!readImage(img2Path, img, n)) return 2;
        for (uint64_t i = 0; i < reloadAt; i++) tick();
        printf("reload after %llu clocks more\n", (unsigned long long)reloadAt);
        top->hold = 1; top->go = 0;
        if (!streamIn(img, n)) return 1;
        top->hold = 0; top->go = 1;
#ifdef TACHECK
        printf("stream words checked before the reload: %u, %u wrong\n", taIdx, taBad);
        taIdx = 0; taBad = 0;
#endif
        capture(fields, pic);
#ifdef TACHECK
        printf("stream words checked after the reload: %u, %u wrong\n", taIdx, taBad);
#endif
        std::string out2 = std::string(outPath) + ".reload.ppm";
        writePpm(out2.c_str(), pic);
        const int d = compare(ref2Path, pic);
        if (d) bad = 1;
    }
    delete top;
    return bad;
}
