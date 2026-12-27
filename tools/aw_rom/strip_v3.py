#!/usr/bin/env python3
"""strip_v3.py (2026-12-27): the strip library's routine that takes lit vertices to screen space ("variant 3"),
rewritten for speed in its place, the same results bit for bit, as a cartridge patch (mkmra.py CART_PATCHES) in the
six games that have it: Dolphin Blue, Demolish Fist, Maximum Speed (where it is the busiest routine, 22% of the work
in Flycast's profile of its attract play), The Rumble Fish, The Rumble Fish 2 and Faster Than Speed. The same 192
bytes in all six (its 186, a NOP, an RTS / NOP stub that stays): no literal pool, no addresses.

The routine (r4: a block of 13 words): the light vector (p[0-2]) into the model's space (FIPR with XMTRX's columns)
and scaled (p[3]); then for each of p[5] vertices of 24 bytes (x, y, z, nx, ny, nz from p[6]): X, Y, Z, W = XMTRX
(x, y, z, 1) (FTRV), q = 1 / Z, intensity I = light . (nx, ny, nz) + c (p[4]) if it is greater than c, else c; out
(X sx q + offx, Y sy q + offy, q, I) (p[9-12]) 16 bytes a vertex to a store-queue address (p[8]), each 32 bytes sent
(PREF) after an OCBI of the cached block (p[7]); returns the count of vertices whose Z is not greater than 1.0.

The game's loop, 39 instructions a vertex, takes 81 of the core's clocks a vertex: FSCHG twice and pair stores, each
store waiting for the FPU, the loads after the FTRV that holds the pipe. The rewrite (37 a vertex) loads the next
vertex while this one's FIPR, FDIV and FMACs run, keeps 1.0 in FR1 for good (FIPR's terms 1-3 in another order, c x
1.0 second: the chip aligns the four products to the largest exponent, cutting the bits below, adds them and rounds
once, so the sum is the same in any order, and only product 0 decides a sign, when two infinities of one sign come;
each operand stays on its side, as the second is Booth-recoded), prefetches two vertices ahead and sends with the same
OCBIs and PREFs at the same addresses after the same stores. On the core's CPU bench Maximum Speed's call of 330
vertices takes 20,185 clocks where the game's takes 26,868 (1.33x). It reads one vertex past the last (24 bytes,
discarded; in main RAM, as every caller's array is). Its registers after a call are the game's but fr0-fr11 (their
callers read none of them first: work/exp/kov/fpscan.py), the stack words below SP the game's. Checked in
work/exp/v3/v3test.py (v3sim.py with the chip's FIPR and FTRV): 23,000 random calls, special values among them, the
same transfers, OCBIs, RAM and registers; Flycast, the six games' attract play with and without it: the same frames.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

# the routine's address in each game
AT = {
    'dolphin': 0x8C31BA84,
    'demofist': 0x8C1069C0,
    'maxspeed': 0x8C13F844,
    'rumblef': 0x8C1EAD64,
    'rumblef2': 0x8C1DC3E4,
    'ftspeed': 0x8C102DA4,
    # the same bytes in these (work/exp/scan/rscan.py, 2026-12-27)
    'kov7sprt': 0x8C25C6B0,
    'rangrmsn': 0x8C0D3EF4,
    'sprtshot': 0x8C16EFE8,
    'rumblefp': 0x8C1CB024,
    'rumblf2p': 0x8C1F2814,
    'kenjup': 0x8C108164,
    'ffivep': 0x8C0797E4,
    'premierp': 0x8C1E26A0,
}
SIZE = 188          # the routine (186 bytes) and the NOP after it; an RTS / NOP stub follows

# fr12-fr15 kept as the game keeps them (the same words at the same places below SP, as pairs); the light into the
# model's space with L in fv0 and XMTRX's columns in fv4, fv8, fv12 (the game's operands, in the game's sides), scaled
# where FIPR left it; in the loop fv12 = (L'x, c, L'y, L'z) and fv0 = (nx, 1.0, ny, nz), FR1 = 1.0 for good; r5 runs
# two vertices ahead for PREF; the depth count by BT/S as the game does it
SRC = """
    fmov.s @r4+,fr0
    fmov.s @r4+,fr1
    fmov.s @r4+,fr2
    fldi0 fr3
    fschg
    .word 0xFFEB        ; fmov dr14,@-r15
    .word 0xFFCB        ; fmov dr12,@-r15
    .word 0xF41C        ; fmov xd0,dr4
    .word 0xF63C        ; fmov xd2,dr6
    fipr fv0,fv4
    .word 0xF85C        ; fmov xd4,dr8
    .word 0xFA7C        ; fmov xd6,dr10
    fipr fv0,fv8
    .word 0xFC9C        ; fmov xd8,dr12
    .word 0xFEBC        ; fmov xd10,dr14
    fipr fv0,fv12
    .word 0xFC49        ; fmov @r4+,dr12: scale, c
    mov.l @r4+,r1
    mov.l @r4+,r3
    mov.l @r4+,r7
    mov.l @r4+,r2
    .word 0xF849        ; fmov @r4+,dr8: sx, sy
    fschg
    fmul fr12,fr7
    fmul fr12,fr11
    fmul fr12,fr15
    fmov fr7,fr12
    fmov fr11,fr14
    fmov.s @r4+,fr10
    fmov.s @r4+,fr11
    mov #0,r0
    mov #0,r6
    fmov.s @r3+,fr4
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fmov.s @r3+,fr0
    fmov.s @r3+,fr2
    fmov.s @r3+,fr3
    fldi1 fr1
    fldi1 fr7
    ftrv xmtrx,fv4
    mov r3,r5
    pref @r5
top:
    fipr fv12,fv0
    fldi1 fr0
    fmov fr10,fr2
    fldi1 fr7
    add #24,r5
    pref @r5
    add #1,r0
    fdiv fr6,fr0
    fcmp/gt fr13,fr3
    fmul fr8,fr4
    bt/s lit
    add #16,r2
    fmov fr13,fr3
lit:
    fcmp/gt fr1,fr6
    fmul fr9,fr5
    bt/s nz
    fmov.s fr3,@-r2
    add #1,r6
nz:
    fmov fr11,fr3
    fmac fr0,fr4,fr2
    fmov.s fr0,@-r2
    fmov.s @r3+,fr4
    fmac fr0,fr5,fr3
    fmov.s @r3+,fr5
    fmov.s @r3+,fr6
    fmov.s @r3+,fr0
    ftrv xmtrx,fv4
    fmov.s fr3,@-r2
    fmov.s fr2,@-r2
    fmov.s @r3+,fr2
    fmov.s @r3+,fr3
    tst #1,r0
    bf/s skip
    dt r1
    ocbi @r7
    add #32,r7
    pref @r2
skip:
    bf/s top
    add #16,r2
    tst #1,r0
    bt even
    ocbi @r7
    pref @r2
even:
    add #-24,r3
    fmov.s @r15+,fr12
    fmov.s @r15+,fr13
    fmov.s @r15+,fr14
    fmov.s @r15+,fr15
    rts
    mov r6,r0
"""


def patches(game='maxspeed', src=None):
    """[(RAM address, words)]: the routine in the game's routine's place"""
    at = AT[game]
    w = sh4asm.assemble(src or SRC, at)
    if 2 * len(w) > SIZE:
        raise ValueError('the routine does not fit: %d of %d bytes' % (2 * len(w), SIZE))
    return [(at, w)]


def p_maxspeed():
    """the bench's entry (work/exp/v3/v3trace.py, v3test.py)"""
    return patches('maxspeed')
