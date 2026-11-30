// tb_cart.cpp: the cartridge board and its G1 DMA (rtl/aw_cart.sv) against a port of Flycast's AWCartridge
// (awcartridge.cpp: the registers, recalc_dma_offset, GetDmaPtr, the PIO read and write) and its cartridge DMA scheduling,
// with MAME's decryption. A random image (made so that its header gives a chosen mpr_offset, and its file records point
// inside it), random keys and image sizes (a 320 MB one among them, like KOF XI's region), then random register writes,
// PIO reads and writes, bank changes and DMAs; after each DMA all of the main RAM it may have touched is compared.
// Build and run: run_cart.sh [operations per image]
#include "Vtb_cart_top.h"
#include "verilated.h"
#include "ddr3port.h"
#include <cstdio>
#include <cstring>
#include <vector>
#include <algorithm>

typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
static Vtb_cart_top *t;
static Ddr3Port ddr;
static int checks, fails;
static u64 clocks;
static const u64 CART = 0x24000000, MAIN = 0x38000000;

static uint32_t rng = 99;
static uint32_t rnd() { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }

// ---------------------------------------------------------------- MAME's decryption
static const int permutation_table[4][16] = {
	{14,1,11,15,7,3,8,13,0,4,2,12,6,10,5,9}, {8,10,1,3,7,4,11,2,5,15,6,0,12,13,9,14},
	{4,5,9,6,1,13,7,11,10,0,14,12,8,15,2,3}, {12,7,11,2,0,5,15,6,1,8,14,4,9,13,3,10} };
struct sbox_set { u8 S0[32]; u8 S1[16]; u8 S2[16]; u8 S3[8]; };
static const sbox_set sboxes_table[4] = {
	{ {11,8,6,25,2,7,23,28,5,10,21,20,1,26,17,19,14,27,22,30,15,4,9,24,31,3,16,12,0,18,29,13},
	  {13,5,9,6,4,2,11,10,12,0,8,1,3,14,15,7}, {1,13,11,3,8,7,9,10,12,15,4,14,0,5,6,2}, {3,0,5,6,2,4,1,7} },
	{ {9,15,28,7,13,24,2,23,21,1,22,16,18,8,17,31,27,6,30,12,4,20,5,19,0,25,3,29,10,14,11,26},
	  {5,2,13,11,8,6,12,1,4,3,0,10,14,15,7,9}, {11,6,10,0,12,1,8,14,2,9,13,3,7,4,15,5}, {1,5,6,2,4,7,3,0} },
	{ {17,25,29,27,5,11,10,21,2,8,13,0,30,3,14,16,22,1,7,15,31,18,4,20,9,19,26,24,23,28,12,6},
	  {15,3,2,11,7,14,6,12,1,13,0,8,9,4,10,5}, {6,12,5,7,4,8,2,3,1,14,13,11,9,10,0,15}, {5,1,0,3,4,6,2,7} },
	{ {7,21,9,20,10,28,31,11,16,15,14,30,27,23,5,25,0,22,24,2,6,17,3,18,4,12,13,19,26,1,29,8},
	  {10,6,5,1,13,0,9,2,15,14,7,11,8,3,12,4}, {8,6,15,13,2,7,1,3,11,0,14,10,4,5,12,9}, {6,5,4,1,0,2,3,7} } };
static const int xor_table[16] = { 0x0000, -1, 0x97CF, 0x4BE3, 0x2255, 0x8DD6, -1, 0xC6A2, 0xA1E8, 0xB3BF, 0x3B1A, 0x547A, -1,
	0x935F, -1, -1 };
static u16 bitswap16(u32 v, const int *b)   // b[0] -> bit 15 ... b[15] -> bit 0
{
	u16 r = 0;
	for (int i = 0; i < 16; i++) r |= ((v >> b[i]) & 1) << (15 - i);
	return r;
}
static u16 decrypt(u16 c, u32 address, u8 key)
{
	const int *pbox = permutation_table[key >> 6];
	const sbox_set *ss = &sboxes_table[(key >> 4) & 3];
	int pb[16]; for (int i = 0; i < 16; i++) pb[i] = pbox[15 - i];
	u16 aux = bitswap16(c, pb);
	static const int ab[16] = { 13,5,2, 14,10,9,4, 15,11,6,1, 12,8,7,3,0 };
	aux = aux ^ bitswap16(address, ab);
	u8 b0 = aux & 0x1f, b1 = (aux >> 5) & 0xf, b2 = (aux >> 9) & 0xf, b3 = aux >> 13;
	b0 = ss->S0[b0]; b1 = ss->S1[b1]; b2 = ss->S2[b2]; b3 = ss->S3[b3];
	return (u16)(((b3 << 13) | (b2 << 9) | (b1 << 5) | b0) ^ xor_table[key & 0xf]);
}

// ---------------------------------------------------------------- the image and the model (Flycast's AWCartridge)
static u32 romSize;
static u8 key;
static u16 rom16(u32 i) { return (u16)(ddr.word((u32)((CART + 2ull * i) >> 3)) >> (16 * (i & 3))); }
static void setRom16(u32 i, u16 v)
{
	u64 &w = ddr.word((u32)((CART + 2ull * i) >> 3));
	w = (w & ~(0xffffull << (16 * (i & 3)))) | ((u64)v << (16 * (i & 3)));
}
static u16 encryptTo(u16 want, u32 address)  // the cipher word that decrypts to want at address
{
	for (u32 c = 0; c < 0x10000; c++) if (decrypt((u16)c, address, key) == want) return (u16)c;
	return 0;
}
static u32 mpr_offset, epr_offset, mpr_file_offset, dma_offset, dma_limit;
static u16 mpr_record_index, mpr_first_file_index;
static u32 mpr_bank;
static u16 decrypt16(u32 address) { return decrypt(rom16(address % (romSize / 2)), address, key); }
enum { EPR, MPR_RECORD, MPR_FILE };
static void recalc(int mode)
{
	switch (mode)
	{
	case EPR: dma_offset = epr_offset * 2; dma_limit = mpr_offset; break;
	case MPR_RECORD: dma_offset = mpr_offset + mpr_record_index * 0x40; dma_limit = std::min((u32)0x8000000, romSize); break;
	case MPR_FILE:
	{
		u32 fo = (mpr_bank * 0x8000000 + mpr_offset + mpr_first_file_index * 0x40 + 8) / 2;
		dma_offset = decrypt16(fo) | (decrypt16(fo + 1) << 16);
		dma_offset = (mpr_offset + dma_offset + mpr_file_offset * 2) & 0x7ffffff;
		dma_limit = std::min((u32)0x8000000, romSize);
		break;
	}
	}
	if (dma_offset >= mpr_offset)
	{
		u32 bb = mpr_bank * 0x8000000;
		dma_offset += bb;
		dma_limit = std::min(dma_limit + bb, romSize);
	}
}
static u16 pioRead()
{
	u32 ro = epr_offset & 0x3ffffff;
	if (ro >= mpr_offset / 2) ro += mpr_bank * 0x4000000;
	return (romSize > ro * 2) ? rom16(ro) : 0;
}
static std::vector<u8> mram(0x1000000);
static void dmaModel(u32 star, u32 len)
{
	u32 start = star & 0x1FFFFFE0;
	u32 total = (len + 31) & ~31u, done = 0;
	while (done < total)
	{
		u32 l = std::min(total - done, 1024u);
		done += l;
		while (l > 0)
		{
			u32 bl = std::min(std::min(l, 32u), dma_limit - dma_offset);
			if (bl == 0)
			{
				// zeros to the end (Flycast: in 8-byte steps, up to 6 bytes past it)
				for (u32 i = 0; i < l; i++, start++) mram[start & 0xffffff] = 0;
				break;
			}
			u32 off = dma_offset / 2;
			for (u32 i = 0; i < bl / 2; i++)
			{
				u16 w = decrypt16(off + i);
				mram[(start + 2 * i) & 0xffffff] = (u8)w; mram[(start + 2 * i + 1) & 0xffffff] = (u8)(w >> 8);
			}
			dma_offset += bl;
			l -= bl; start += bl;
		}
	}
}

// ---------------------------------------------------------------- the bench
static void tick()
{
	ddr.before();
	t->ddr_busy = ddr.busy; t->ddr_dout_ready = ddr.doutReady; t->ddr_dout = ddr.dout;
	t->clk = 0; t->eval();
	ddr.after(t->ddr_rd, t->ddr_we, t->ddr_addr, t->ddr_burst, t->ddr_din, t->ddr_be);
	t->clk = 1; t->eval();
	t->r_req = 0; t->gd_start = 0;
	clocks++;
}
static u32 reg(bool we, u32 a, u16 d)
{
	t->r_req = 1; t->r_we = we; t->r_addr = a; t->r_wdata = d;
	tick();
	for (int n = 0; n < 100000; n++) { if (t->r_ack) return t->r_rdata; tick(); }
	printf("  FAIL register %02X never answered\n", a); fails++; exit(1);
}
static void expect(bool ok, const char *what, u32 got, u32 want)
{
	checks++;
	if (!ok) { fails++; if (fails < 30) printf("  FAIL %s: %08X (want %08X)\n", what, got, want); }
}

int main(int argc, char **argv)
{
	Verilated::commandArgs(argc, argv);
	const int nops = argc > 1 ? atoi(argv[1]) : 400;
	t = new Vtb_cart_top;
	static const u32 sizes[] = { 0x4000000, 0x8000000, 0x9000000, 0x14000000 };
	static const u8 keys[] = { 0x45, 0xaa, 0x99, 0xed, 0xdb, 0x77, 0xd3, 0x82, 0x1d, 0x25, 0x2a, 0x01, 0xc6 };
	u64 dmas = 0, pios = 0, dbytes = 0;
	for (int img = 0; img < 8; img++)
	{
		key = keys[rnd() % (sizeof keys)];
		romSize = (img == 0) ? 0x14000000 : sizes[rnd() % 4];
		// a fresh image: random words (a hash of the address), then the header and records set
		ddr.pages.clear();
		const u32 seed = rnd();
		ddr.fill = [seed](u32 a) { u64 x = (u64)a * 0x9E3779B97F4A7C15ull ^ seed; x ^= x >> 29; x *= 0xBF58476D1CE4E5B9ull; return x ^ (x >> 32); };
		const u32 mpr = 0x800000 * (1 + rnd() % 3);          // mpr_offset, bytes
		setRom16(0x2C, encryptTo((u16)mpr, 0x2C));
		setRom16(0x2D, encryptTo((u16)(mpr >> 16), 0x2D));
		// the file records 0..63 of each bank: the first file's offset (record + 8) within 1 MB of the MPR area
		for (u32 bank = 0; bank < 4; bank++)
			for (u32 r = 0; r < 64; r++)
			{
				const u32 fo = (bank * 0x8000000 + mpr + r * 0x40 + 8) / 2;
				const u32 v = (rnd() & 0xffffe) | (rnd() % 4 == 0 ? 0x10000000 : 0);
				if (2ull * fo + 4 <= romSize) { setRom16(fo, encryptTo((u16)v, fo)); setRom16(fo + 1, encryptTo((u16)(v >> 16), fo + 1)); }
			}
		std::fill(mram.begin(), mram.end(), 0);
		for (u32 a = 0; a < 0x1000000; a += 8) ddr.word((u32)((MAIN + a) >> 3)) = 0;
		ddr.lat = 4 + rnd() % 30; ddr.busyPct = rnd() % 30;
		t->key = key; t->rom_size = romSize;
		t->rst = 1; tick(); tick(); t->rst = 0;
		mpr_offset = decrypt16(0x2C) | (decrypt16(0x2D) << 16);
		epr_offset = mpr_record_index = mpr_first_file_index = mpr_file_offset = mpr_bank = dma_offset = dma_limit = 0;
		for (int i = 0; i < 200; i++) tick();
		printf("image %d: %u MB, key %02X, mpr_offset %08X\n", img, romSize >> 20, key, mpr_offset);
		for (int k = 0; k < nops; k++)
		{
			const int op = rnd() % 12;
			switch (op)
			{
			case 0: case 1:
			{	// EPR offset (in the EPR area, or anywhere, or the bank register)
				u32 v = rnd() % 3 == 0 ? (rnd() % (romSize / 2 - 0x100000)) : (rnd() % (mpr_offset / 2));
				if (rnd() % 8 == 0) v = 0x7fffff;
				epr_offset = (epr_offset & 0xffff0000) | (v & 0xffff); reg(true, 0x00, (u16)v); recalc(EPR);
				epr_offset = (epr_offset & 0xffff) | (v & 0xffff0000); reg(true, 0x04, (u16)(v >> 16)); recalc(EPR);
				break;
			}
			case 2: { u16 v = rnd() % 100; mpr_record_index = v; reg(true, 0x0C, v); recalc(MPR_RECORD); break; }
			case 3:
			{
				u16 v = rnd() % 64; mpr_first_file_index = v; reg(true, 0x10, v); recalc(MPR_FILE);
				u32 f = rnd() & 0x7ffff;
				mpr_file_offset = (mpr_file_offset & 0xffff0000) | (f & 0xffff); reg(true, 0x14, (u16)f); recalc(MPR_FILE);
				mpr_file_offset = (mpr_file_offset & 0xffff) | (f & 0xffff0000); reg(true, 0x18, (u16)(f >> 16)); recalc(MPR_FILE);
				break;
			}
			case 4:
			{	// PIO write: the bank, at EPR offset 0x7FFFFF
				// only banks the image has (past its end Flycast wraps the address, which no game asks for)
				u16 v = rnd() & 0xfffc;
				u32 nb = 0; while (nb < 3 && (nb + 1) * 0x8000000ull + mpr_offset + 0x2000000 <= romSize) nb++;
				v |= rnd() % (nb + 1);
				if (epr_offset == 0x7fffff) mpr_bank = v & 3;
				reg(true, 0x80, v);
				break;
			}
			case 5: case 6:
			{
				const u32 got = reg(false, 0x80, 0);
				expect(got == pioRead(), "PIO read", got, pioRead());
				pios++;
				break;
			}
			case 7:
			{
				const u32 got = reg(false, 0x04 * (rnd() % 7), 0);
				expect(got == 0xffff, "another register read", got, 0xffff);
				break;
			}
			default:
			{	// a DMA
				const u32 star = 0x0C000000 | (rnd() & 0xffffe0);
				const u32 len = (rnd() % 4 == 0) ? 1 + rnd() % 4096 : 32 * (1 + rnd() % 64);
				if (((star & 0xffffff) + ((len + 31) & ~31u)) > 0x1000000) break;
				// not past the image (Flycast wraps the address there; no game reads past its cartridge)
				if ((u64)dma_offset + len + 64 > romSize && dma_offset < dma_limit) break;
				if ((u64)dma_offset + 64 > romSize) break;
				const u32 off0 = dma_offset, lim0 = dma_limit;
				dmaModel(star, len);
				t->gdstar = star; t->gdlen = len; t->gd_start = 1;
				tick();
				int n = 0;
				while (!t->gd_done && n < 2000000) { tick(); n++; }
				expect(t->gd_done, "DMA done", t->gd_done, 1);
				for (int w = 0; w < 64; w++) tick();     // the last beats leave the arbiter
				int bad = 0;
				const u32 lo = star & 0xffffe0, hi = lo + ((len + 31) & ~31u);
				for (u32 a = (lo >= 64 ? lo - 64 : 0); a < std::min(hi + 64, 0x1000000u); a++)
				{
					const u8 g = ddr.rd8(MAIN + a);
					if (g != mram[a] && bad++ < 3) printf("  FAIL main RAM %06X after a DMA of %u from %08X: %02X (want %02X)\n",
						a, len, dma_offset, g, mram[a]);
				}
				if (bad && fails < 3)
				{
					printf("    DMA from %08X (limit %08X), %u bytes to %08X; got / want:\n   ", off0, lim0, len, star);
					for (u32 a = lo; a < lo + 32; a++) printf(" %02X/%02X", ddr.rd8(MAIN + a), mram[a]);
					printf("\n");
				}
				checks++; if (bad) fails++;
				dmas++; dbytes += len;
				break;
			}
			}
		}
	}
	printf("%s: %d of %d checks; %llu DMAs (%llu bytes), %llu PIO reads, %llu clocks\n", fails ? "FAIL" : "PASS",
		checks - fails, checks, (unsigned long long)dmas, (unsigned long long)dbytes, (unsigned long long)pios,
		(unsigned long long)clocks);
	delete t;
	return fails ? 1 : 0;
}
