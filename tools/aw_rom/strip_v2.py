#!/usr/bin/env python3
"""strip_v2.py (2026-12-27): the strip library's routine that blends weighted vertices into records ("variant 2"),
rewritten for speed in its place and in dead code next to it, the same results bit for bit, as a cartridge patch
(mkmra.py CART_PATCHES) in the six games that have it: Dolphin Blue, Demolish Fist, Maximum Speed, The Rumble Fish,
The Rumble Fish 2 and Faster Than Speed. The same 260 bytes in all six (the code and its literal, 1/255).

The routine (r4: a block of 13 words; r5 bits 8-15: the mode): the light vector (p[0-2]) into the model's space (FIPR
with XMTRX's columns) and scaled (p[3]); then for each of p[5] vertices of 28 bytes from p[6] (x, y, z, nx, ny, nz,
then a word: a signed record index, lo16, and a weight, hi16): X, Y, Z = XMTRX (x, y, z, 1) (FTRV), D = light .
(nx, ny, nz) (FIPR), w = weight / 255, the record of 16 bytes at p[7] + 16 index. Mode 0: the record = (X w, Y w,
Z w, D w); mode 1: the record += w (X, Y, Z, D) (FMAC); any other: the sums X', Y', Z', D' the same, then q = 1 / Z',
I = D' + c (p[4]), c if I is not greater than c, and the record = (X' sx q + offx, Y' sy q + offy, q, I) (p[9-12]);
returns the count of these vertices whose Z' is not greater than 1.0.

The game's loop, one for the three modes, takes 61, 127 and 79 of the core's clocks a vertex (modes 0, 2, 1): each
load and store waiting on the FPU in turn, FTRV holding the pipe while the next loads wait. The rewrite has a loop for
each mode, modes 0 and 2 starting the next vertex's FTRV before the last stores of this one; mode 2 is in the
routine's place (the game's prologue, then the choice of loop), modes 0 and 1 in 352 bytes of the strip library's
clipper that dolphin_clip.py's rewrite leaves unreached (CAVE, below the routine: the clipper's code from its +0x3C4;
work/exp/spd27/poolscan.py: no branch, load or pointer into it from outside), so this patch goes with dolphin_clip's.
On the core's CPU bench 57, 96 and 68 clocks a vertex; in a trace of Dolphin Blue's attract (2.5 M instructions from
the routine's first call: 280 calls, 2,800 vertices) 272,141 clocks where the game's take 317,201 (1.17x, 1.2% of the
game's time there). The same operations on the same operands in each vertex, the sums in the same order; it reads one
vertex past the last (28 bytes, discarded; in main RAM, as every caller's array is) and prefetches the source a line
ahead and each record before its use. Its registers after a call are the game's but fr0-fr11 (their callers read none
of them first: work/exp/kov/fpscan.py, all eight calls in the six games). Checked in work/exp/v2/v2test.py (v3sim.py
with the chip's FIPR and FTRV, work/exp/v3/v3test.py): 4,530 random calls (special values, repeated and negative
indices, clamps and Z' = 1 among them), the same RAM and registers, and 16 wrong rewrites it must tell apart; Flycast,
the six games' attract play with and without it: the same frames (work/exp/v2/spv2.sh).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

# the routine's address in each game (variant 3's, strip_v3.py, less 0x300)
AT = {
    'dolphin': 0x8C31B784,
    'demofist': 0x8C1066C0,
    'maxspeed': 0x8C13F544,
    'rumblef': 0x8C1EAA64,
    'rumblef2': 0x8C1DC0E4,
    'ftspeed': 0x8C102AA4,
    # the same bytes in these (work/exp/scan/rscan.py, 2026-12-27)
    'kov7sprt': 0x8C25C3B0,
    'rangrmsn': 0x8C0D3BF4,
    'sprtshot': 0x8C16ECE8,
    'rumblefp': 0x8C1CAD24,
    'rumblf2p': 0x8C1F2514,
    'kenjup': 0x8C107E64,
    'ffivep': 0x8C0794E4,
    'premierp': 0x8C1E23A0,
}
SIZE = 0x100        # the routine and the NOP after it; its literal (1/255) at +0x100 stays, then an RTS / NOP stub
CAVE_OFF = 0x644    # the clipper's unreached tail at AT - CAVE_OFF in each game (strip_ports.reloc of 0x8C31B140)
CAVE_SIZE = 0x160

# the game's prologue: fr12-14 the light in the model's space, scaled; fr15 c; r1 the count; r3 the source; r7 the
# records; fr8-11 sx, sy, offx, offy; r2 the literal's address; r0 the mode; r6 the count of Z' <= 1
PROLOGUE = """
    fmov.s fr15,@-r15
    fmov.s fr14,@-r15
    fmov.s fr13,@-r15
    fmov.s fr12,@-r15
    fmov.s @r4+,fr12
    fmov.s @r4+,fr13
    fmov.s @r4+,fr14
    fldi0 fr15
    fschg
    .word 0xF01C        ; fmov xd0,dr0
    .word 0xF23C        ; fmov xd2,dr2
    fipr fv12,fv0
    .word 0xF45C        ; fmov xd4,dr4
    .word 0xF67C        ; fmov xd6,dr6
    fipr fv12,fv4
    .word 0xF89C        ; fmov xd8,dr8
    .word 0xFABC        ; fmov xd10,dr10
    fipr fv12,fv8
    fschg
    fmov fr3,fr12
    fmov fr7,fr13
    fmov fr11,fr14
    fmov.s @r4+,fr0
    fmov.s @r4+,fr15
    mov.l @r4+,r1
    fmul fr0,fr12
    mov.l @r4+,r3
    fmul fr0,fr13
    mov.l @r4+,r7
    pref @r3
    fmul fr0,fr14
    add #4,r4
    fmov.s @r4+,fr8
    fmov.s @r4+,fr9
    fmov.s @r4+,fr10
    fmov.s @r4+,fr11
    mova @(lit,pc),r0
    shlr8 r5
    mov r0,r2
    extu.b r5,r0
    mov #0,r6
"""

# then the choice of loop, mode 2's (any mode but 0 and 1) and the epilogue: the position in fv4 (FTRV: X, Y, Z in
# fr4-6), the normal in fv0 (FIPR: D in fr3), the weight in fr0; the sums X' fr1, Y' fr2, Z' fr7, D' fr4, q fr6; r5
# the record, r4 its last word; r0 the source's next line. The next vertex's position and FTRV before the last two
# stores; r3 set back after the loop. At the end r4 = the last weight (FPUL), as the game's leaves it.
MAIN = """
    cmp/eq #1,r0
    bt to1
    cmp/eq #0,r0
    bf m2
    bra mode0
    fmov.s @r2,fr8
to1:
    bra mode1
    nop
m2:
    fldi1 fr7
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    ftrv xmtrx,fv4
t2:
    fmov.s @r3+,fr0
    fmov.s @r3+,fr1
    fmov.s @r3+,fr2
    mov.l @r3+,r4
    fldi0 fr3
    exts.w r4,r5
    shll2 r5
    shll2 r5
    fipr fv12,fv0
    add r7,r5
    shlr16 r4
    pref @r5
    lds r4,fpul
    fmov.s @r2,fr7
    mov r3,r0
    fmov.s @r5+,fr1
    add #27,r0
    float fpul,fr0
    fmul fr7,fr0
    fmov.s @r5+,fr2
    fmov.s @r5+,fr7
    fmac fr0,fr6,fr7
    fldi1 fr6
    fcmp/gt fr6,fr7
    fdiv fr7,fr6
    fmac fr0,fr4,fr1
    fmov.s @r5,fr4
    pref @r0
    bt z1
    add #1,r6
z1:
    fmac fr0,fr5,fr2
    mov r5,r4
    fmac fr0,fr3,fr4
    fmul fr8,fr1
    fadd fr15,fr4
    fcmp/gt fr15,fr4
    fmul fr9,fr2
    fmov.s fr6,@-r5
    fmul fr6,fr2
    fmul fr6,fr1
    fadd fr11,fr2
    fadd fr10,fr1
    bt l1
    fmov fr15,fr4
l1:
    fmov.s fr4,@r4
    fldi1 fr7
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    dt r1
    ftrv xmtrx,fv4
    fmov.s fr2,@-r5
    bf/s t2
    fmov.s fr1,@-r5
    add #-12,r3
epi:
    sts fpul,r4
    fmov.s @r15+,fr12
    fmov.s @r15+,fr13
    fmov.s @r15+,fr14
    fmov.s @r15+,fr15
    rts
    mov r6,r0
"""

# modes 0 and 1, in the cave. Mode 0: 1/255 in fr8 (loaded in the branch's slot), the weight in fr9, the next
# vertex's word in r0 and its record's address in r5 worked out while this one's FIPR runs; X w, Y w, Z w before FIPR,
# D w after it, stored through r4 after the next FTRV. Mode 1: the game's loop with the loads and FMACs reordered.
CAVE = """
mode0:
    fldi1 fr7
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    mov.l @(12,r3),r0
    ftrv xmtrx,fv4
    exts.w r0,r5
    shlr16 r0
    shll2 r5
    shll2 r5
    add r7,r5
t0:
    pref @r5
    fmov.s @r3+,fr0
    fmov.s @r3+,fr1
    fmov.s @r3+,fr2
    add #4,r3
    fldi0 fr3
    lds r0,fpul
    float fpul,fr9
    mov r3,r0
    fmul fr8,fr9
    add #27,r0
    fmul fr9,fr6
    pref @r0
    fmul fr9,fr5
    add #12,r5
    fmul fr9,fr4
    mov r5,r4
    fipr fv12,fv0
    fmov.s fr6,@-r5
    fmov.s fr5,@-r5
    fmov.s fr4,@-r5
    fldi1 fr7
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    mov.l @(12,r3),r0
    exts.w r0,r5
    shlr16 r0
    shll2 r5
    shll2 r5
    add r7,r5
    fmul fr9,fr3
    dt r1
    ftrv xmtrx,fv4
    bf/s t0
    fmov.s fr3,@r4
    mov r4,r5
    add #-12,r5
    bra epi
    add #-12,r3
mode1:
    fldi1 fr7
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fldi0 fr3
    ftrv xmtrx,fv4
    fmov.s @r3+,fr0
    fmov.s @r3+,fr1
    fmov.s @r3+,fr2
    mov.l @r3+,r4
    exts.w r4,r5
    shll2 r5
    shll2 r5
    fipr fv12,fv0
    add r7,r5
    shlr16 r4
    pref @r5
    lds r4,fpul
    fmov.s @r2,fr7
    mov r3,r0
    fmov.s @r5+,fr1
    add #27,r0
    float fpul,fr0
    fmul fr7,fr0
    fmov.s @r5+,fr2
    fmov.s @r5+,fr7
    fmac fr0,fr4,fr1
    fmov.s @r5+,fr4
    pref @r0
    fmac fr0,fr6,fr7
    fmac fr0,fr5,fr2
    fmac fr0,fr3,fr4
    fmov.s fr4,@-r5
    fmov.s fr7,@-r5
    fmov.s fr2,@-r5
    dt r1
    bf/s mode1
    fmov.s fr1,@-r5
    bra epi
    nop
"""


def assemble(game='dolphin', main=None, cave=None):
    """[(RAM address, words)]: the routine (NOPs to SIZE, then the literal 1/255, the game's word at the game's place)
    and the cave part, each assembled with the other's labels"""
    main = PROLOGUE + (MAIN if main is None else main)
    cave = CAVE if cave is None else cave
    at = AT[game]
    ca = at - CAVE_OFF
    lc = sh4asm.labels_of(cave, ca)
    w = sh4asm.assemble(main.replace('mova @(lit,pc),r0', 'mov #0,r0'), at, lc)   # sizing: lit is after the NOPs
    if 2 * len(w) > SIZE:
        raise ValueError('the routine does not fit: %d of %d bytes' % (2 * len(w), SIZE))
    pad = '\n'.join(['    nop'] * ((SIZE - 2 * len(w)) // 2))
    main = main + '\n' + pad + '\nlit:\n    .word 0x8080\n    .word 0x3B80\n'
    wm = sh4asm.assemble(main, at, lc)
    assert len(wm) == SIZE // 2 + 2
    wc = sh4asm.assemble(cave, ca, sh4asm.labels_of(main, at))
    if 2 * len(wc) > CAVE_SIZE:
        raise ValueError('the cave part does not fit: %d of %d bytes' % (2 * len(wc), CAVE_SIZE))
    return [(at, wm), (ca, wc)]


def patches(game='dolphin'):
    """[(RAM address, words)] of the rewrite in the game"""
    return assemble(game)


def p_dolphin():
    return patches('dolphin')


if __name__ == '__main__':
    for g in AT:
        print(g, ', '.join('%08X: %d bytes' % (a, 2 * len(w)) for a, w in patches(g)))
