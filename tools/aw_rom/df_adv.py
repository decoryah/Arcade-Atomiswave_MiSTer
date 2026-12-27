#!/usr/bin/env python3
"""df_adv.py (2026-12-28): Demolish Fist's helper that moves a buffer pointer on by one vertex (0x8C0F0F6C): it
reads the vertex mode (the halfword at 0x8C2BD0C8), adds 8, 16, 24 or 32 bytes for modes 1-4 to the pointer at
0x8C2BD090 (nothing for other modes), and when the word 24 bytes after it is not zero goes on to 0x8C0EACD0 with r4 0
(a tail call). A loop of the game's (0x8C09D0E2) calls it about 3,300 times a field; with that loop it is about 6.7%
of the game's CPU work in its heaviest attract stretch (Flycast profile, 2026-12-27). Mode 2 is the one the game
uses; it went through a chain of compares and three taken branches before the return.

Rewritten in its place: mode 2 first, with no taken branch but the return (14 instructions, from 17); the other modes
after it as before. The same reads (the mode, then the pointer, then the word after it), the same write, the same
registers and T at the return or the tail call (r0 the mode, r3 the mode's address, r4 the pointer's or 0, r5 the
word read last, r2 the tail call's address), so its callers see no difference but the time. The same helper is in
four other games, but there it is called little."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = {'demofist': 0x8C0F0F6C}
SIZE = 0x3E                             # to the pad word before its literal pool (0x8C0F0FAA)

ORIG = (0xD310, 0xD40F, 0x6031, 0x600D, 0x8801, 0x8D08, 0x6542, 0x8802, 0x8907, 0x8803, 0x8907, 0x8804,
        0x8907, 0xA008, 0x0009, 0xA005, 0x7508, 0xA003, 0x7510, 0xA001, 0x7518, 0x7520, 0x2452, 0x5546,
        0x2558, 0x8902, 0xD204, 0x422B, 0xE400, 0x000B, 0x0009)

SRC = """
        mov.l @(lmode,pc),r3    ; the mode's address
        mov.l @(lptr,pc),r4     ; the pointer's
        mov.w @r3,r0
        mov.l @r4,r5
        extu.w r0,r0
        cmp/eq #2,r0
        bf other
        add #16,r5
st:     mov.l r5,@r4
fl:     mov.l @(24,r4),r5
        tst r5,r5
        bf cb
        rts
        nop
other:  cmp/eq #1,r0
        bt m1
        cmp/eq #3,r0
        bt m3
        cmp/eq #4,r0
        bf fl                   ; another mode: the pointer as it was, not written
        bra st
        add #32,r5
m1:     bra st
        add #8,r5
m3:     bra st
        add #24,r5
cb:     mov.l @(lcb,pc),r2
        jmp @r2
        mov #0,r4
        nop
        nop
"""


def patches(game):
    """[(RAM address, words)]: the helper in its place"""
    at = AT[game]
    known = {'lptr': at + 0x40, 'lmode': at + 0x44, 'lcb': at + 0x48}
    w = sh4asm.assemble(SRC, at, known)
    if 2 * len(w) != SIZE:
        raise ValueError('%s: %d of %d bytes' % (game, 2 * len(w), SIZE))
    return [(at, w)]


if __name__ == '__main__':
    for at, w in patches('demofist'):
        print('%08X: %s' % (at, ' '.join('%04X' % x for x in w)))
