#!/usr/bin/env python3
"""mkgame.py <MAME ROM dir> <game> <out.aw>: a game image for the Atomiswave core, made from your own MAME 0.289 ROM
sets (<game>.zip and awbios.zip, merged or split).

The image is the DDR3 contents from byte 0x24000000 that the game's .mra loads (mkmra.py); the simulators load it (the
core's OSD "Load game" for it was taken out on 2026-11-29):
  0x00000  header: "AWG1", the cartridge's key, the cartridge region's size, 0, the game's name (32 bytes)
  0x20000  the BIOS (128 KB, Sammy bios0.ic23) as the file holds it, which is how the SH-4 reads it
  0x40000  the cartridge region as MAME's driver builds it (dc_atomiswave.cpp: every part at its offset, in order, the
           rest filled with 0xFF or 0x00 as the driver says)
Every part's CRC is checked. The image holds the game: keep it with your ROMs, do not share it.
"""
import struct
import sys
import zipfile
import zlib
import os

# dc_atomiswave.cpp (MAME 0.289): region size, fill byte, key, parts (name, offset, size, crc)
GAMES = {
    'anmlbskt': (0x4000000, 0xFF, 0x45, [
        ('vm2001f01.u3', 0x0000000, 0x800000, 0x4fb33380), ('vm2001f01.u4', 0x1000000, 0x800000, 0x7cb2e7c3),
        ('vm2001f01.u2', 0x1800000, 0x800000, 0x386070a1), ('vm2001f01.u15', 0x2000000, 0x800000, 0x2bb1be28)]),
    'basschal': (0x8000000, 0x00, 0x2A, [
        ('vera.u3', 0x0000000, 0x1000000, 0x8cbec9d7), ('vera.u1', 0x1000000, 0x1000000, 0xcfef27e5),
        ('vera.u4', 0x2000000, 0x1000000, 0xbd1f13aa), ('vera.u2', 0x3000000, 0x1000000, 0x0a463c37),
        ('vera.u15', 0x4000000, 0x1000000, 0xe588afd1), ('vera.u17', 0x5000000, 0x1000000, 0xd78389a4),
        ('vera.u14', 0x6000000, 0x1000000, 0x35df044f), ('vera.u16', 0x7000000, 0x1000000, 0x3590072d)]),
    'blokpong': (0x4000000, 0xFF, 0x45, [
        ('u3', 0x0000000, 0x1000000, 0xdebaf8bd), ('u1', 0x1000000, 0x1000000, 0xca097a3f),
        ('u4', 0x2000000, 0x1000000, 0xd235dd29)]),
    'claychal': (0x8000100, 0x00, 0x2A, [
        ('608-2161.u3', 0x0000000, 0x1000100, 0x5bb65194), ('608-2161.u1', 0x1000000, 0x1000100, 0x526fc1af),
        ('608-2161.u4', 0x2000000, 0x1000100, 0x55f4e762), ('608-2161.u2', 0x3000000, 0x1000100, 0xc40dae68),
        ('608-2161.u15', 0x4000000, 0x1000100, 0xb82dcb0a), ('608-2161.u17', 0x5000000, 0x1000100, 0x2f973eb4),
        ('608-2161.u14', 0x6000000, 0x1000100, 0x2e7d966f), ('608-2161.u16', 0x7000000, 0x1000100, 0x14f8ca87)]),
    'demofist': (0x8000000, 0x00, 0x90, [
        ('ax0601p01.ic18', 0x0000000, 0x0800000, 0x0efb38ad), ('ax0601m01.ic11', 0x1000000, 0x1000000, 0x12fda2c7),
        ('ax0602m01.ic12', 0x2000000, 0x1000000, 0xaea61fdf), ('ax0603m01.ic13', 0x3000000, 0x1000000, 0xd5879d35),
        ('ax0604m01.ic14', 0x4000000, 0x1000000, 0xa7b09048), ('ax0605m01.ic15', 0x5000000, 0x1000000, 0x18d8437e),
        ('ax0606m01.ic16', 0x6000000, 0x1000000, 0x42c81617), ('ax0607m01.ic17', 0x7000000, 0x1000000, 0x96e5aa84)]),
    'dirtypig': (0x8000000, 0x00, 0x2A, [
        ('695-0014.u3', 0x0000000, 0x1000000, 0x9fdd7d07), ('695-0014.u1', 0x1000000, 0x1000000, 0xa91d2fcb),
        ('695-0014.u4', 0x2000000, 0x1000000, 0x3342f237), ('695-0014.u2', 0x3000000, 0x1000000, 0x4d82152f),
        ('695-0014.u15', 0x4000000, 0x1000000, 0xd239a549), ('695-0014.u17', 0x5000000, 0x1000000, 0x16bb5992),
        ('695-0014.u14', 0x6000000, 0x1000000, 0x55470242), ('695-0014.u16', 0x7000000, 0x1000000, 0x730180a4)]),
    'dolphin': (0x8000000, 0x00, 0x40, [
        ('ax0401p01.ic18', 0x0000000, 0x0800000, 0x195d6328), ('ax0401m01.ic11', 0x1000000, 0x1000000, 0x5e5dca57),
        ('ax0402m01.ic12', 0x2000000, 0x1000000, 0x77dd4771), ('ax0403m01.ic13', 0x3000000, 0x1000000, 0x911d0674),
        ('ax0404m01.ic14', 0x4000000, 0x1000000, 0xf82a4ca3), ('ax0405m01.ic15', 0x5000000, 0x1000000, 0xb88298d7)]),
    'fotns': (0x8000000, 0x00, 0xC2, [
        ('ax1901p01.ic18', 0x0000000, 0x0800000, 0xa06998b0), ('ax1901m01.ic11', 0x1000000, 0x1000000, 0xff5a1642),
        ('ax1902m01.ic12', 0x2000000, 0x1000000, 0xd9aae8a9), ('ax1903m01.ic13', 0x3000000, 0x1000000, 0x1711b23d),
        ('ax1904m01.ic14', 0x4000000, 0x1000000, 0x443bfb26), ('ax1905m01.ic15', 0x5000000, 0x1000000, 0xeb1cada0),
        ('ax1906m01.ic16', 0x6000000, 0x1000000, 0xfe6da168), ('ax1907m01.ic17', 0x7000000, 0x1000000, 0x9d3a0520)]),
    'ftspeed': (0x9000000, 0x00, 0x6B, [
        ('ax1701p01.ic18', 0x0000000, 0x0800000, 0x480cade7), ('ax1701m01.ic11', 0x1000000, 0x1000000, 0x7dcdc784),
        ('ax1702m01.ic12', 0x2000000, 0x1000000, 0x06c9bf85), ('ax1703m01.ic13', 0x3000000, 0x1000000, 0x8f8e0224),
        ('ax1704m01.ic14', 0x4000000, 0x1000000, 0xfbb4bb16), ('ax1705m01.ic15', 0x5000000, 0x1000000, 0x996f68e1),
        ('ax1706m01.ic16', 0x6000000, 0x1000000, 0x804b2eb2)]),
    'ggisuka': (0x9000000, 0x00, 0xED, [
        ('ax1201p01.ic18', 0x0000000, 0x0800000, 0x0a78d52c), ('ax1201m01.ic10', 0x0800000, 0x1000000, 0xdf96ce30),
        ('ax1202m01.ic11', 0x1000000, 0x1000000, 0xdfc6fd67), ('ax1203m01.ic12', 0x2000000, 0x1000000, 0xbf623df9),
        ('ax1204m01.ic13', 0x3000000, 0x1000000, 0xc80c3930), ('ax1205m01.ic14', 0x4000000, 0x1000000, 0xe99a269d),
        ('ax1206m01.ic15', 0x5000000, 0x1000000, 0x807ab795), ('ax1207m01.ic16', 0x6000000, 0x1000000, 0x6636d1b8),
        ('ax1208m01.ic17', 0x7000000, 0x1000000, 0x38bda476)]),
    'ggx15': (0x8000000, 0x00, 0xC9, [
        ('ax0801p01.ic18', 0x0000000, 0x0800000, 0xd920c6bb), ('ax0801m01.ic11', 0x1000000, 0x1000000, 0x61879b2d),
        ('ax0802m01.ic12', 0x2000000, 0x1000000, 0xc0ff124d), ('ax0803m01.ic13', 0x3000000, 0x1000000, 0x4400c89a),
        ('ax0804m01.ic14', 0x4000000, 0x1000000, 0x70f58ab4), ('ax0805m01.ic15', 0x5000000, 0x1000000, 0x72740e45),
        ('ax0806m01.ic16', 0x6000000, 0x1000000, 0x3bf8ecba), ('ax0807m01.ic17', 0x7000000, 0x1000000, 0xe397dd79)]),
    'kofnw': (0x8000000, 0x00, 0x99, [
        ('ax2201en_p01.ic18', 0x0000000, 0x0800000, 0x27aab918), ('ax2201m01.ic11', 0x1000000, 0x1000000, 0x22ea665b),
        ('ax2202m01.ic12', 0x2000000, 0x1000000, 0x7fad1bea), ('ax2203m01.ic13', 0x3000000, 0x1000000, 0x78986ca4),
        ('ax2204m01.ic14', 0x4000000, 0x1000000, 0x6ffbeb04), ('ax2205m01.ic15', 0x5000000, 0x1000000, 0x2851b791),
        ('ax2206m01.ic16', 0x6000000, 0x1000000, 0xe53eb965)]),
    'kofxi': (0x14000000, 0xFF, 0xD3, [
        ('ax3201p01.fmem1', 0x00000000, 0x0800000, 0x6dbdd71b), ('ax3201m01.mrom1', 0x02000000, 0x2000000, 0x7f9d6af9),
        ('ax3202m01.mrom2', 0x04000000, 0x2000000, 0x1ae40afa), ('ax3203m01.mrom3', 0x06000000, 0x2000000, 0x8c5e3bfd),
        ('ax3204m01.mrom4', 0x0a000000, 0x2000000, 0xba97f80c), ('ax3205m01.mrom5', 0x0c000000, 0x2000000, 0x3c747067),
        ('ax3206m01.mrom6', 0x0e000000, 0x2000000, 0xcb81e5f5), ('ax3207m01.mrom7', 0x12000000, 0x2000000, 0x164f6329)]),
    'kov7sprt': (0x8000000, 0x00, 0x35, [
        ('ax1301p01.ic18', 0x0000000, 0x0800000, 0x6833a334), ('ax1301m01.ic11', 0x1000000, 0x1000000, 0x58ae7ca1),
        ('ax1301m02.ic12', 0x2000000, 0x1000000, 0x871ea03f), ('ax1301m03.ic13', 0x3000000, 0x1000000, 0xabc328bc),
        ('ax1301m04.ic14', 0x4000000, 0x1000000, 0x25a176d1), ('ax1301m05.ic15', 0x5000000, 0x1000000, 0xe6573a93),
        ('ax1301m06.ic16', 0x6000000, 0x1000000, 0xcb8cacb4), ('ax1301m07.ic17', 0x7000000, 0x1000000, 0x0ca92213)]),
    'maxspeed': (0x9000000, 0x00, 0x55, [
        ('ax0501p01.ic18', 0x0000000, 0x0800000, 0xe1651867), ('ax0501m01.ic11', 0x1000000, 0x1000000, 0x4a847a59),
        ('ax0502m01.ic12', 0x2000000, 0x1000000, 0x2580237f), ('ax0503m01.ic13', 0x3000000, 0x1000000, 0xe5a3766b),
        ('ax0504m01.ic14', 0x4000000, 0x1000000, 0x7955b55a), ('ax0505m01.ic15', 0x5000000, 0x1000000, 0xe8ccc660)]),
    'mslug6': (0xc000000, 0xFF, 0x82, [
        ('ax3001p01.fmem1', 0x0000000, 0x0800000, 0xaf67dbce), ('ax3001m01.mrom1', 0x2000000, 0x2000000, 0xe56417ee),
        ('ax3002m01.mrom2', 0x4000000, 0x2000000, 0x1be3bbc1), ('ax3003m01.mrom3', 0x6000000, 0x2000000, 0x4fe37370),
        ('ax3004m01.mrom4', 0xa000000, 0x2000000, 0x2f4c4c6f)]),
    'ngbc': (0x14000000, 0xFF, 0xA0, [
        ('ax3301en_p01.fmem1', 0x00000000, 0x0800000, 0xf7e24e67),
        ('ax3301m01.mrom1', 0x02000000, 0x2000000, 0xe6013de9), ('ax3302m01.mrom2', 0x04000000, 0x2000000, 0xf7cfef6c),
        ('ax3303m01.mrom3', 0x06000000, 0x2000000, 0x0cdf8647), ('ax3304m01.mrom4', 0x0a000000, 0x2000000, 0x2f031db0),
        ('ax3305m01.mrom5', 0x0c000000, 0x2000000, 0xf6668aaa), ('ax3306m01.mrom6', 0x0e000000, 0x2000000, 0x5cf32fbd),
        ('ax3307m01.mrom7', 0x12000000, 0x2000000, 0x26d9da53)]),
    'rangrmsn': (0x8000000, 0x00, 0x88, [
        ('ax1601p01.ic18', 0x0000000, 0x0800000, 0x00a74fbb), ('ax1601m01.ic11', 0x1000000, 0x1000000, 0xf34eed33),
        ('ax1602m01.ic12', 0x2000000, 0x1000000, 0xa7d59efb), ('ax1603m01.ic13', 0x3000000, 0x1000000, 0x7c0aa241),
        ('ax1604m01.ic14', 0x4000000, 0x1000000, 0xd2369144), ('ax1605m01.ic15', 0x5000000, 0x1000000, 0x0c11c1f9)]),
    'rumblef': (0x8000000, 0x00, 0xAA, [
        ('ax1801p01.ic18', 0x0000000, 0x0800000, 0x2f7fb163), ('ax1801m01.ic11', 0x1000000, 0x1000000, 0xc38aa61c),
        ('ax1802m01.ic12', 0x2000000, 0x1000000, 0x72e0ebc8), ('ax1803m01.ic13', 0x3000000, 0x1000000, 0xd0f59d98),
        ('ax1804m01.ic14', 0x4000000, 0x1000000, 0x15595cba), ('ax1805m01.ic15', 0x5000000, 0x1000000, 0x3d3f8e0d),
        ('ax1806m01.ic16', 0x6000000, 0x1000000, 0xac2751bb), ('ax1807m01.ic17', 0x7000000, 0x1000000, 0x3b2fbdb0)]),
    'rumblef2': (0xe000000, 0x00, 0x07, [
        ('ax3401p01.fmem1', 0x0000000, 0x0800000, 0xa33601cf), ('ax3401m01.mrom1', 0x2000000, 0x2000000, 0x60894d4c),
        ('ax3402m01.mrom2', 0x4000000, 0x2000000, 0xe4224cc9), ('ax3403m01.mrom3', 0x6000000, 0x2000000, 0x081c0edb),
        ('ax3404m01.mrom4', 0xa000000, 0x2000000, 0xa426b443), ('ax3405m01.mrom5', 0xc000000, 0x2000000, 0x4766ce56)]),
    'salmankt': (0x9000000, 0x00, 0x77, [
        ('ax1401p01.ic18', 0x0000000, 0x0800000, 0x28d779e0), ('ax1401m01.ic11', 0x1000000, 0x1000000, 0xfd7af845),
        ('ax1402m01.ic12', 0x2000000, 0x1000000, 0xf6006f85), ('ax1403m01.ic13', 0x3000000, 0x1000000, 0x074f7c4b),
        ('ax1404m01.ic14', 0x4000000, 0x1000000, 0xaf4e3829), ('ax1405m01.ic15', 0x5000000, 0x1000000, 0xb548446f),
        ('ax1406m01.ic16', 0x6000000, 0x1000000, 0x437673e6), ('ax1407m01.ic17', 0x7000000, 0x1000000, 0x6b6acc0a)]),
    'samsptk': (0x14000000, 0xFF, 0x1D, [
        ('ax2901p01.fmem1', 0x00000000, 0x0800000, 0x58e0030b), ('ax2901m01.mrom1', 0x02000000, 0x2000000, 0xdbbbd90d),
        ('ax2902m01.mrom2', 0x04000000, 0x2000000, 0xa3bd7890), ('ax2903m01.mrom3', 0x06000000, 0x2000000, 0x56f50fdd),
        ('ax2904m01.mrom4', 0x0a000000, 0x2000000, 0x8a3ae175), ('ax2905m01.mrom5', 0x0c000000, 0x2000000, 0x429877ba),
        ('ax2906m01.mrom6', 0x0e000000, 0x2000000, 0xcb95298d), ('ax2907m01.mrom7', 0x12000000, 0x2000000, 0x48015081)]),
    'sprtshot': (0x8000000, 0x00, 0x64, [
        ('ax0101p01.ic18', 0x0000000, 0x0800000, 0xb3642b5d), ('ax0101m01.ic11', 0x1000000, 0x1000000, 0x1e39184d),
        ('ax0102m01.ic12', 0x2000000, 0x1000000, 0x700764d1), ('ax0103m01.ic13', 0x3000000, 0x1000000, 0x6144e7a8),
        ('ax0104m01.ic14', 0x4000000, 0x1000000, 0xccb72150)]),
    'sushibar': (0x8000000, 0xFF, 0x25, [
        ('ic12', 0x00000000, 0x00800000, 0x06a2ed58), ('ic14', 0x01000000, 0x00800000, 0x4860f944),
        ('ic15', 0x01800000, 0x00800000, 0x7113506c), ('ic16', 0x02000000, 0x00800000, 0x77e8e39e),
        ('ic17', 0x02800000, 0x00800000, 0x0eba54ea), ('ic18', 0x03000000, 0x00800000, 0xb9957c76)]),
    'vfurlong': (0x9000000, 0x00, 0xDB, [
        ('ax2001p01.ic18', 0x0000000, 0x0800000, 0x17ea9aa9), ('ax2001p01_alt.ic18', 0x0000000, 0x0800000, 0x845399dd),
        ('ax2001m01.ic11', 0x1000000, 0x1000000, 0x64460b24), ('ax2002m01.ic12', 0x2000000, 0x1000000, 0xd4da357f),
        ('ax2003m01.ic13', 0x3000000, 0x1000000, 0xaa1e1246), ('ax2004m01.ic14', 0x4000000, 0x1000000, 0x4d555d7c),
        ('ax2005m01.ic15', 0x5000000, 0x1000000, 0x785208e2), ('ax2006m01.ic16', 0x6000000, 0x1000000, 0x8134ec55),
        ('ax2007m01.ic17', 0x7000000, 0x1000000, 0xd0557e8a)]),
    'waidrive': (0x4000000, 0xFF, 0x45, [
        ('u3', 0x0000000, 0x1000000, 0x7acfb499), ('u1', 0x1000000, 0x1000000, 0xb3c1c3bb)]),
    'xtrmhnt2': (0x8000000, 0x00, 0x2A, [
        ('610-0752.u3', 0x0000000, 0x1000000, 0xbab6182e), ('610-0752.u1', 0x1000000, 0x1000000, 0x3086bc47),
        ('610-0752.u4', 0x2000000, 0x1000000, 0x9787f145), ('610-0752.u2', 0x3000000, 0x1000000, 0xd3a88b31),
        ('610-0752.u15', 0x4000000, 0x1000000, 0x864a6342), ('610-0752.u17', 0x5000000, 0x1000000, 0xa79fb1fa),
        ('610-0752.u14', 0x6000000, 0x1000000, 0xce83bcc7), ('610-0752.u16', 0x7000000, 0x1000000, 0x8ac71c76)]),
    'xtrmhunt': (0x8000000, 0x00, 0xE4, [
        ('ax2401p01.ic18', 0x0000000, 0x0800000, 0x8e2a11f5), ('ax2401m01.ic11', 0x1000000, 0x1000000, 0x76dbc286),
        ('ax2402m01.ic12', 0x2000000, 0x1000000, 0xcd590ea2), ('ax2403m01.ic13', 0x3000000, 0x1000000, 0x06f62eb5),
        ('ax2404m01.ic14', 0x4000000, 0x1000000, 0x759ef5cb), ('ax2405m01.ic15', 0x5000000, 0x1000000, 0x940d77f1),
        ('ax2406m01.ic16', 0x6000000, 0x1000000, 0xcbcf2c5d)]),
    # the clones (dc_atomiswave.cpp): their MRAs go to _alternatives/_<the parent's name>/; their own zip first, then the
    # parent's (split sets keep the shared files there)
    'kofnwj': (0x8000000, 0x00, 0x99, [
        ('ax2201jp_p01.ic18', 0x0000000, 0x0800000, 0xecc4a5c7), ('ax2201m01.ic11', 0x1000000, 0x1000000, 0x22ea665b),
        ('ax2202m01.ic12', 0x2000000, 0x1000000, 0x7fad1bea), ('ax2203m01.ic13', 0x3000000, 0x1000000, 0x78986ca4),
        ('ax2204m01.ic14', 0x4000000, 0x1000000, 0x6ffbeb04), ('ax2205m01.ic15', 0x5000000, 0x1000000, 0x2851b791),
        ('ax2206m01.ic16', 0x6000000, 0x1000000, 0xe53eb965)]),
    'ngbcj': (0x14000000, 0xFF, 0xA0, [
        ('ax3301p01.fmem1', 0x00000000, 0x0800000, 0x6dd78275),
        ('ax3301m01.mrom1', 0x02000000, 0x2000000, 0xe6013de9), ('ax3302m01.mrom2', 0x04000000, 0x2000000, 0xf7cfef6c),
        ('ax3303m01.mrom3', 0x06000000, 0x2000000, 0x0cdf8647), ('ax3304m01.mrom4', 0x0a000000, 0x2000000, 0x2f031db0),
        ('ax3305m01.mrom5', 0x0c000000, 0x2000000, 0xf6668aaa), ('ax3306m01.mrom6', 0x0e000000, 0x2000000, 0x5cf32fbd),
        ('ax3307m01.mrom7', 0x12000000, 0x2000000, 0x26d9da53)]),
    'rumblefp': (0x8000000, 0xFF, 0x25, [
        ('ic12', 0x0000000, 0x800000, 0x79866072), ('ic13', 0x0800000, 0x800000, 0x5630bc83),
        ('ic14', 0x1000000, 0x800000, 0xbcd49846), ('ic15', 0x1800000, 0x800000, 0x61257cfb),
        ('ic16', 0x2000000, 0x800000, 0xc2eb7c61), ('ic17', 0x2800000, 0x800000, 0xdcf673d3),
        ('ic18', 0x3000000, 0x800000, 0x72c066bb), ('ic19', 0x3800000, 0x800000, 0xb20bf301),
        ('ic20', 0x4000000, 0x800000, 0xd27e7393), ('ic21', 0x4800000, 0x800000, 0xc2da1ecf),
        ('ic22', 0x5000000, 0x800000, 0x730e0e1c), ('ic23', 0x5800000, 0x800000, 0xd93afcac),
        ('ic24', 0x6000000, 0x800000, 0x262d97b9), ('ic25', 0x6800000, 0x800000, 0xe45cf169),
        ('ic26', 0x7000000, 0x800000, 0x6421720d)]),
    'rumblf2p': (0x8000000, 0xFF, 0x25, [
        ('ic12', 0x0000000, 0x800000, 0x1a0e74ab), ('ic13', 0x0800000, 0x800000, 0x5630bc83),
        ('ic14', 0x1000000, 0x800000, 0x7fcfc59c), ('ic15', 0x1800000, 0x800000, 0xeee00692),
        ('ic16', 0x2000000, 0x800000, 0xcd029db9), ('ic17', 0x2800000, 0x800000, 0x223a5b58),
        ('ic18', 0x3000000, 0x800000, 0x5e2d2f67), ('ic19', 0x3800000, 0x800000, 0x3cfb2adc),
        ('ic20', 0x4000000, 0x800000, 0x2c216a05), ('ic21', 0x4800000, 0x800000, 0x79540865),
        ('ic22', 0x5000000, 0x800000, 0xc91d95a0), ('ic23', 0x5800000, 0x800000, 0x5c39ca18),
        ('ic24', 0x6000000, 0x800000, 0x858d2775), ('ic25', 0x6800000, 0x800000, 0x975d35fb),
        ('ic26', 0x7000000, 0x800000, 0xff9a2c4c)]),
    'anmlbskta': (0x4000000, 0xFF, 0x45, [
        ('u3', 0x0000000, 0x1000000, 0xcd082af3), ('u1', 0x1000000, 0x1000000, 0x4a2a01d3),
        ('u4', 0x2000000, 0x1000000, 0x646e9773), ('u2', 0x3000000, 0x1000000, 0xb9162d97)]),
    'basschalo': (0x8000000, 0x00, 0x2A, [
        ('610-0811.u3', 0x0000000, 0x1000000, 0xef31abe7), ('610-0811.u1', 0x1000000, 0x1000000, 0x44c3cf90),
        ('vera.u4', 0x2000000, 0x1000000, 0xbd1f13aa), ('610-0811.u2', 0x3000000, 0x1000000, 0x1c61ed69),
        ('610-0811.u15', 0x4000000, 0x1000000, 0xe8f02238), ('610-0811.u17', 0x5000000, 0x1000000, 0xdb799f5a),
        ('610-0811.u14', 0x6000000, 0x1000000, 0xf2769383), ('vera.u16', 0x7000000, 0x1000000, 0x3590072d)]),
}
PARENT = {'kofnwj': 'kofnw', 'ngbcj': 'ngbc', 'rumblefp': 'rumblef', 'rumblf2p': 'rumblef2', 'anmlbskta': 'anmlbskt',
          'basschalo': 'basschal'}
BIOS = ('bios0.ic23', 0x20000, 0x719b2b0b)


def find(zips, name, size, crc):
    """a part by CRC (merged sets keep clones' files too), else by name"""
    for z in zips:
        for i in z.infolist():
            if i.CRC == crc and i.file_size == size:
                return z.read(i)
    for z in zips:
        for i in z.infolist():
            if os.path.basename(i.filename) == name:
                d = z.read(i)
                if zlib.crc32(d) & 0xffffffff != crc:
                    sys.exit('%s: CRC %08x, expected %08x' % (name, zlib.crc32(d) & 0xffffffff, crc))
                return d
    sys.exit('%s (CRC %08x) not found' % (name, crc))


def main():
    romdir, game, out = sys.argv[1], sys.argv[2], sys.argv[3]
    if game not in GAMES:
        sys.exit('unknown game %s; known: %s' % (game, ' '.join(sorted(GAMES))))
    size, fill, key, parts = GAMES[game]
    zips = [zipfile.ZipFile(os.path.join(romdir, g + '.zip')) for g in [game] + ([PARENT[game]] if game in PARENT else [])
            if os.path.exists(os.path.join(romdir, g + '.zip'))]
    bz = [zipfile.ZipFile(os.path.join(romdir, 'awbios.zip'))]
    bios = find(bz, *BIOS)                                  # as the file is: its first words are SH-4 code
    hdr = bytearray(0x20000)
    struct.pack_into('<4I', hdr, 0, 0x31475741, key, size, 0)
    hdr[16:16 + len(game)] = game.encode()
    with open(out, 'wb') as f:
        f.write(hdr)
        f.write(bios)
        cart = bytearray([fill]) * size
        for name, off, ln, crc in parts:
            d = find(zips, name, ln, crc)
            cart[off:off + ln] = d
            print('  %-20s at %08x, %d MB' % (name, off, ln >> 20))
        f.write(cart)
    print('%s: key %02x, cartridge %d MB, image %d MB' % (out, key, size >> 20, (0x40000 + size) >> 20))


if __name__ == '__main__':
    main()
