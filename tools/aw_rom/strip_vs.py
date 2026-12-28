#!/usr/bin/env python3
"""strip_vs.py (2026-12-28): the strip library's routine that takes plain vertices to screen space (Dolphin Blue's
0x8C31B558, one of five its strip dispatcher at 0x8C2FFFE0 calls), rewritten for speed, the same results bit for bit,
as a cartridge patch (mkmra.py CART_PATCHES).

The routine (r4: a block of 13 words): for each of p[5] vertices of 16 bytes from p[6] (x, y, z and a word):
X, Y, Z, W = XMTRX (x, y, z, 1) (FTRV), q = 1 / Z; out to a store-queue address (p[8]), 16 bytes a vertex,
X sx q + ox, Y sy q + oy, q, the word (sx, sy, ox, oy p[9-12]; pair stores after FSCHG), and after every second
vertex (and after the last) the block sent (PREF) after an OCBI of the cached block (p[7]); returns the count of
vertices whose Z is not greater than 1.0.

The game's loop takes 53 of the core's clocks a vertex (the core's CPU bench, a real call of 2,595 vertices from
Dolphin Blue's attract): the division's result is used at once and the next vertex's FTRV waits behind it. The
rewrite runs each vertex's division beside the multiplies of the vertex before (the core's main FPU unit runs one
operation at a time and an FTRV holds it for 16 clocks; the divider is a unit of its own) and its stores in the next
FTRV's shadow, two vertices a turn of the loop (so the send needs no count): 38.3 clocks a vertex on the same call
(99,439 clocks for it where the game takes 137,611, 1.38 times faster). The same operations on the same operands,
the same stores at the same addresses (single stores, no FSCHG: q and the word, then Y and X), the same OCBIs and
PREFs to the store queues in the same order; it reads x, y and z of the vertex after the last (12 bytes, discarded;
main RAM, mirrored at its end) and starts an FTRV on them, prefetches the source two lines ahead and saves fr12-fr14
on the stack. Its registers after a call are the game's but fr4-fr7.

The space: the routine's place (its prologue) and 170 bytes of the strip library's clipper that dolphin_clip.py's
rewrite leaves unreached, after strip_v2.py's part there (strip_v2.CAVE_OFF; the loop), so this patch goes with
those two.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = {'dolphin': 0x8C31B558}
ROOM = 0x74                 # the routine's place: its code to the RTS / NOP stub after it (0x8C31B5CC is the next)
CAVE = {'dolphin': (0x8C31B1F6, 0x8C31B2A0)}    # strip_v2's part of the clipper's unreached tail ends at the first

# fr0 q for the FMACs (from fr12, the division's), fr1 the word, fr2 / fr3 X and Y (from ox and oy in fr10 / fr11),
# fr4-fr7 the vertex (fr7 = 1.0), fr8 / fr9 sx and sy, fr12 the division's result, fr13 / fr14 X sx and Y sy (fr12-
# fr14 the caller's, saved below SP). r0 = 0, r6 counts down from n by T (Z > 1.0), r5 the prefetch two lines on.
# A turn of the loop for vertex v: its FTRV, in its shadow the stores of q and the word of v - 1; its division, beside
# it v - 1's two FMACs and v's two multiplies (the core's main FPU unit runs one operation at a time and an FTRV holds
# it for 16 clocks; the divider is a unit of its own, 17 clocks, and an FTRV waits for it), the loads of v + 1, the
# stores of v - 1's Y and X and, after an odd v - 1, the send. Single stores, no FSCHG (each costs the moves after it
# a few clocks on the core).
SRC = """
    fmov.s fr14,@-r15
    fmov.s fr13,@-r15
    fmov.s fr12,@-r15
    add #20,r4
    mov.l @r4+,r1
    mov.l @r4+,r3
    mov.l @r4+,r7
    pref @r3
    mov.l @r4+,r2
    mov r3,r5
    add #32,r5
    fmov.s @r4+,fr8
    fmov.s @r4+,fr9
    pref @r5
    add #32,r5
    fmov.s @r4+,fr10
    fmov.s @r4+,fr11
    mov r1,r6
    mov #0,r0
    add #-16,r2
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fldi1 fr7
    ftrv xmtrx,fv4
    fmov.s @r3+,fr1
    fldi1 fr12
    fdiv fr6,fr12
    fldi1 fr7
    fcmp/gt fr7,fr6
    fmov fr4,fr13
    subc r0,r6
    fmov fr5,fr14
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fmul fr8,fr13
    bra topb
    fmul fr9,fr14
"""

TURN1 = """
    add #32,r2
    fmov fr12,fr0
    fldi1 fr12
    fmov.s fr1,@-r2
    fmov.s fr0,@-r2
    fmov fr10,fr2
    fmov fr11,fr3
    dt r1
"""

TURN2 = """
    fdiv fr6,fr12
    fldi1 fr7
    fcmp/gt fr7,fr6
    fmac fr0,fr13,fr2
    subc r0,r6
    fmov fr4,fr13
    fmov.s @r3+,fr1
    fmov.s @r3+,fr4
    fmac fr0,fr14,fr3
    fmov fr5,fr14
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fmul fr8,fr13
    fmov.s fr3,@-r2
    fmov.s fr2,@-r2
    fmul fr9,fr14
"""

# the last vertex's FMACs and Y, X (the vertex after it is never divided or counted)
LAST = """
    fmac fr0,fr13,fr2
    fmac fr0,fr14,fr3
    fmov.s fr3,@-r2
    fmov.s fr2,@-r2
"""

LOOP = ("""
topa:
    ftrv xmtrx,fv4
    pref @r5
    add #32,r5""" + TURN1 + """    bt lasta""" + TURN2 + """    ocbi @r7
    add #32,r7
    pref @r2
topb:
    ftrv xmtrx,fv4""" + TURN1 + """    bt lastb""" + TURN2 + """    bra topa
    nop
lasta:""" + LAST + """    ocbi @r7
    add #32,r7
    pref @r2
    bra tail
    add #16,r2
lastb:""" + LAST + """    add #16,r2
    ocbi @r7
    pref @r2
    add #16,r5
    bra tail
    clrt
""")

# after the prologue, in the routine's place
TAIL = """
tail:
    add #-12,r3
    add #-48,r5
    fmov.s @r15+,fr12
    fmov.s @r15+,fr13
    fmov.s @r15+,fr14
    rts
    mov r6,r0
"""


def patches(game='dolphin', src=None, loop=None):
    """[(RAM address, words)]: the prologue in the routine's place, the loop in the cave"""
    at = AT[game]
    ca, ce = CAVE[game]
    pro_src = (src or SRC) + TAIL
    tail = sh4asm.labels_of(pro_src, at)['tail']
    lp, labels = sh4asm.assemble_labels(loop or LOOP, ca, {'tail': tail})
    pro = sh4asm.assemble(pro_src, at, {'topb': labels['topb']})
    if 2 * len(pro) > ROOM:
        raise ValueError('the prologue does not fit: %d of %d bytes' % (2 * len(pro), ROOM))
    if ca + 2 * len(lp) > ce:
        raise ValueError('the loop does not fit: %d of %d bytes' % (2 * len(lp), ce - ca))
    return [(at, pro), (ca, lp)]


def p_dolphin():
    """the bench's entry (work/exp/dfq/dqtrace.py, vstest.py)"""
    return patches('dolphin')


if __name__ == '__main__':
    for g in AT:
        (at, p), (ca, lp) = patches(g)
        print('%s: %08X %d bytes of %d, %08X %d bytes of %d' % (g, at, 2 * len(p), ROOM, ca, 2 * len(lp),
                                                               CAVE[g][1] - ca))
