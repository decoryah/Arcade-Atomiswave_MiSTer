#!/usr/bin/env python3
"""dolphin_wave.py (2026-12-28): Dolphin Blue's wave routine (0x8C037018: 2,223 points of the sea moved by a sine each
field), its loop rewritten for speed, the same results bit for bit, as a cartridge patch (mkmra.py CART_PATCHES).

The loop (0x8C037058-0x8C0370BB): for point i of an array of 16-byte points at I (a pointer through 0x8C3AC6CC) and
O (the pointer at 0x8C3AC6B0 + 1 MB; the same array in play), s = sin(phase + 768 i) (FSCA, the phase a halfword at
0xC0 of the object in r8), d = s / 2.0, and when 960.0 > v (v the first word of point i + 1 of O) d = d (v / -5200.0
+ 0.6); then O[i] x = I[i] x + d and O[i] z = I[i] z + d (words 2 and 3). The game's loop takes 97 of the core's
clocks a point (the core's CPU bench, a real call): it calls a function for the sine, waits for a division by 2.0 and
then for the division by -5200.0 before anything else.

The rewrite: d = s h, h = v / -10400.0 + 0.3 when 960.0 > v and 0.5 otherwise (then the dividend is -2080.0: -2080 /
-10400 = 0.2, and 0.2 + 0.3 = 0.5, each exact as rounded); scaling by two is exact in binary floating point outside the
denormals, so h is (v / -5200 + 0.6) / 2 rounded as the game's, and s h is the game's (s / 2) (v / -5200 + 0.6) (and s
/ 2.0 the game's d otherwise); the denormals the division could give below 2^-126 vanish beside 0.3 either way. Each
point's division runs beside the adds of the point before, and the sine of the next point in their shadow: the same call
takes 99,002 clocks where the game's takes 216,739 (44.5 clocks a point against 97.5, 2.19 times faster; 13.8 of them
the sine's two table reads, in both). The same stores at the same addresses in the same order, for arrays that overlap
in any way but one (I 4 bytes below O: it reads a point's z before it stores its x); it reads the first word of the
point after the last one of O (4 bytes, discarded; main RAM). Its registers at the loop's exit (0x8C0370BC) are the game's but
r0-r7 and r9-r14, fr0-fr15, FPUL, PR: the code after it writes r0-r3 at once and passes r4 to the calls it sets it for,
the three functions it calls (0x8C2F6180, which pushes the second register bank's matrix, 0x8C2F3B88 and 0x8C3001DA)
read only r4 and memory, and the epilogue restores r9-r14 and fr12-fr15 from the stack.

The space: the routine's setup and loop (0x8C037030-0x8C0370BB); the game's literals after the routine are used as
they are.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = {'dolphin': 0x8C037030}
END = 0x8C0370BC               # the loop's exit: the calls and the epilogue from here, the game's
# the game's literals (after the routine): two halfwords, then longwords
KNOWN = {'dolphin': {'l_c0': 0x8C037126, 'l_n': 0x8C037128, 'l_base': 0x8C037130, 'l_1m': 0x8C03713C,
                     'l_pin': 0x8C037144, 'l_k5200': 0x8C03714C, 'l_k960': 0x8C037150, 'l_k06': 0x8C037154}}

# r0 the offset 16 i + 8, r3 / r5 I and I + 4, r2 / r7 O and O + 4, r11 O + 24 (v of point i + 1 at r0 + r11), r4 the
# angle, r9 768, r10 the count; fr2 v, then its quotient, then h; fr6 s (FSCA's DR6), fr8 d, fr4 / fr5 x and z;
# fr12 -10400, fr13 -2080, fr14 960, fr15 0.3.
SRC = """
    mova @(l_k5200,pc),r0
    fmov.s @r0,fr12
    mova @(l_k960,pc),r0
    fmov.s @r0,fr14
    mova @(l_k06,pc),r0
    fmov.s @r0,fr15
    mov.l @(l_pin,pc),r2
    mov.l @r2,r3
    mov.l @(4,r3),r1
    mov.l @r1,r3
    mov.l r3,@r15
    mov r3,r5
    add #4,r5
    fadd fr12,fr12
    fldi1 fr0
    fadd fr0,fr0
    fdiv fr0,fr15
    mov.w @(l_m2080,pc),r1
    lds r1,fpul
    float fpul,fr13
    mov.w @(l_c0,pc),r0
    mov.w @(r0,r8),r4
    mov #3,r9
    shll8 r9
    mov.l @(l_base,pc),r1
    mov.l @r1,r2
    mov.l @(l_1m,pc),r1
    add r1,r2
    mov r2,r7
    add #4,r7
    mov r2,r11
    add #24,r11
    mov.w @(l_n,pc),r10
    mov #-8,r0
    fmov.s @(r0,r11),fr2
    fcmp/gt fr2,fr14
    bt/s s0
    mov #8,r0
    fmov fr13,fr2
s0:
    fdiv fr12,fr2
    extu.w r4,r1
    lds r1,fpul
    bra top
    fsca fpul,dr6
fix:
    bra back
    fmov fr13,fr2
l_m2080:
    .word 0xF7E0
top:
    fadd fr15,fr2
    fmov fr6,fr8
    fmov.s @(r0,r3),fr4
    fmov.s @(r0,r5),fr5
    fmul fr2,fr8
    fmov.s @(r0,r11),fr2
    add r9,r4
    fcmp/gt fr2,fr14
    extu.w r4,r1
    lds r1,fpul
    bf fix
back:
    fdiv fr12,fr2
    fadd fr8,fr4
    fsca fpul,dr6
    fadd fr8,fr5
    fmov.s fr4,@(r0,r2)
    dt r10
    fmov.s fr5,@(r0,r7)
    bf/s top
    add #16,r0
"""


def patches(game, src=None):
    src, at = src or SRC, AT[game]
    pad = (END - at) // 2 - len(sh4asm.assemble(src, at, KNOWN[game]))
    if pad < 0:
        raise ValueError('%s: %d bytes over the room' % (game, -2 * pad))
    # nops before the loop (never run: the setup branches over them) so that the loop's last word is the exit's
    top = sh4asm.labels_of(src, at)['top']
    words = sh4asm.assemble(src.replace('top:', '.org 0x%X\ntop:' % (top + 2 * pad), 1), at, KNOWN[game])
    assert at + 2 * len(words) == END
    return [(at, words)]


def p_dolphin():
    return patches('dolphin')


if __name__ == '__main__':
    for g in AT:
        (at, w), = patches(g)
        print('%s: %08X %d bytes of %d' % (g, at, 2 * len(w), END - at))
