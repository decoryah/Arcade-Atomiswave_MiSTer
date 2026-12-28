#!/usr/bin/env python3
"""dp_skin.py (2026-12-29): Dirty Pigskin Football's two skinning routines, rewritten for speed, as a cartridge patch
(mkmra.py CART_PATCHES['dirtypig']).

Why: in play the game spends about a seventh of its CPU time in these two (0x8C086500, 12-float matrices, and
0x8C08680E, 16-float), most of it in their inner loops, which take a vertex through the matrix (FTRV) and store the
result: on the core's SH-4 the plain loop took about 41 clocks a vertex and the weighted one about 46, of which about
8 wait for the FTRV's result and about 11 for the output's cache line (a store miss reads the line first).

The routines take r4 a stream of lists, r5 the matrices (144 bytes apart), r6 the output records, r7 the matrix
count; the first matrix's number is the word after the routine (0). For each matrix: its 12 floats (and 0, 0, 0, 1)
or 16 to XMTRX (FRCHG, the loads, FRCHG), then three lists from r4, each a count (none if not above zero) and that
many vertices: plain (x, y, z, the output's offset from r6: FTRV, the result's x, y, z stored below the output's
address), weighted (the same and a weight after the offset: the result times the weight stored) and accumulating
(the same as weighted, the result times the weight added to the three floats at the output's address with FMAC).
fr7, the vector's fourth float (1.0 at the start), goes through every FTRV in turn.

The rewrite keeps the same results bit for bit: the same instructions in the same order on the same operands, so
the same memory written and every register as the game leaves it, with a prefetch (PREF) of the output's cache line
in the plain and weighted loops right after its address is worked out, so that the line is read while the FTRV
works and the stores find it in the cache. The prefetch reads the line that the routine's own stores write (in the
game an output's three floats are at bytes 4-15 of a 32-byte line, the prefetched address at byte 16), which a store
reads anyway; it changes no memory and no register (the outputs are in RAM in all the game's calls: a prefetch in
the store queues' area, 0xE0000000-0xE3FFFFFF, would send a queue). The routine's no-operations after its branches are left out to
make room. Each fits in the game's routine's place, before its literal.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

# (entry, the literal: the first matrix's number, the next routine): the 12-float routine and the 16-float one
SKIN12 = (0x8C086500, 0x8C0865B8, 0x8C0865BC)
SKIN16 = (0x8C08680E, 0x8C0868C4, 0x8C0868C8)

LOAD12 = """
    fldi0 fr12
    fldi0 fr13
    fldi0 fr14
    fldi1 fr15
"""
LOAD16 = """
    fmov.s @r2+,fr12
    fmov.s @r2+,fr13
    fmov.s @r2+,fr14
    fmov.s @r2+,fr15
"""

SRC = """
    mov.l @(first,pc),r0
    fldi1 fr7
matrix:
    mov r0,r2
    mov #72,r3
    shll r3
    mul.l r3,r2
    sts macl,r2
    add r5,r2
    frchg
    fmov.s @r2+,fr0
    fmov.s @r2+,fr1
    fmov.s @r2+,fr2
    fmov.s @r2+,fr3
    fmov.s @r2+,fr4
    fmov.s @r2+,fr5
    fmov.s @r2+,fr6
    fmov.s @r2+,fr7
    fmov.s @r2+,fr8
    fmov.s @r2+,fr9
    fmov.s @r2+,fr10
    fmov.s @r2+,fr11
%s
    frchg
    mov.l @r4+,r1
    cmp/pl r1
    bf weighted
plain:
    fmov.s @r4+,fr4
    fmov.s @r4+,fr5
    fmov.s @r4+,fr6
    ftrv xmtrx,fv4
    mov.l @r4+,r2
    add r6,r2
    pref @r2
    dt r1
    fmov.s fr6,@-r2
    fmov.s fr5,@-r2
    fmov.s fr4,@-r2
    bf plain
weighted:
    mov.l @r4+,r1
    cmp/pl r1
    bf adding
wloop:
    fmov.s @r4+,fr4
    fmov.s @r4+,fr5
    fmov.s @r4+,fr6
    ftrv xmtrx,fv4
    mov.l @r4+,r2
    fmov.s @r4+,fr0
    add r6,r2
    pref @r2
    dt r1
    fmul fr0,fr6
    fmul fr0,fr5
    fmul fr0,fr4
    fmov.s fr6,@-r2
    fmov.s fr5,@-r2
    fmov.s fr4,@-r2
    bf wloop
adding:
    mov.l @r4+,r1
    cmp/pl r1
    bf next
aloop:
    fmov.s @r4+,fr4
    fmov.s @r4+,fr5
    fmov.s @r4+,fr6
    ftrv xmtrx,fv4
    mov.l @r4+,r2
    fmov.s @r4+,fr0
    add r6,r2
    dt r1
    fmov.s @r2+,fr8
    fmov.s @r2+,fr9
    fmov.s @r2+,fr10
    fmac fr0,fr4,fr8
    fmac fr0,fr6,fr10
    fmac fr0,fr5,fr9
    fmov.s fr10,@-r2
    fmov.s fr9,@-r2
    fmov.s fr8,@-r2
    bf aloop
next:
    add #1,r0
    cmp/eq r0,r7
    bf matrix
    rts
    nop
    .org %d
"""


def patches(src=None):
    """[(RAM address, words)]: the two routines in their places, each up to its literal (src: another source, for the
    tests' mutants)"""
    src = src or SRC
    out = []
    for (at, lit, end), load in ((SKIN12, LOAD12), (SKIN16, LOAD16)):
        w = sh4asm.assemble(src % (load, lit), at, {'first': lit})
        if at + 2 * len(w) != lit:
            raise ValueError('the routine at %08X does not fit: %d of %d bytes' % (at, 2 * len(w), lit - at))
        out.append((at, w))
    return out


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %d bytes' % (at, 2 * len(w)))
