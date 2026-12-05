// tb_ch2.cpp: the CH2 DMA engine (rtl/holly_ch2.sv) against what Flycast's DMAC_Ch2St does: random transfers into the
// tile accelerator's FIFO (every word checked in order against main RAM, the FIFO taking words at random), into video
// memory over the 64-bit and the 32-bit texture paths (every byte of video memory checked against a model that writes
// through pvr_map32), the YUV path (read and dropped), a source that wraps at the end of main RAM, a source outside area 3
// and a DMAOR that forbids the transfer. Build and run: run_ch2.sh [transfers].
#include "Vtb_ch2_top.h"
#include "verilated.h"
#include "ddr3port.h"
#include <cstdio>
#include <cstring>
#include <vector>

typedef uint32_t u32;
static Vtb_ch2_top *t;
static Ddr3Port ddr;
static int checks, fails;
static uint64_t clocks;

static const uint64_t MAIN = 0x38000000, VRAM = 0x39000000;     // byte addresses of the window's areas
static std::vector<uint8_t> vref(0x800000);                     // video memory as it should be

static uint32_t rng = 777;
static uint32_t rnd() { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }

static int readyPct = 70;
static std::vector<u32> taGot;

static void tick()
{
	ddr.before();
	t->ddr_busy = ddr.busy;
	t->ddr_dout_ready = ddr.doutReady;
	t->ddr_dout = ddr.dout;
	t->ta_ready = (int)(rnd() % 100) < readyPct;
	t->clk = 0; t->eval();
	if (t->ta_valid && t->ta_ready) taGot.push_back(t->ta_data);
	ddr.after(t->ddr_rd, t->ddr_we, t->ddr_addr, t->ddr_burst, t->ddr_din, t->ddr_be);
	t->clk = 1; t->eval();
	t->start = 0;
	clocks++;
}

static void expect(bool ok, const char *what, u32 got, u32 want)
{
	checks++;
	if (!ok) { fails++; printf("  FAIL %s: %08X (want %08X)\n", what, got, want); }
}

static u32 map32(u32 o)
{
	o &= 0x7fffff;
	return (o & 3) | ((o & 0x3ffffc) << 1) | (((o >> 22) & 1) << 2);
}

// one transfer; returns false if it never finished
static bool run(u32 sar2, u32 stat, u32 len, bool lm0, bool lm1, u32 dmaor, int &n_ta, bool quiet)
{
	taGot.clear();
	const u32 len_eff = len & 0x00ffffe0;
	t->sar2 = sar2; t->c2dstat = stat & 0x03ffffe0; t->c2dlen = len_eff; t->dmaor = dmaor;
	t->lmmode0 = lm0; t->lmmode1 = lm1;
	t->start = 1;
	tick();
	uint64_t lim = clocks + 200000 + 64ull * len_eff;
	bool done = false;
	u32 stat_end = 0, moved = 0;
	while (clocks < lim && !done)
	{
		tick();
		if (t->done) { done = true; stat_end = t->stat_end; moved = t->moved; }
	}
	for (int i = 0; i < 200; i++) tick();          // anything after done would show
	if (dmaor != 0x8201 && (dmaor & 0xffff8201) != 0x8201)
	{
		expect(!done, "a DMAOR that forbids it: no done", done, 0);
		return true;
	}
	expect(done, "done", done, 1);
	if (!done) return false;
	const u32 src = sar2 & 0x1fffffe0;
	if ((src >> 26) != 3)
	{
		expect(moved == 0, "a source outside area 3: nothing moved", moved, 0);
		expect(taGot.empty(), "  and nothing into the FIFO", (u32)taGot.size(), 0);
		return true;
	}
	expect(moved == len_eff, "bytes moved", moved, len_eff);
	const u32 dst = stat & 0x01ffffe0;
	if (!(dst & 0x01000000))
	{
		if (dst & 0x00800000)
		{
			expect(taGot.empty(), "YUV path: nothing into the polygon FIFO", (u32)taGot.size(), 0);
		}
		else
		{
			expect(taGot.size() == len_eff / 4, "FIFO words", (u32)taGot.size(), len_eff / 4);
			int bad = 0;
			for (size_t i = 0; i < taGot.size() && i < len_eff / 4; i++)
			{
				const u32 want = ddr.rd32(MAIN + ((src + 4 * i) & 0xffffff));
				if (taGot[i] != want && bad++ < 4) printf("  FAIL FIFO word %zu: %08X (want %08X)\n", i, taGot[i], want);
			}
			checks++; if (bad) fails++;
			n_ta += (int)taGot.size();
		}
		expect(stat_end == (stat & 0x03ffffe0), "SB_C2DSTAT unchanged by the FIFO path", stat_end, stat & 0x03ffffe0);
	}
	else
	{
		const bool p64 = (stat & 0x02000000) ? !lm1 : !lm0;
		for (u32 i = 0; i < len_eff; i++)
		{
			const uint8_t v = ddr.rd8(MAIN + ((src + i) & 0xffffff));
			const u32 o = (dst & 0xffffff) + i;
			if (p64) vref[o & 0x7fffff] = v;
			else vref[map32(o)] = v;
		}
		int bad = 0;
		for (u32 a = 0; a < 0x800000; a += 8)
		{
			uint64_t w = ddr.word((u32)((VRAM + a) >> 3)), r;
			memcpy(&r, &vref[a], 8);
			if (w != r && bad++ < 4) printf("  FAIL video memory %06X: %016llX (want %016llX)\n", a,
				(unsigned long long)w, (unsigned long long)r);
		}
		checks++; if (bad) fails++;
		const u32 want = (p64 ? 0xa4000000 : 0xa5000000) + (dst & 0xffffff) + len_eff;
		expect(stat_end == want, "SB_C2DSTAT after the texture path", stat_end, want);
	}
	if (!quiet) printf("  %08X -> %08X, %u bytes%s: done at clock %llu\n", sar2, stat, len_eff,
		(dst & 0x01000000) ? ((stat & 0x02000000 ? !lm1 : !lm0) ? " (64-bit path)" : " (32-bit path)") : "",
		(unsigned long long)clocks);
	return true;
}

int main(int argc, char **argv)
{
	Verilated::commandArgs(argc, argv);
	const int nrand = argc > 1 ? atoi(argv[1]) : 60;
	t = new Vtb_ch2_top;
	// main RAM with a pattern
	for (u32 a = 0; a < 0x1000000; a += 4) ddr.wr32(MAIN + a, a * 0x9E3779B1u ^ 0x5A5A0000u);
	t->rst = 1; tick(); tick(); t->rst = 0; tick();
	int n_ta = 0;

	printf("directed\n");
	run(0x0C001000, 0x10000000, 0x400, false, false, 0x8201, n_ta, false);
	run(0x8CFFFF00, 0x10000000, 0x200, false, false, 0x8201, n_ta, false);       // wraps at the end of main RAM
	run(0x0C002000, 0x11000000, 0x800, false, false, 0x8201, n_ta, false);       // 64-bit path
	run(0x0C003000, 0x11000100, 0x800, true, false, 0x8201, n_ta, false);        // 32-bit path
	run(0x0C004000, 0x113FFF80, 0x100, true, false, 0x8201, n_ta, false);        // 32-bit path across the banks
	run(0x0C005020, 0x13000040, 0x1E0, false, true, 0x8201, n_ta, false);        // 0x13: LMMODE1 says 32-bit
	run(0x0C005020, 0x13000040, 0x1E0, true, false, 0x8201, n_ta, false);        //   and 64-bit
	run(0x0C006000, 0x10800000, 0x100, false, false, 0x8201, n_ta, false);       // YUV path: dropped
	run(0x0C007000, 0x10000000, 0x40, false, false, 0x0001, n_ta, false);        // DMAOR forbids
	run(0x04007000, 0x10000000, 0x40, false, false, 0x8201, n_ta, false);        // source in area 1
	run(0x0C008000, 0x10000000, 0, false, false, 0x8201, n_ta, false);           // nothing to move
	// Demolish Fist's character select (2026-12-05): 512 KB in one transfer, its textures, high in video memory
	run(0x8CACE4E0, 0x116DE020, 0x80000, false, false, 0x8201, n_ta, false);     //   64-bit path
	run(0x8CACE4E0, 0x116DE020, 0x80000, true, false, 0x8201, n_ta, false);      //   32-bit path

	printf("random (%d)\n", nrand);
	for (int k = 0; k < nrand; k++)
	{
		readyPct = 20 + rnd() % 81;
		ddr.busyPct = rnd() % 40;
		ddr.lat = 5 + rnd() % 40;
		const u32 sar2 = 0x0C000000 | ((rnd() & 0xffffe0) % 0x1000000);
		const u32 len = 32 * (1 + rnd() % 256);
		u32 stat;
		const int kind = rnd() % 3;
		if (kind == 0) stat = 0x10000000 | (rnd() & 0x7fffe0);
		else stat = (rnd() & 1 ? 0x13000000 : 0x11000000) | (rnd() & 0x7fffe0);
		if (!run(sar2, stat, len, rnd() & 1, rnd() & 1, 0x8201, n_ta, true)) break;
	}
	printf("%s: %d of %d checks; %d FIFO words, %llu clocks, DDR3 %llu beats read, %llu written\n",
		fails ? "FAIL" : "PASS", checks - fails, checks, n_ta, (unsigned long long)clocks,
		(unsigned long long)ddr.rdBeats, (unsigned long long)ddr.wrBeats);
	delete t;
	return fails ? 1 : 0;
}
