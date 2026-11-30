# Atomiswave on FPGA: per-game feasibility from workload profiling

Covers all 28 MAME 0.289 Atomiswave sets, 5,400 vblanks each: 2,100 of attract mode, then 3,300 with scripted coin, start
and button input. Measured with the Flycast-based profiler in `../work/awprof/tool/` (method and limits in its `README.md`).

Data files:
- `workload_tables.md`: the full tables.
- `../../work/awprof/`, outside the repository because it is made from the ROMs:
  - `report.json`;
  - snapshot sheets `contact_1..4.png`, showing what each game was doing every 600 vblanks;
  - `per-game/`: per-game summaries and the per-vblank CSVs.

## Bottom line

The CPU sizing is measured for a **single-issue soft SH-4 at 100 MHz**, a realistic target on the DE10-Nano's Cyclone V:

| Result at 100 MHz | Games |
|---|---|
| **Fits** (p99 at or below ~90 MHz) | KOF XI, Metal Slug 6, Samurai Shodown VI, NeoGeo Battle Coliseum, Extreme Hunting 2, Sushi Bar, WaiWai Drive, Sega Clay Challenge, Salaryman Kintaro, Animal Basket, Victory Furlong |
| **Mostly fits**, brief slowdowns (overrun at or below 15% of game frames) | KOF NeoWave, Guilty Gear Isuka, Knights of Valour 7 Spirits, Maximum Speed, Sega Bass Fishing Challenge |
| **Needs a ~150 MHz-class core** (overrun at 150 MHz at or below 5%) | The Rumble Fish, The Rumble Fish 2, Guilty Gear X ver.1.5, Demolish Fist, Faster Than Speed, Block Pong-Pong, Dirty Pigskin Football, Extreme Hunting, Ranger Mission |
| **Needs more than 150 MHz** | Dolphin Blue, Fist of the North Star, Sports Shooting USA |

These are lower bounds. The estimate counts SH-4 issue cycles plus 20 cycles per cache-line miss and nothing else. A real
soft core also stalls on load-use and FPU latency, so add roughly 10–30%. The tight "fits" cases (KOF XI 85, NGBC 88,
Samurai Shodown VI 91 MHz at p99) then need some care.

The other hardware features are much simpler than the full SH-4 / CLX2 feature set, and they are uniform across all 28 games:

- **MMU.** 11 games enable address translation (MMUCR.AT=1), but only to map the store queues. Under translation there
  were zero data or instruction accesses through P0/U0 and zero UTLB misses. A UTLB lookup on the SQ flush path is enough:
  no ITLB, no page faults, no exception handling for translation.
- **Caches.** CCR is 0x0105 in every game: copy-back I- and O-cache, no OC-RAM (ORA), no index-mode changes (OIX/IIX).
- **Double precision.** Only Faster Than Speed uses it, about 8 ops in some frames. A trap or slow microcoded path is fine.
- **FPU.** Vector ops matter for the 3D games. FTRV reaches up to ~20k per vblank (Bass Fishing), and FPU instructions
  are 8–21% of busy instructions in 3D titles. The 2D fighters barely use the FPU (1–4%).
- **PowerVR2.** Translucent polygons use **auto-sort (per-pixel translucency sorting)** in 27 of 28 games (Dirty Pigskin
  presorts). This is the one costly CLX2 feature every game needs. Render-to-texture shows up only in Maximum Speed and
  Demolish Fist. Modifier volumes appear in Faster Than Speed, Sports Shooting USA, Maximum Speed, Dolphin Blue and the
  Extreme Hunting games. VQ textures are common in the 3D titles.
- **Triangle load** is modest: at most ~18k triangles per frame (Dolphin Blue, KOV7). Most 2D games stay under 4k.
- **Pixel load** is the heavy part for the PVR. Overdraw reaches 6–8.5 screens at p99 (Dolphin Blue, KOF NeoWave,
  Fist of the North Star, Faster Than Speed, Extreme Hunting), mostly translucent. A 1-pixel/clock shading pipe at
  100 MHz has a budget of about 5.4 screens per 60 Hz frame, the same nominal rate as the original chip. The tile
  model below counts what is actually shaded and what it costs in VRAM reads.

## PowerVR2 tile model

The profiler rasterises every fourth render into 32×32 tiles the way the CLX2 does (opaque depth pass, then the
auto-sorted translucent list peeled one layer per pass) and follows every texel read through a set of texture caches.
The full table is in `workload_tables.md`. All figures are p99 per render unless noted.

- **Texture reads need a cache, and a small one is enough.** Without a cache the 3D games read 10–50 MB of VRAM per
  render (Extreme Hunting 50, Demolish Fist 47, Bass Fishing 45, Faster Than Speed 40), which is 1–3 GB/s. VQ textures
  are the reason: each texel costs a 1-byte index plus an 8-byte codebook entry. A 32 KB direct-mapped cache of
  32-byte lines brings every game to 0.4–2.0 MB per render, at most about 120 MB/s (KOF XI, Clay Challenge). Going
  to 128 KB or 4-way gains little (worst case 1.7 MB). An 8 KB cache gives at most 4.3 MB; 2 KB is not enough
  (up to 23 MB).
- **2D games get nothing from the cache but need little.** KOF XI, NGBC, Sushi Bar, Animal Basket and WaiWai Drive read
  0.8–2.7 MB per render with or without a cache: point-sampled sprites touch each texel once.
- **Shaded pixels (TSP).** 3–5 screens per render in most games; 6.5–7.9 in Clay Challenge, KOF NeoWave and Fist of
  the North Star. At one pixel per clock that is 50–100% of a 60 Hz frame at 100 MHz in most games, and over 100% in those three
  (119%, 134%, 145%). Hidden opaque pixels are already excluded, so this is the floor for a deferred renderer.
- **Sorting by peeling multiplies the ISP work.** A tile needs as many translucent passes as its deepest stack of
  visible translucent fragments: up to 35 in the worst tile (Bass Fishing) and up to 8 averaged over the screen. The translucent list is
  re-walked on every pass, so ISP work is typically 2–9× that of a single pass (Fist of the North Star 13% → 112%, Demolish
  Fist 18% → 109%, KOF NeoWave 11% → 76%).
- **ISP plus TSP against the frame.** 15 games stay within one 60 Hz frame at p99. The other 13 exceed it in their worst
  frames: Fist of the North Star 257%, KOF NeoWave 210%, Bass Fishing 204%, Demolish Fist 191% (a 30 fps game, so
  about 95% of its budget), Clay Challenge 174%, Dolphin Blue 144%, Extreme Hunting 141%, KOF XI 134%, Faster Than
  Speed 125% (30 fps), Rumble Fish 115%, Extreme Hunting 2 109%, Metal Slug 6 105%, Maximum Speed 102%.
  Medians are 24–93% everywhere except Demolish Fist (152%, 76% of its 30 fps budget).

What this means for the design:
- VRAM can sit behind a 32 KB texture cache on the SDRAM module or DDR3; raw VRAM speed is not the limit.
- The ISP should not re-walk the whole translucent list per layer at the original chip's rate. Either it runs several
  ISP units in parallel, or it sorts each tile's fragments in one pass (per-pixel fragment lists, bounded depth).
- The TSP needs more than one pixel per clock at 100 MHz, or a second pipe, for the heaviest five or six games.

Two of the three clock costs match published figures for the chip: the ISP tests 32 pixels per clock, and the nominal
shading rate is 100 M pixels per second (see `architecture.md`). The 4 clocks per polygon per tile is an assumption.
None of the three was measured on the real chip. The counts of passes, pixels and bytes do not depend on them. The model
leaves out modifier volumes, the punch-through list (no game uses it), tile clipping, culling and trilinear filtering.

## AICA sound

The profiler samples the 64 channels and the DSP program at every 44.1 kHz output sample. The full table is in
`workload_tables.md`.

- **Voices.** Most games play 2–3 voices on average and under 13 at once. The heavy ones are The Rumble Fish (54 at
  once), Dolphin Blue (52), Knights of Valour 7 Spirits (51), The Rumble Fish 2 (37), Faster Than Speed (32),
  Sushi Bar (27) and Demolish Fist (26). No game was seen using all 64.
- **Formats.** ADPCM carries most of the sound in 22 games, and every game uses it except Fist of the North Star and
  Samurai Shodown VI, which use 8-bit PCM plus the long-stream ADPCM mode. 16-bit PCM is the main format in NGBC,
  KOF XI, Metal Slug 6 and Block Pong-Pong. All four formats are needed.
- **Pitch.** Channels step up to 4 wave samples per output sample (Faster Than Speed). ADPCM has to decode every
  skipped sample, so the decoder peaks at 34 nibbles per output sample (Faster Than Speed, The Rumble Fish), about 1.5M per second.
- **Low-pass filter.** Used by 4 games: Faster Than Speed (87% of playing channel-samples), Sports Shooting USA (77%),
  Maximum Speed (62%), Demolish Fist (54%). KOV7 and Sushi Bar show a trace (about 1%).
- **LFO.** Pitch LFO in Maximum Speed (11%) and the two Rumble Fish games (1%). Amplitude LFO: never.
- **DSP.** 11 games load a DSP program: 84 steps in six of them (NGBC, KOF XI, both Rumble Fish games, Maximum
  Speed, Sports Shooting USA), 76 in Dolphin Blue, Sushi Bar and Victory Furlong, 108 in Demolish Fist, 24 in Metal
  Slug 6. The programs read the delay-line memory in up to 27 steps and write it in up to 11. The other 17 games
  leave the DSP empty; some of them still set DSP send levels, which then do nothing.
- **ARM7.** Running in every game from the start (KOF NeoWave holds it in reset for 6% of the run, while loading).
  Its program, measured later (2026-11-23) in the ten 2D games with Flycast's ARM interpreter (`system.md`, "The
  sound CPU"): the same sound driver in all ten, plain ARMv3 (no Thumb, BX, halfword loads, long multiplies, SWP or
  coprocessor instructions), about 46,000 instructions a vblank of which about 65% poll empty command queues. The
  work is about a million instructions a second.

What this means for the design: the AICA is small next to the CPU and the PowerVR2, but none of it can be left out.
The whole chip is time-multiplexed at a fixed rate, so load is not the question: 64 channel slots and 128 DSP steps
per sample are 8,500 operations per millisecond at most, well within one multiplier at the ARM7's 22.6 MHz clock.
Wave memory traffic peaks at 36 samples per output sample, about 3 MB/s. The ARM7 needs little: a small multi-cycle
ARMv3 core at its real clock does its work several times over.

## Per game

Est. MHz is the single-issue clock needed per game frame (busy work plus 20 cycles per miss), at the frame's own rate (60 or
30 fps). Overrun is the share of game frames that would miss their deadline at 100 / 150 MHz. "Gameplay" says whether the
input script reached actual play, judged from the polygon snapshots.

| Game | Gameplay | Frame rate | Est. MHz p50 / p99 | Overrun @100 / @150 | Verdict @100 MHz | Notes |
|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | yes (from ~4200) | 60 | 31 / 88 \* | 8% / 4% \* | fits (tight) | \*p99 is 389 MHz if transition screens are included: they draw under 50 triangles while streaming ~6 MB of RAM per frame. 2D, 336 tris p99. MMU on (SQ only). |
| The Rumble Fish | yes | 60 | 84 / 188 | 18% / 5% | ~150 MHz | 3.8k tris, VQ+mipmaps, 3.9× overdraw |
| Maximum Speed | yes | 60 | 52 / 184 | 7% / 6% | brief slowdowns | Peaks are heavy (~185). Render-to-texture, modifier volumes (672 tris), 21% non-twiddled textures. |
| Dolphin Blue | yes | 60 | 129 / 180 | 86% / 18% | >150 MHz | Heaviest overall: 17.9k tris, 8.5× overdraw, 100% VQ and fog, shadow volumes |
| Guilty Gear X ver.1.5 | yes | 60 | 86 / 179 | 35% / 3% | ~150 MHz | 2D, 1.4k tris, point sampling |
| Fist of the North Star | yes | 60 (23% at 30) | 113 / 178 | 64% / 11% | >150 MHz | 2D, 6.1× translucent overdraw; busy even at p50. One frame parsed to 189k tris, probably a TA artifact. |
| Sega Bass Fishing Challenge | attract demo only | 30 (65%) | 78 / 176 | 12% / 11% | brief slowdowns | Highest FPU use (21%, FTRV 20k/vblank). MMU on. Play phase stayed in menus. |
| Sports Shooting USA | yes (from ~4200) | 60 | 99 / 166 | 45% / 23% | >150 MHz | 13.7k tris, most modifier-volume tris (2,968), 15% shadow |
| Extreme Hunting | yes | 60 (19% at 30) | 68 / 157 | 40% / 5% | ~150 MHz | 10k tris, 7.0× overdraw, modifier volumes. MMU on. |
| Ranger Mission | yes (from ~4200) | 60 | 27 / 155 | 32% / 2% | ~150 MHz | 12.3k tris, VQ+mipmaps, 90% fog |
| KOF NeoWave | yes | 60 | 40 / 145 | 5% / <1% | brief slowdowns | Loading takes 15.6 s emulated; the same work needs ~48 s at 100 MHz (RAM streaming through the cache). 7.2× overdraw. MMU on. |
| Block Pong-Pong | yes | 60 | 106 / 142 | 65% / 0 | ~150 MHz | Steady load just above 100 MHz |
| Guilty Gear Isuka | yes | 60 | 57 / 142 | 12% / <1% | brief slowdowns | 2D, point sampling |
| Faster Than Speed | yes (from ~4200) | 30 | 97 / 139 | 43% / 1% | ~150 MHz | 10.3k tris, 7× overdraw, VQ 97%, shadow 41%, modifier volumes, a few double-precision ops |
| The Rumble Fish 2 | yes | 60 | 87 / 135 | 25% / <1% | ~150 MHz | 3k tris, VQ+mipmaps |
| Dirty Pigskin Football | yes | 60 (34% at 30) | 10 / 130 | 27% / <1% | ~150 MHz | 14.6k tris; the only game with presorted translucency. MMU on. |
| Knights of Valour 7 Spirits | yes | 60 (15% at 30) | 84 / 122 | 14% / <1% | brief slowdowns | 17.6k-tri peak in attract; streams ~61 MB of distinct textures over the run |
| Demolish Fist | yes | 30 | 96 / 108 | 26% / <1% | ~150 MHz (marginal) | 11.6k tris, render-to-texture, 4.7× translucent overdraw |
| Samurai Shodown VI | yes | 60 | 32 / 91 | <1% / <1% | fits (tight) | Loading 13 s emulated, ~19 s at 100 MHz. MMU on. |
| KOF XI | yes | 60 | 24 / 85 | 1% / 1% | fits (tight) | 2D, all translucent, 4.2× overdraw. MMU on. |
| Metal Slug 6 | yes | 60 / 30 mix | 32 / 65 | <1% / <1% | fits | 2D, 760 tris p99. MMU on. |
| Extreme Hunting 2 | partial | 60 | 31 / 61 | <1% / <1% | fits | 3.3k tris. MMU on. |
| Sushi Bar | unclear | 60 | 51 / 61 | 1% / <1% | fits | 2D palette textures |
| WaiWai Drive | unclear | 60 | 22 / 61 | 0 / 0 | fits | 2D |
| Sega Clay Challenge | attract demo only | 60 (31% at 30) | 21 / 50 | <1% / 0 | fits | 6.1× overdraw p99. MMU on. |
| Salaryman Kintaro | unclear | 60 | 25 / 41 | <1% / <1% | fits | 2D |
| Animal Basket | unclear | 60 | 22 / 35 | 0 / 0 | fits | 2D, 5.6 MB of textures per frame |
| Victory Furlong | menus only | 60 | 10 / 29 | <1% / <1% | fits (weak coverage) | Play phase never left the menus. MMU on. |

## Memory traffic (for the memory-system design)

- **CPU to main RAM** (fills, write-backs, uncached accesses, SQ to RAM): 10–240 MB/s at p99, 85 MB/s or more in the
  busier games. NGBC's transition screens reach 360 MB/s.
- **DMA**: under 45 MB/s in every game.
- **TA input** (polygon data): up to ~50 MB/s in the 3D games, under 16 MB/s in the 2D ones.
- **Cartridge**: about 7.4 MB/s at most, during loading.
- **CPU to VRAM writes**: up to ~30 MB/s (Guilty Gear X).

## Caveats

- **Timing reference.** Flycast models the SH-4 as dual-issue with no cache-miss stalls, so game pacing follows that
  model. Busy instruction counts don't depend on it.
- **The clock estimate is a lower bound** (see the bottom line).
- **Coverage.** The script reached gameplay in about 20 games, mostly the opening stage or round. Later stages,
  two-player play and boss fights can be heavier. Bass Fishing, Clay Challenge and Victory Furlong were measured
  mostly or only from attract mode.
- **ARM7 measured for the ten 2D games only** (instruction mix and polling share, "AICA sound" above); the other 18
  games' sound programs were not profiled.
- **Sound coverage.** Salaryman Kintaro and Victory Furlong played almost no sound in the measured window, so their AICA rows say little.
