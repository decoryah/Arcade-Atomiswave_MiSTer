#!/usr/bin/env python3
"""strip_vn.py (2026-12-28): the strip library's routine that takes vertices with normals to screen space (Demolish
Fist's 0x8C11CBCC, called through its table of vertex routines at 0x8C12F478), rewritten for speed in its place, the
same results bit for bit, as a cartridge patch (mkmra.py CART_PATCHES).

The routine (r4: a block of 13 words): for each of p[5] vertices of 28 bytes from p[6] (x, y, z, nx, ny, nz and a
word): X, Y, Z, W = XMTRX (x, y, z, 1) (FTRV), q = 1 / Z, N = XMTRX (nx, ny, nz, 0) (FTRV); out to a store-queue
address (p[8]), 32 bytes a vertex, Z, X sx q + ox, Y sy q + oy, q, the word, (word 5 not written), N0, N1 (sx, sy,
ox, oy p[9-12]), each block sent (PREF) after an OCBI of the cached block (p[7]); returns the count of vertices whose
Z is not greater than 1.0. (It also multiplies p[0-2] by p[3] into fr12-fr14, which it then restores unused.)

The game's loop, 39 instructions a vertex, takes 87 of the core's clocks a vertex (the core's CPU bench, a real call
of 836 vertices from Demolish Fist's attract play): each store waits for the FPU, the division's result is used three
instructions after it starts, the second FTRV waits behind the first, the moves behind each FTRV. The rewrite keeps
the core's single FPU busy: the division starts as the first FTRV's results come, the two multiplies by sx and sy run
beside it, the second FTRV starts as it ends, the next vertex's loads, the stores and the sends go in the FTRVs'
shadows, and the last addition of a vertex runs beside the next vertex's loads; the compare with 1.0 waits for no
result. The same operations on the same operands in the same order, the same stores at the same addresses, the same
OCBIs and PREFs in the same order: 66 clocks a vertex on the same call (55,184 clocks for it where the game takes
72,615, 1.32 times faster). It reads one vertex past the last (28 bytes, discarded; main RAM, mirrored at its
end) and starts the first FTRV on it. Its registers after a call are the game's but fr0-fr11; the stack words below
SP the game's. Checked in work/exp/dfq/vntest.py (the interpreter of work/exp/v3 with the chip's FTRV): random calls,
special values among them, the same transfers, OCBIs, RAM and registers; Flycast, the game's attract play with and
without it: the same frames.

The space: the routine's 144 bytes and the RTS / NOP stub after it (nothing calls or branches to it).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

# the routine's address in each game
AT = {
    'demofist': 0x8C11CBCC,
}
ORIG_LEN = 0x90     # the game's routine
SIZE = 0x94         # with the RTS / NOP stub after it

# fr0-fr3 the position (fr3 = 1.0), then X', Y', Z'; fr4-fr7 the normal (fr7 = 0.0); fr8, fr9 the X and Y chains;
# fr10 1.0, then q; fr12-fr15 sx, sy, ox, oy (the caller's saved and restored as the game does). r0 = 0, r6 counts
# down from n by T (Z > 1.0); T = 1 on the way in skips the tail of the vertex before the first.
SRC = """
    fmov.s fr15,@-r15
    fmov.s fr14,@-r15
    fmov.s fr13,@-r15
    fmov.s fr12,@-r15
    add #20,r4
    mov.l @r4+,r1
    mov.l @r4+,r3
    mov.l @r4+,r7
    mov.l @r4+,r2
    mov r3,r5
    add #28,r5
    pref @r5
    fmov.s @r4+,fr12
    fmov.s @r4+,fr13
    fmov.s @r4+,fr14
    fmov.s @r4+,fr15
    mov r1,r6
    mov #0,r0
    fldi1 fr3
    bra load
    sett
top:
    ftrv xmtrx,fv0
    bt first
    fmov.s fr9,@-r2
    fmov.s fr8,@-r2
    ocbi @r7
    add #32,r7
    pref @r2
    dt r1
    bt/s done
    add #28,r2
first:
    fdiv fr2,fr10
    fmov.s fr2,@r2
    fmul fr12,fr0
    fldi1 fr3
    mov.l r4,@(16,r2)
    fmul fr13,fr1
    add #28,r5
    fcmp/gt fr3,fr2
    ftrv xmtrx,fv4
    pref @r5
    fmov fr0,fr8
    fmov fr1,fr9
    subc r0,r6
    add #32,r2
    fmul fr10,fr8
    fmul fr10,fr9
    fmov.s fr5,@-r2
    fmov.s fr4,@-r2
    add #-8,r2
    fmov.s fr10,@-r2
    fadd fr14,fr8
load:
    fmov.s @r3+,fr0
    fmov.s @r3+,fr1
    fmov.s @r3+,fr2
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fadd fr15,fr9
    fldi0 fr7
    mov.l @r3+,r4
    bra top
    fldi1 fr10
done:
    fmov.s @r15+,fr12
    fmov.s @r15+,fr13
    fmov.s @r15+,fr14
    fmov.s @r15+,fr15
    add #-32,r3
    mov.l @r3+,r4
    rts
    mov r6,r0
"""


def patches(game='demofist', src=None):
    """[(RAM address, words)]: the routine in the game's routine's place"""
    at = AT[game]
    w = sh4asm.assemble(src or SRC, at)
    if 2 * len(w) > SIZE:
        raise ValueError('the routine does not fit: %d of %d bytes' % (2 * len(w), SIZE))
    return [(at, w)]


def p_demofist():
    """the bench's entry (work/exp/dfq/dqtrace.py, vntest.py)"""
    return patches('demofist')


if __name__ == '__main__':
    for g in AT:
        (at, w), = patches(g)
        print('%s: %08X, %d bytes of %d' % (g, at, 2 * len(w), SIZE))
