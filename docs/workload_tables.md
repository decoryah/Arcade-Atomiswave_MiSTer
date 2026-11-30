# Atomiswave workload profile (Flycast, headless, SH-4 interpreter at 200 MHz timing)

Measured from vblank 600 on. Attract mode runs to vblank 2100, then the input script inserts coins, presses start and plays. A *game frame* is the run of vblanks between two renders (1 vblank at 60 fps, 2 at 30 fps); gaps of more than 4 vblanks without a render count as loading.

## SH-4 load per game frame (busy = instructions outside detected idle/wait loops)

Clock estimates assume a single-issue core with no dependency stalls, plus 20 cycles per busy-time cache-line miss. "Overrun" is the share of game frames whose busy work would not fit in that frame's time at the given clock. "Worst 1 s" is the heaviest second of continuous rendering. Loading shows emulated seconds and the time the same busy work would take on the modelled core at 100 MHz.

| Game | game frames | 60/30 fps | busy MIPS p50 | p99 | est. MHz p50 | p95 | p99 | worst 1 s | overrun @100 | @150 | @200 | loading s | @100 MHz | FPU share | FTRV/vblank p99 | double FP |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 3994 | 96%/4% | 18 | 171 | 31 | 117 | 389 | 375 | 8% | 4% | 3% | 10.3 | 10.6 | 1% | 390 | no |
| The Rumble Fish | 4415 | 100%/<1% | 50 | 128 | 84 | 149 | 188 | 134 | 18% | 5% | 1% | 6.4 | 6.4 | 4% | 3479 | no |
| Maximum Speed | 4579 | 100%/<1% | 37 | 114 | 52 | 165 | 184 | 183 | 7% | 6% | 0 | 3.6 | 3.7 | 8% | 10453 | no |
| Dolphin Blue | 4756 | 100%/<1% | 86 | 112 | 129 | 166 | 180 | 181 | 86% | 18% | 0 | 0.7 | 0.7 | 13% | 13604 | no |
| Guilty Gear X ver.1.5 | 4581 | 100%/<1% | 60 | 125 | 86 | 144 | 179 | 130 | 35% | 3% | <1% | 3.4 | 4.2 | 1% | 444 | no |
| Fist of the North Star | 3711 | 77%/23% | 97 | 131 | 113 | 162 | 178 | 154 | 64% | 11% | <1% | 3.6 | 4.1 | 1% | 26 | no |
| Sega Bass Fishing Challenge | 2790 | 35%/65% | 61 | 140 | 78 | 176 | 176 | 176 | 12% | 11% | 0 | 3.3 | 3.3 | 21% | 20089 | no |
| Sports Shooting USA | 4618 | 100%/0 | 69 | 121 | 99 | 159 | 166 | 166 | 45% | 23% | <1% | 3.0 | 3.1 | 15% | 16732 | no |
| Extreme Hunting | 3817 | 81%/19% | 42 | 97 | 68 | 150 | 157 | 156 | 40% | 5% | 0 | 4.2 | 4.2 | 8% | 10400 | no |
| Ranger Mission | 4527 | 100%/<1% | 19 | 105 | 27 | 142 | 155 | 155 | 32% | 2% | <1% | 4.1 | 5.0 | 10% | 18198 | no |
| KOF NeoWave | 3807 | 99%/1% | 27 | 63 | 40 | 102 | 145 | 145 | 5% | <1% | <1% | 15.6 | 48.5 | 1% | 0 | no |
| Block Pong-Pong | 4603 | 100%/0 | 70 | 97 | 106 | 142 | 142 | 142 | 65% | 0 | 0 | 3.3 | 3.3 | 12% | 6825 | no |
| Guilty Gear Isuka | 4661 | 100%/<1% | 36 | 94 | 57 | 108 | 142 | 96 | 12% | <1% | <1% | 2.3 | 2.4 | 1% | 68 | no |
| Faster Than Speed | 2317 | 1%/99% | 65 | 98 | 97 | 132 | 139 | 134 | 43% | 1% | <1% | 2.9 | 4.6 | 8% | 12453 | yes |
| The Rumble Fish 2 | 4505 | 100%/<1% | 57 | 89 | 87 | 118 | 135 | 111 | 25% | <1% | 0 | 4.8 | 4.8 | 4% | 2869 | no |
| Dirty Pigskin Football | 3383 | 65%/34% | 6 | 67 | 10 | 127 | 130 | 128 | 27% | <1% | 0 | 3.7 | 3.7 | 8% | 15508 | no |
| Knights of Valour 7 Spirits | 4046 | 85%/15% | 56 | 93 | 84 | 110 | 122 | 122 | 14% | <1% | <1% | 2.1 | 2.1 | 8% | 17104 | no |
| Demolish Fist | 2279 | <1%/100% | 63 | 71 | 96 | 105 | 108 | 107 | 26% | <1% | 0 | 4.2 | 4.2 | 13% | 15714 | no |
| Samurai Shodown VI | 3960 | 99%/1% | 22 | 69 | 32 | 87 | 91 | 91 | <1% | <1% | <1% | 13.1 | 18.6 | 2% | 0 | no |
| KOF XI | 4525 | 98%/2% | 15 | 59 | 24 | 77 | 85 | 102 | 1% | 1% | <1% | 3.1 | 5.6 | 2% | 0 | no |
| Metal Slug 6 | 2895 | 52%/48% | 23 | 46 | 32 | 50 | 65 | 65 | <1% | <1% | <1% | 8.6 | 9.5 | 3% | 596 | no |
| Extreme Hunting 2 | 4517 | 97%/3% | 19 | 39 | 31 | 36 | 61 | 62 | <1% | <1% | 0 | 2.3 | 2.3 | 11% | 2658 | no |
| Sushi Bar | 4594 | 100%/0 | 34 | 42 | 51 | 60 | 61 | 65 | 1% | <1% | 0 | 3.4 | 3.4 | 1% | 13 | no |
| WaiWai Drive | 4644 | 100%/0 | 16 | 46 | 22 | 54 | 61 | 57 | 0 | 0 | 0 | 1.5 | 1.9 | <1% | 0 | no |
| Sega Clay Challenge | 3375 | 69%/31% | 13 | 34 | 21 | 47 | 50 | 46 | <1% | 0 | 0 | 6.1 | 6.1 | 3% | 1967 | no |
| Salaryman Kintaro | 4588 | 100%/0 | 18 | 31 | 25 | 38 | 41 | 41 | <1% | <1% | 0 | 3.5 | 3.5 | <1% | 0 | no |
| Animal Basket | 4686 | 100%/0 | 16 | 26 | 22 | 35 | 35 | 36 | 0 | 0 | 0 | 1.9 | 2.3 | <1% | 0 | no |
| Victory Furlong | 4691 | 100%/<1% | 5 | 22 | 10 | 12 | 29 | 27 | <1% | <1% | <1% | 1.6 | 1.6 | 1% | 0 | no |

## MMU and caches

| Game | MMUCR.AT | P0/U0 data accesses | P0/U0 fetches | SQ flushes via UTLB | UTLB misses | OC-RAM (ORA) | CCR values |
|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | on | 0 | 0 | 27849335 | 0 | no | 0105 |
| The Rumble Fish | off | 0 | 0 | 0 | 0 | no | 0105 |
| Maximum Speed | off | 0 | 0 | 0 | 0 | no | 0105 |
| Dolphin Blue | off | 1443 | 0 | 0 | 0 | no | 0105 |
| Guilty Gear X ver.1.5 | off | 102 | 0 | 0 | 0 | no | 0105 |
| Fist of the North Star | off | 1309 | 0 | 0 | 0 | no | 0105 |
| Sega Bass Fishing Challenge | on | 0 | 0 | 83501949 | 0 | no | 0105 |
| Sports Shooting USA | off | 0 | 0 | 0 | 0 | no | 0105 |
| Extreme Hunting | on | 0 | 0 | 36633941 | 0 | no | 0105 |
| Ranger Mission | off | 2259239 | 0 | 0 | 0 | no | 0105 |
| KOF NeoWave | on | 0 | 0 | 23055938 | 0 | no | 0105 |
| Block Pong-Pong | off | 0 | 0 | 0 | 0 | no | 0105 |
| Guilty Gear Isuka | off | 0 | 0 | 0 | 0 | no | 0105 |
| Faster Than Speed | off | 21459 | 0 | 0 | 0 | no | 0105 |
| The Rumble Fish 2 | off | 0 | 0 | 0 | 0 | no | 0105 |
| Dirty Pigskin Football | on | 0 | 0 | 24642255 | 0 | no | 0105 |
| Knights of Valour 7 Spirits | off | 1149 | 0 | 0 | 0 | no | 0105 |
| Demolish Fist | off | 0 | 0 | 0 | 0 | no | 0105 |
| Samurai Shodown VI | on | 0 | 0 | 35117353 | 0 | no | 0105 |
| KOF XI | on | 0 | 0 | 30764516 | 0 | no | 0105 |
| Metal Slug 6 | on | 0 | 0 | 7128208 | 0 | no | 0105 |
| Extreme Hunting 2 | on | 0 | 0 | 46312841 | 0 | no | 0105 |
| Sushi Bar | off | 508224 | 0 | 0 | 0 | no | 0105 |
| WaiWai Drive | off | 0 | 0 | 0 | 0 | no | 0105 |
| Sega Clay Challenge | on | 0 | 0 | 34797622 | 0 | no | 0105 |
| Salaryman Kintaro | off | 0 | 0 | 0 | 0 | no | 0105 |
| Animal Basket | off | 3 | 0 | 0 | 0 | no | 0105 |
| Victory Furlong | on | 0 | 0 | 35533358 | 0 | no | 0105 |

## Bus bandwidth (MB/s, p99 frame)

| Game | CPU<->RAM | DMA<->RAM | RAM total | TA input | CPU->VRAM | cart ROM (max) | I-miss/frame p99 | O-miss/frame p99 |
|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 360 | 11 | 360 | 1.4 | 10.3 | 7.4 | 24732 | 180453 |
| The Rumble Fish | 115 | 5 | 116 | 11.1 | 3.4 | 7.4 | 15884 | 43865 |
| Maximum Speed | 137 | 12 | 149 | 24.0 | 0.0 | 7.1 | 30094 | 26550 |
| Dolphin Blue | 131 | 4 | 132 | 50.5 | 1.1 | 7.1 | 18550 | 36164 |
| Guilty Gear X ver.1.5 | 125 | 34 | 159 | 6.9 | 31.5 | 7.3 | 10114 | 33602 |
| Fist of the North Star | 90 | 10 | 98 | 10.8 | 8.1 | 7.4 | 20760 | 19043 |
| Sega Bass Fishing Challenge | 84 | 33 | 89 | 39.6 | 0.0 | 7.4 | 4586 | 26019 |
| Sports Shooting USA | 97 | 12 | 110 | 36.5 | 0.0 | 7.2 | 16302 | 26339 |
| Extreme Hunting | 132 | 3 | 134 | 10.8 | 0.0 | 7.4 | 22015 | 29797 |
| Ranger Mission | 99 | 4 | 101 | 40.5 | 0.0 | 7.4 | 9424 | 29964 |
| KOF NeoWave | 221 | 9 | 222 | 8.8 | 6.6 | 7.4 | 50915 | 73707 |
| Block Pong-Pong | 113 | 11 | 124 | 10.9 | 0.0 | 7.4 | 18653 | 17053 |
| Guilty Gear Isuka | 124 | 18 | 142 | 3.3 | 15.7 | 7.5 | 8396 | 31956 |
| Faster Than Speed | 146 | 43 | 177 | 42.5 | 0.0 | 7.4 | 27185 | 27050 |
| The Rumble Fish 2 | 86 | 3 | 88 | 9.6 | 1.2 | 7.3 | 21324 | 27163 |
| Dirty Pigskin Football | 158 | 6 | 164 | 32.2 | 0.0 | 7.4 | 5060 | 55008 |
| Knights of Valour 7 Spirits | 87 | 24 | 88 | 48.5 | 23.6 | 7.3 | 10684 | 26847 |
| Demolish Fist | 158 | 17 | 172 | 26.5 | 0.0 | 7.2 | 20237 | 41331 |
| Samurai Shodown VI | 221 | 5 | 221 | 15.3 | 2.5 | 7.4 | 87527 | 19444 |
| KOF XI | 99 | 8 | 102 | 2.8 | 1.0 | 7.4 | 17441 | 21938 |
| Metal Slug 6 | 32 | 5 | 36 | 3.6 | 4.6 | 7.4 | 6628 | 7430 |
| Extreme Hunting 2 | 233 | 5 | 238 | 7.7 | 0.0 | 7.4 | 88019 | 18856 |
| Sushi Bar | 23 | 0 | 23 | 2.9 | 0.0 | 6.9 | 7762 | 3616 |
| WaiWai Drive | 26 | 4 | 31 | 0.7 | 3.9 | 7.4 | 1923 | 6830 |
| Sega Clay Challenge | 91 | 2 | 93 | 2.4 | 0.0 | 7.4 | 4948 | 28665 |
| Salaryman Kintaro | 11 | 1 | 12 | 0.6 | 0.0 | 7.4 | 1938 | 2723 |
| Animal Basket | 9 | 1 | 10 | 0.9 | 0.0 | 7.4 | 2023 | 2289 |
| Victory Furlong | 56 | 0 | 56 | 0.6 | 0.0 | 7.4 | 2686 | 13875 |

## PowerVR2 load per frame

| Game | tris p50 | tris p99 | max | opaque/punch/transl. p99 | overdraw p99 | transl. overdraw p99 | tex KB/frame p99 | TA KB/frame p99 | modvol tris max | autosort tris | RTT frames |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 62 | 336 | 386 | 38/0/324 | 3.50 | 2.32 | 2776 | 23.6 | 0 | 100% | 0 |
| The Rumble Fish | 1000 | 3802 | 4213 | 2814/0/990 | 3.92 | 3.85 | 1247 | 180.9 | 0 | 100% | 0 |
| Maximum Speed | 1523 | 5306 | 5490 | 2910/0/2447 | 4.20 | 2.14 | 2916 | 389.4 | 672 | 100% | 113 |
| Dolphin Blue | 13334 | 17874 | 17923 | 17276/0/603 | 8.47 | 4.30 | 1326 | 821.1 | 28 | 100% | 0 |
| Guilty Gear X ver.1.5 | 380 | 1436 | 1462 | 1326/0/1098 | 4.13 | 3.14 | 1205 | 112.4 | 0 | 100% | 0 |
| Fist of the North Star | 692 | 3910 | 189178 | 184/0/3910 | 6.77 | 6.10 | 1402 | 177.7 | 0 | 100% | 0 |
| Sega Bass Fishing Challenge | 6832 | 10238 | 14456 | 8041/0/5430 | 5.40 | 4.81 | 2728 | 644.7 | 0 | 100% | 0 |
| Sports Shooting USA | 2606 | 13722 | 13724 | 9054/0/4668 | 6.19 | 2.01 | 969 | 593.9 | 2968 | 100% | 0 |
| Extreme Hunting | 609 | 10119 | 10119 | 7465/0/4417 | 7.01 | 4.15 | 1718 | 826.0 | 896 | 100% | 0 |
| Ranger Mission | 52 | 12301 | 12512 | 11564/0/1468 | 5.47 | 3.11 | 2240 | 658.9 | 0 | 100% | 0 |
| KOF NeoWave | 300 | 1850 | 2610 | 126/0/1826 | 7.17 | 6.17 | 1280 | 144.8 | 0 | 100% | 0 |
| Block Pong-Pong | 1182 | 2242 | 2244 | 80/0/2242 | 2.52 | 2.52 | 2175 | 177.1 | 0 | 100% | 0 |
| Guilty Gear Isuka | 302 | 670 | 1524 | 124/0/570 | 3.35 | 2.89 | 1147 | 45.7 | 0 | 100% | 0 |
| Faster Than Speed | 5759 | 10324 | 11711 | 7985/0/2903 | 7.02 | 3.47 | 1773 | 692.5 | 162 | 100% | 0 |
| The Rumble Fish 2 | 2951 | 3070 | 3159 | 2483/0/592 | 3.37 | 2.15 | 1100 | 154.2 | 0 | 100% | 0 |
| Dirty Pigskin Football | 144 | 14602 | 14811 | 12482/0/2247 | 4.07 | 2.15 | 4479 | 785.6 | 0 | 0 | 0 |
| Knights of Valour 7 Spirits | 1041 | 17567 | 17614 | 17261/0/2334 | 3.25 | 2.83 | 2991 | 1096.4 | 0 | 100% | 0 |
| Demolish Fist | 7278 | 11614 | 11650 | 4099/0/9745 | 5.57 | 4.72 | 2028 | 546.3 | 0 | 100% | 169 |
| Samurai Shodown VI | 642 | 3282 | 3342 | 698/0/2612 | 3.54 | 2.10 | 3174 | 249.4 | 0 | 100% | 0 |
| KOF XI | 368 | 618 | 1236 | 4/0/614 | 4.22 | 4.22 | 3828 | 45.0 | 0 | 100% | 0 |
| Metal Slug 6 | 222 | 760 | 2608 | 0/0/760 | 2.94 | 2.94 | 688 | 59.5 | 0 | 100% | 0 |
| Extreme Hunting 2 | 1694 | 3303 | 3557 | 1649/0/2188 | 4.22 | 2.59 | 849 | 165.4 | 384 | 100% | 0 |
| Sushi Bar | 498 | 596 | 602 | 22/0/574 | 3.07 | 2.67 | 2560 | 46.7 | 0 | 100% | 0 |
| WaiWai Drive | 58 | 152 | 152 | 0/0/152 | 2.53 | 2.53 | 2784 | 12.0 | 0 | 100% | 0 |
| Sega Clay Challenge | 310 | 3938 | 4070 | 2979/0/957 | 6.12 | 5.12 | 2492 | 332.5 | 0 | 100% | 0 |
| Salaryman Kintaro | 54 | 126 | 136 | 126/0/124 | 1.19 | 1.00 | 2340 | 9.9 | 0 | 100% | 0 |
| Animal Basket | 52 | 186 | 186 | 4/0/186 | 2.04 | 2.04 | 5634 | 14.7 | 0 | 100% | 0 |
| Victory Furlong | 62 | 126 | 130 | 126/0/32 | 2.69 | 1.76 | 734 | 10.2 | 0 | 100% | 0 |

## PowerVR2 features (share of triangles)

| Game | textured | formats | VQ | mipmap | non-twiddled | filtering | fog | offset col | two-vol | shadow |
|---|---|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 82% | PAL4 46%, 1555 34%, PAL8 20%, 4444 <1% | 0 | 0 | 5% | bilinear 52%, point 48% | 0 | 76% | 0 | 0 |
| The Rumble Fish | 95% | 565 77%, PAL4 9%, 1555 8%, 4444 5% | 88% | 81% | <1% | bilinear 88%, point 12% | 1% | 2% | 0 | 0 |
| Maximum Speed | 67% | 565 49%, 4444 47%, 1555 3%, PAL8 1% | 39% | 29% | 21% | bilinear 64%, point 36% | 22% | 8% | 0 | 11% |
| Dolphin Blue | 95% | 565 99%, 4444 1%, 1555 <1%, PAL8 <1% | 100% | 5% | 0 | bilinear 99%, point 1% | 100% | 37% | 0 | 45% |
| Guilty Gear X ver.1.5 | 66% | 1555 40%, PAL8 37%, 565 14%, PAL4 10% | 54% | 0 | 0 | point 100% | 1% | <1% | 0 | 0 |
| Fist of the North Star | 69% | PAL4 37%, PAL8 33%, 4444 30%, 1555 <1% | 30% | 0 | 0 | point 95%, bilinear 5% | 0 | 1% | 0 | 0 |
| Sega Bass Fishing Challenge | 98% | 565 47%, 1555 46%, 4444 7% | 92% | 3% | 0 | bilinear 100%, point <1% | 78% | 97% | 0 | 0 |
| Sports Shooting USA | 96% | 565 74%, 4444 26%, PAL8 <1%, 1555 <1% | 27% | 99% | 0 | bilinear 100%, point <1% | 16% | <1% | 0 | 15% |
| Extreme Hunting | 98% | 565 82%, 4444 14%, 1555 2%, PAL4 <1% | 97% | 69% | 0 | bilinear 100%, point <1% | 58% | 30% | 0 | 21% |
| Ranger Mission | 97% | 565 94%, 4444 5%, PAL8 1% | 98% | 98% | 0 | bilinear 100%, point <1% | 90% | 0 | 0 | 0 |
| KOF NeoWave | 99% | PAL4 50%, 1555 40%, 565 7%, PAL8 3% | 30% | 0 | 3% | point 100% | 2% | 3% | 0 | 0 |
| Block Pong-Pong | 78% | 565 98%, 4444 2%, PAL8 1%, 1555 <1% | 1% | 97% | 0 | bilinear 100% | <1% | 76% | 0 | 0 |
| Guilty Gear Isuka | 88% | PAL4 48%, 1555 38%, 565 11%, PAL8 3% | 49% | 0 | 0 | point 100% | 2% | 14% | 0 | 0 |
| Faster Than Speed | 86% | 565 88%, 4444 7%, 1555 4%, PAL8 <1% | 97% | 4% | 0 | bilinear 95%, point 5% | 88% | 9% | 0 | 41% |
| The Rumble Fish 2 | 98% | 565 83%, PAL4 7%, 1555 6%, 4444 3% | 78% | 76% | 2% | bilinear 80%, point 20% | <1% | 2% | 0 | 0 |
| Dirty Pigskin Football | 91% | 565 94%, 4444 6% | 3% | 96% | <1% | bilinear 100% | 96% | 88% | 0 | 0 |
| Knights of Valour 7 Spirits | 100% | 565 93%, 4444 6%, PAL8 1%, 1555 <1% | 73% | 97% | <1% | bilinear 96%, point 4% | 37% | 12% | 0 | 0 |
| Demolish Fist | 99% | 565 51%, 1555 40%, 4444 9%, PAL8 <1% | 99% | 64% | <1% | bilinear 100%, point <1% | 1% | 3% | 0 | 0 |
| Samurai Shodown VI | 99% | PAL4 73%, PAL8 26%, 1555 1%, 565 <1% | 1% | 0 | 0 | point 51%, bilinear 49% | 0 | 70% | 0 | 0 |
| KOF XI | 65% | 1555 56%, PAL4 20%, 4444 13%, PAL8 12% | 0 | 0 | <1% | point 83%, bilinear 17% | 0 | 30% | 0 | 0 |
| Metal Slug 6 | 99% | 1555 65%, PAL4 26%, 565 6%, 4444 4% | 74% | 0 | 0 | point 100% | 2% | 0 | 0 | 0 |
| Extreme Hunting 2 | 49% | 565 67%, 4444 29%, PAL4 3%, 1555 1% | 96% | 67% | <1% | bilinear 99%, point 1% | 5% | 30% | 0 | 3% |
| Sushi Bar | 98% | PAL8 50%, PAL4 49%, 4444 1% | 1% | 0 | 0 | point 100% | 98% | 0 | 0 | 0 |
| WaiWai Drive | 99% | 4444 66%, 565 20%, PAL8 12%, 1555 1% | 0 | 0 | <1% | point 56%, bilinear 44% | 11% | 0 | 0 | 0 |
| Sega Clay Challenge | 86% | 1555 52%, 565 33%, 4444 15% | 66% | 0 | 0 | bilinear 100%, point <1% | 0 | 42% | 0 | 0 |
| Salaryman Kintaro | 99% | 4444 64%, 1555 26%, PAL8 9%, 565 <1% | 64% | 0 | 0 | bilinear 100% | 6% | 0 | 0 | 0 |
| Animal Basket | 99% | 4444 60%, 565 24%, PAL8 11%, 1555 5% | 0 | 0 | 0 | point 81%, bilinear 19% | 11% | 0 | 0 | 0 |
| Victory Furlong | 97% | 565 52%, 4444 36%, PAL8 13% | 65% | 0 | 14% | bilinear 78%, point 22% | 8% | 0 | 0 | 0 |

429

This section comes from a third run with the same length and input script as the first (6000 vblanks, script from 2400).
same-method
## AICA sound

Channels = voices playing, sampled at every 44.1 kHz output sample. Format, filter, LFO and DSP-send columns are shares of all playing channel-samples. Pitch max = the largest number of wave samples one channel advances per output sample. Wave and ADPCM columns = wave-memory samples fetched and ADPCM nibbles decoded per output sample, summed over channels. DSP columns = the program in MPRO: non-zero steps of 128, and steps that read or write the delay-line memory.

| Game | ARM7 on | ch mean | ch p99 | ch max | PCM16 | PCM8 | ADPCM | ADPCM stream | LPF | pitch LFO | amp LFO | DSP send | pitch max | wave/sample mean | max | ADPCM/sample max | DSP on | DSP steps | mem rd | mem wr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 100% | 2.0 | 6.5 | 9 | 62% | 0 | 38% | 0 | 0 | 0 | 0 | 3% | 1.00 | 1.1 | 4.8 | 3.7 | 100% | 84 | 23 | 10 |
| Sega Bass Fishing Challenge | 100% | 2.0 | 5.0 | 10 | 0 | 0 | 63% | 37% | 0 | 0 | 0 | 0 | 1.00 | 1.4 | 5.5 | 5.5 | 0 | 0 | 0 | 0 |
| Dolphin Blue | 100% | 23.3 | 51.0 | 52 | 13% | 12% | 75% | <1% | 0 | 0 | 0 | 93% | 2.42 | 11.0 | 30.1 | 30.1 | 61% | 76 | 21 | 9 |
| Fist of the North Star | 100% | 2.6 | 19.0 | 20 | <1% | 50% | 0 | 50% | 0 | 0 | 0 | 0 | 0.50 | 0.9 | 5.2 | 1.0 | 0 | 0 | 0 | 0 |
| Ranger Mission | 100% | 5.1 | 12.0 | 13 | 0 | 0 | 63% | 37% | 0 | 0 | 0 | 63% | 1.00 | 3.1 | 9.7 | 9.7 | 0 | 0 | 0 | 0 |
| Guilty Gear X ver.1.5 | 100% | 2.3 | 8.0 | 11 | <1% | 1% | 61% | 38% | 0 | 0 | 0 | 0 | 0.36 | 0.8 | 4.0 | 4.0 | 0 | 0 | 0 | 0 |
| Sports Shooting USA | 100% | 3.7 | 11.5 | 19 | <1% | 0 | 100% | 0 | 77% | 0 | 0 | 100% | 2.83 | 2.9 | 15.5 | 15.5 | 100% | 84 | 23 | 10 |
| Faster Than Speed | 100% | 13.9 | 27.0 | 32 | <1% | 0 | 87% | 13% | 87% | 0 | 0 | 80% | 3.98 | 12.9 | 33.5 | 33.5 | 0 | 0 | 0 | 0 |
| The Rumble Fish | 100% | 10.4 | 38.0 | 54 | 19% | 0 | 81% | 0 | 0 | 1% | 0 | 69% | 2.00 | 9.3 | 35.8 | 33.0 | 100% | 84 | 23 | 10 |
| Block Pong-Pong | 100% | 1.7 | 4.0 | 4 | 60% | 0 | 40% | 0 | 0 | 0 | 0 | 0 | 1.00 | 1.3 | 2.5 | 1.5 | 0 | 0 | 0 | 0 |
| Maximum Speed | 100% | 3.1 | 11.4 | 13 | <1% | 0 | 100% | 0 | 62% | 11% | 0 | 100% | 1.00 | 2.0 | 10.5 | 10.5 | 100% | 84 | 23 | 10 |
| KOF NeoWave | 94% | 1.6 | 6.0 | 6 | <1% | 0 | 62% | 38% | 0 | 0 | 0 | 0 | 0.50 | 0.7 | 2.3 | 2.3 | 0 | 0 | 0 | 0 |
| Dirty Pigskin Football | 100% | 3.0 | 10.0 | 11 | <1% | 44% | 48% | 8% | 0 | 0 | 0 | 0 | 0.50 | 1.4 | 5.0 | 3.5 | 0 | 0 | 0 | 0 |
| Guilty Gear Isuka | 100% | 2.6 | 9.0 | 12 | <1% | 0 | 77% | 23% | 0 | 0 | 0 | 0 | 0.50 | 0.7 | 2.6 | 2.6 | 0 | 0 | 0 | 0 |
| The Rumble Fish 2 | 100% | 9.3 | 32.0 | 37 | 31% | 0 | 69% | 0 | 0 | 1% | 0 | 61% | 1.59 | 9.3 | 36.3 | 31.2 | 100% | 84 | 23 | 10 |
| Knights of Valour 7 Spirits | 100% | 23.8 | 42.2 | 51 | 1% | 0 | 99% | 0 | 1% | 0 | 0 | 0 | 2.12 | 12.2 | 28.2 | 28.2 | 0 | 0 | 0 | 0 |
| Extreme Hunting | 100% | 1.6 | 8.0 | 9 | <1% | 27% | 73% | 0 | 0 | 0 | 0 | 0 | 0.51 | 0.7 | 3.3 | 3.3 | 0 | 0 | 0 | 0 |
| Demolish Fist | 100% | 12.1 | 25.0 | 26 | 1% | 0 | 99% | 0 | 54% | 0 | 0 | 40% | 2.38 | 8.4 | 21.6 | 21.6 | 100% | 108 | 27 | 11 |
| Samurai Shodown VI | 100% | 2.0 | 9.0 | 9 | <1% | 53% | 0 | 47% | 0 | 0 | 0 | 0 | 0.50 | 0.7 | 2.5 | 1.0 | 0 | 0 | 0 | 0 |
| KOF XI | 100% | 2.4 | 7.0 | 8 | 51% | 0 | 49% | 0 | 0 | 0 | 0 | 4% | 1.00 | 1.2 | 4.2 | 2.9 | 100% | 84 | 23 | 10 |
| Extreme Hunting 2 | 100% | 1.2 | 4.6 | 6 | 0 | 66% | 34% | 0 | 0 | 0 | 0 | 0 | 0.51 | 0.6 | 2.5 | 1.4 | 0 | 0 | 0 | 0 |
| Metal Slug 6 | 100% | 2.0 | 7.0 | 8 | 79% | 0 | 21% | 0 | 0 | 0 | 0 | 13% | 3.00 | 1.4 | 10.7 | 1.5 | 100% | 24 | 4 | 1 |
| Sushi Bar | 100% | 8.5 | 24.0 | 27 | 47% | <1% | 52% | 1% | 1% | 0 | 0 | 48% | 2.24 | 7.7 | 26.9 | 13.5 | 100% | 76 | 21 | 9 |
| WaiWai Drive | 100% | 2.6 | 6.0 | 7 | 36% | 0 | 64% | 0 | 0 | 0 | 0 | 0 | 0.72 | 1.5 | 4.7 | 4.1 | 0 | 0 | 0 | 0 |
| Sega Clay Challenge | 100% | 1.7 | 7.0 | 8 | 0 | 0 | 51% | 49% | 0 | 0 | 0 | 0 | 1.02 | 1.3 | 4.5 | 4.5 | 0 | 0 | 0 | 0 |
| Salaryman Kintaro | 100% | 0.0 | 1.0 | 1 | 0 | 0 | 100% | 0 | 0 | 0 | 0 | 100% | 0.50 | 0.0 | 0.5 | 0.5 | 0 | 0 | 0 | 0 |
| Animal Basket | 100% | 2.6 | 6.0 | 6 | 37% | 1% | 62% | 0 | 0 | 0 | 0 | 0 | 0.50 | 1.0 | 2.4 | 2.1 | 0 | 0 | 0 | 0 |
| Victory Furlong | 100% | 0.0 | 1.0 | 1 | 0 | 0 | 100% | 0 | 0 | 0 | 0 | 100% | 0.50 | 0.0 | 0.5 | 0.5 | 100% | 76 | 21 | 9 |

## PowerVR2 tile model (per modelled render, p99 unless noted)

This section comes from a second, shorter run (5400 vblanks, input script from vblank 2100, tile model on every fourth render); the other tables are from the first run (6000 vblanks, script from 2400).

ISP and TSP columns are the share of one 60 Hz frame at 100 MHz (1.67M clocks): ISP = 4 clocks per polygon-tile instance plus one clock per 32-pixel tile row, with the translucent list repeated once per peel pass ("one pass" shows it without the repeats); TSP = one clock per shaded pixel. A 30 fps game has twice the budget. Peel passes of a tile = its deepest stack of visible translucent fragments. Texture columns are MB of VRAM read per render: without a cache, and with caches of 32-byte lines (2 KB, 8 KB, 32 KB, 128 KB direct-mapped, 128 KB 4-way).

| Game | renders | ISP peel p50 | ISP peel p99 | ISP one pass p99 | TSP p50 | TSP p99 | ISP+TSP p99 | peel passes: tile mean p99 | deepest p99 | texels M | tex MB no cache | 2 KB | 8 KB | 32 KB | 128 KB | 128 KB 4-way |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 1046 | 3% | 14% | 5% | 36% | 64% | 78% | 2.9 | 9 | 1.2 | 1.7 | 2.5 | 1.3 | 1.2 | 1.2 | 1.2 |
| Guilty Gear X ver.1.5 | 1152 | 7% | 16% | 6% | 36% | 76% | 91% | 3.3 | 11 | 1.0 | 4.7 | 2.4 | 0.9 | 0.8 | 0.8 | 0.8 |
| Dolphin Blue | 1190 | 21% | 76% | 33% | 27% | 68% | 144% | 4.1 | 23 | 2.6 | 17.0 | 3.6 | 1.8 | 0.9 | 0.8 | 0.7 |
| Fist of the North Star | 890 | 14% | 112% | 13% | 50% | 145% | 257% | 7.9 | 14 | 4.4 | 14.9 | 5.7 | 1.5 | 1.4 | 1.2 | 1.1 |
| The Rumble Fish | 1123 | 16% | 31% | 12% | 41% | 86% | 115% | 4.5 | 14 | 3.1 | 20.7 | 7.7 | 1.5 | 0.9 | 0.7 | 0.7 |
| Ranger Mission | 1163 | 24% | 39% | 30% | 40% | 73% | 91% | 3.6 | 10 | 3.6 | 26.9 | 4.8 | 1.8 | 1.7 | 1.2 | 1.1 |
| Sega Bass Fishing Challenge | 686 | 30% | 122% | 32% | 58% | 99% | 204% | 5.8 | 35 | 5.6 | 45.1 | 12.9 | 4.3 | 1.6 | 1.4 | 1.3 |
| Maximum Speed | 1139 | 5% | 44% | 15% | 30% | 57% | 102% | 3.2 | 18 | 2.6 | 21.3 | 6.5 | 1.0 | 0.7 | 0.7 | 0.7 |
| Sports Shooting USA | 1156 | 8% | 18% | 12% | 25% | 54% | 72% | 2.5 | 7 | 2.5 | 16.4 | 12.2 | 0.7 | 0.7 | 0.7 | 0.7 |
| Guilty Gear Isuka | 1176 | 7% | 15% | 7% | 39% | 63% | 77% | 2.8 | 10 | 0.9 | 4.5 | 2.0 | 0.8 | 0.6 | 0.5 | 0.5 |
| Block Pong-Pong | 1186 | 25% | 37% | 8% | 49% | 65% | 100% | 3.5 | 11 | 3.1 | 6.5 | 2.3 | 1.7 | 1.5 | 1.3 | 1.2 |
| KOF NeoWave | 1004 | 16% | 76% | 11% | 64% | 134% | 210% | 7.2 | 12 | 2.2 | 17.4 | 3.5 | 1.7 | 0.9 | 0.7 | 0.6 |
| Faster Than Speed | 581 | 30% | 59% | 28% | 53% | 74% | 125% | 4.5 | 26 | 4.4 | 39.7 | 10.7 | 4.1 | 1.3 | 0.8 | 0.6 |
| The Rumble Fish 2 | 1145 | 16% | 34% | 13% | 34% | 57% | 80% | 3.1 | 16 | 2.3 | 18.6 | 5.5 | 1.4 | 0.7 | 0.4 | 0.4 |
| Dirty Pigskin Football | 848 | 2% | 18% | 18% | 38% | 58% | 69% | 1.0 | 1 | 2.9 | 11.0 | 2.9 | 1.8 | 1.2 | 1.1 | 1.1 |
| Knights of Valour 7 Spirits | 991 | 6% | 22% | 10% | 26% | 71% | 84% | 3.2 | 19 | 2.5 | 13.7 | 5.0 | 1.5 | 1.4 | 1.4 | 1.4 |
| Extreme Hunting | 965 | 4% | 65% | 37% | 43% | 84% | 141% | 5.0 | 14 | 5.6 | 50.1 | 17.5 | 2.8 | 0.8 | 0.6 | 0.6 |
| Demolish Fist | 577 | 81% | 109% | 18% | 69% | 92% | 191% | 5.9 | 26 | 5.2 | 46.7 | 23.0 | 4.1 | 1.7 | 1.2 | 1.2 |
| Samurai Shodown VI | 1049 | 13% | 23% | 9% | 38% | 57% | 71% | 3.0 | 9 | 1.6 | 13.3 | 2.7 | 1.2 | 1.0 | 0.9 | 0.9 |
| KOF XI | 1133 | 21% | 38% | 7% | 72% | 96% | 134% | 5.5 | 13 | 1.1 | 2.1 | 2.6 | 2.0 | 2.0 | 1.7 | 1.7 |
| Extreme Hunting 2 | 1108 | 7% | 39% | 11% | 44% | 67% | 109% | 3.3 | 8 | 3.7 | 33.1 | 7.5 | 1.5 | 0.8 | 0.8 | 0.8 |
| Metal Slug 6 | 725 | 13% | 32% | 6% | 62% | 72% | 105% | 3.7 | 11 | 0.9 | 8.0 | 2.3 | 1.0 | 0.4 | 0.3 | 0.3 |
| Sushi Bar | 1149 | 14% | 22% | 6% | 41% | 66% | 80% | 3.2 | 16 | 0.8 | 0.8 | 0.9 | 0.7 | 0.7 | 0.6 | 0.6 |
| WaiWai Drive | 1174 | 5% | 14% | 4% | 47% | 65% | 79% | 3.0 | 11 | 1.3 | 2.7 | 1.6 | 1.2 | 1.2 | 1.1 | 1.1 |
| Sega Clay Challenge | 696 | 14% | 57% | 9% | 64% | 119% | 174% | 6.4 | 19 | 7.9 | 40.7 | 7.4 | 2.9 | 2.0 | 1.4 | 1.3 |
| Salaryman Kintaro | 1192 | 2% | 4% | 2% | 21% | 22% | 26% | 0.4 | 11 | 1.5 | 3.1 | 1.5 | 0.8 | 0.7 | 0.7 | 0.7 |
| Animal Basket | 1177 | 6% | 8% | 3% | 35% | 52% | 60% | 2.1 | 11 | 0.8 | 1.7 | 1.8 | 1.1 | 1.1 | 1.1 | 1.1 |
| Victory Furlong | 1193 | 6% | 6% | 4% | 38% | 38% | 43% | 1.4 | 3 | 1.8 | 10.3 | 2.8 | 0.8 | 0.7 | 0.6 | 0.6 |

## Attract vs. play (p99 per game frame)

| Game | attract frames | attract MIPS | attract est. MHz | attract tris | play frames | play MIPS | play est. MHz | play tris |
|---|---|---|---|---|---|---|---|---|
| NeoGeo Battle Coliseum | 961 | 107 | 126 | 28 | 3033 | 172 | 392 | 336 |
| The Rumble Fish | 1449 | 139 | 188 | 664 | 2966 | 125 | 189 | 3802 |
| Maximum Speed | 1500 | 9 | 12 | 790 | 3079 | 114 | 185 | 5310 |
| Dolphin Blue | 1500 | 113 | 181 | 8611 | 3256 | 105 | 169 | 17887 |
| Guilty Gear X ver.1.5 | 1471 | 148 | 190 | 68 | 3110 | 119 | 174 | 1440 |
| Fist of the North Star | 1077 | 98 | 120 | 552 | 2634 | 132 | 180 | 3942 |
| Sega Bass Fishing Challenge | 733 | 75 | 104 | 12239 | 2057 | 140 | 176 | 8088 |
| Sports Shooting USA | 1468 | 121 | 166 | 13724 | 3150 | 89 | 128 | 5113 |
| Extreme Hunting | 1448 | 98 | 159 | 3385 | 2369 | 72 | 115 | 10119 |
| Ranger Mission | 1438 | 82 | 119 | 6965 | 3089 | 105 | 155 | 12450 |
| KOF NeoWave | 704 | 6 | 9 | 130 | 3103 | 63 | 145 | 2170 |
| Block Pong-Pong | 1388 | 97 | 142 | 2236 | 3215 | 97 | 142 | 2242 |
| Guilty Gear Isuka | 1470 | 54 | 78 | 108 | 3191 | 96 | 144 | 758 |
| Faster Than Speed | 748 | 103 | 149 | 10980 | 1569 | 81 | 118 | 7506 |
| The Rumble Fish 2 | 1446 | 64 | 105 | 1086 | 3059 | 91 | 136 | 3083 |
| Dirty Pigskin Football | 1500 | 6 | 10 | 74 | 1883 | 70 | 133 | 14742 |
| Knights of Valour 7 Spirits | 863 | 93 | 122 | 17586 | 3183 | 74 | 112 | 1352 |
| Demolish Fist | 721 | 72 | 100 | 11632 | 1558 | 71 | 108 | 8266 |
| Samurai Shodown VI | 1301 | 9 | 16 | 12 | 2659 | 70 | 91 | 3282 |
| KOF XI | 1500 | 10 | 15 | 368 | 3025 | 59 | 86 | 620 |
| Metal Slug 6 | 1009 | 11 | 16 | 64 | 1886 | 47 | 66 | 2120 |
| Extreme Hunting 2 | 1304 | 40 | 62 | 3304 | 3213 | 37 | 59 | 3248 |
| Sushi Bar | 1449 | 34 | 51 | 488 | 3145 | 44 | 63 | 598 |
| WaiWai Drive | 1500 | 11 | 15 | 14 | 3144 | 47 | 61 | 152 |
| Sega Clay Challenge | 1115 | 30 | 43 | 4068 | 2260 | 34 | 50 | 504 |
| Salaryman Kintaro | 1357 | 31 | 41 | 130 | 3231 | 29 | 38 | 114 |
| Animal Basket | 1500 | 11 | 15 | 14 | 3186 | 26 | 35 | 186 |
| Victory Furlong | 1410 | 24 | 32 | 130 | 3281 | 5 | 10 | 68 |
