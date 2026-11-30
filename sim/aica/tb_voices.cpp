// tb_voices.cpp: rtl/aica_voices.sv against Flycast on an AICA trace (../work/awprof/tool, AWPROF_AICA_TRACE; it holds the
// game's sound RAM: never commit one). Register writes into the voice area go to the engine between samples, sound
// RAM writes into the bench's memory, which answers the engine's fetches; at every sample the engine's direct mix
// and the DSP's 16 inputs must equal Flycast's.
//
// usage: Vaica_voices <trace.bin> [-n samples]
#include "Vaica_voices.h"
#include "verilated.h"
#include "voice.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

static Vaica_voices *top;
static std::vector<uint8_t> ram;
static uint64_t clocks;
static uint64_t rs = 88172645463325252ull;
static uint32_t rnd() { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (uint32_t)rs; }

static void tick()
{
    top->clk = 0; top->eval();
    top->rd_ack = 0;
    if (top->rd_req) {
        const uint32_t a = top->rd_addr & (ram.size() - 1);
        top->rd_data = top->rd_byte ? ram[a] : (uint16_t)(ram[a & ~1u] | ram[a | 1u] << 8);
        top->rd_ack = 1;
    }
    top->clk = 1; top->eval();
    clocks++;
}

int main(int argc, char **argv)
{
    Verilated::commandArgs(argc, argv);
    if (argc < 2) { fprintf(stderr, "usage: Vaica_voices <trace.bin> [-n samples]\n"); return 2; }
    long maxSamples = -1;
    for (int i = 2; i < argc; i++) if (!strcmp(argv[i], "-n")) maxSamples = atol(argv[++i]);
    FILE *f = fopen(argv[1], "rb");
    uint32_t head[4], nreg;
    if (!f || fread(head, 4, 4, f) != 4 || head[0] != 0x31565741) { fprintf(stderr, "not an AICA trace\n"); return 2; }
    ram.resize(head[2]);
    std::vector<uint8_t> regs(0x8000);
    if (fread(ram.data(), 1, ram.size(), f) != ram.size() || fread(&nreg, 4, 1, f) != 1 || nreg > 0x8000) return 2;
    if (fread(regs.data(), 1, nreg, f) != nreg) return 2;
    for (int i = 0; i < 0x2000; i++) if (regs[i]) { fprintf(stderr, "the trace does not start from cleared voice registers\n"); return 2; }
    top = new Vaica_voices;
    top->rst = 1; top->we = 0; top->sample = 0; top->dsp_on = head[3] & 1;
    top->mslc = 0; top->lp_clr = 0;
    tick(); tick();
    top->rst = 0;
    // the C++ model beside it, for the monitor registers
    static aicav::Chip model;
    model.ram = ram;
    memcpy(model.reg, regs.data(), 0x8000);
    model.dspEnabled = head[3] & 1;
    model.init();
    long samples = 0, bad = 0, writes = 0, badMon = 0, monPlaying = 0;
    uint64_t maxClk = 0;
    uint32_t sample = head[1];
    for (;;) {
        int t = fgetc(f);
        uint32_t n, v[32];
        if (t == EOF || fread(&n, 4, 1, f) != 1 || n > 32 || fread(v, 4, n, f) != n) break;
        if (t == 'K') sample = v[0];
        else if (t == 'W') {
            const uint32_t a = v[0] & (ram.size() - 1);
            for (uint32_t b = 0; b < v[1]; b++) ram[(a + b) & (ram.size() - 1)] = (uint8_t)(v[2] >> (8 * b));
            for (uint32_t b = 0; b < v[1]; b++) model.ram[(a + b) & (ram.size() - 1)] = (uint8_t)(v[2] >> (8 * b));
        } else if (t == 'G') {
            const uint32_t a = v[0];
            model.regWrite(v[0], v[1], v[2]);
            if (a < 0x2000 && (a & 3) < 2) {
                top->we = 1; top->waddr = a & ~1u;
                if (v[1] >= 2) { top->wbe = 3; top->wdata = (uint16_t)v[2]; }
                else if (a & 1) { top->wbe = 2; top->wdata = (uint16_t)(v[2] << 8); }
                else { top->wbe = 1; top->wdata = (uint16_t)(v[2] & 0xff); }
                tick();
                top->we = 0;
                writes++;
            }
        } else if (t == 'V') {
            const uint64_t c0 = clocks;
            top->sample = 1; tick(); top->sample = 0;
            while (!top->done && clocks - c0 < 1000000) tick();
            maxClk = std::max<uint64_t>(maxClk, clocks - c0);
            bool ok = (uint32_t)top->mixl == v[0] && (uint32_t)top->mixr == v[1];
            for (int i = 0; i < 16; i++) ok = ok && (uint32_t)top->mixs[i] == v[2 + i];
            if (!ok) {
                if (bad < 8) {
                    printf("sample %u: engine %d %d, Flycast %d %d;", sample, (int32_t)top->mixl, (int32_t)top->mixr,
                           (int32_t)v[0], (int32_t)v[1]);
                    for (int i = 0; i < 16; i++)
                        if ((uint32_t)top->mixs[i] != v[2 + i]) printf(" MIXS%d %d/%d", i, (int32_t)top->mixs[i], (int32_t)v[2 + i]);
                    printf("\n");
                }
                bad++;
            }
            // the monitor registers of a voice, against the model's state after the same sample
            int32_t ml, mr, ms[16];
            model.step(ml, mr, ms);
            int m = (int)(rnd() % 64), playing[64], np = 0;  // mostly a playing voice, when there is one
            for (int i = 0; i < 64; i++) if (model.v[i].enabled) playing[np++] = i;
            if (np && rnd() % 4) m = playing[rnd() % np];
            const aicav::Voice& mv = model.v[m];
            top->mslc = m; tick();                 // the monitor answers a clock after its select
            top->clk = 0; top->eval();
            const int32_t lvl = mv.aegVal >> 16;
            const uint32_t eg = lvl > 0x3BF ? 0x1FFF : (uint32_t)lvl & 0x1fff;
            uint32_t mca = mv.CA & 0xffff;
            if (mv.LEA > mv.LSA && mv.LEA > 3) mca = std::min(mca, mv.LEA - 3);
            if (top->mon_eg != eg || top->mon_sgc != (uint32_t)mv.aegState || top->mon_lp != mv.looped || top->mon_ca != mca) {
                if (badMon < 5)
                    printf("sample %u voice %d monitor: EG %x/%x SGC %d/%d LP %d/%d CA %u/%u\n", sample, m, top->mon_eg, eg,
                           top->mon_sgc, mv.aegState, top->mon_lp, mv.looped, top->mon_ca, mca);
                badMon++;
            }
            monPlaying += mv.enabled;
            if (++samples == maxSamples) break;
        }
    }
    fclose(f);
    printf("%ld samples, %ld voice register writes; %ld differ; at most %llu clocks a sample; monitor: %ld checked "
           "(%ld of a playing voice), %ld differ\n", samples, writes, bad, (unsigned long long)maxClk, samples, monPlaying, badMon);
    bad += badMon;
    delete top;
    return bad ? 1 : 0;
}
