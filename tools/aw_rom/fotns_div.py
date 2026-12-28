#!/usr/bin/env python3
"""fotns_div.py (2026-12-28): Fist of the North Star's routine that turns hundredths into 128ths (0x8C15A722: r4 x,
returns r0 = (x / 100) * 128 + ((x % 100) * 128) / 100, all unsigned). It calls the game's library twice to divide
and once for the remainder (0x8C12100C, 0x8C12117C: 32 steps of ROTCL and DIV1 each), some 230 instructions a call,
and it is called about 1,650 times a field: most of the 39% of the CPU work that the game's division library takes in
its attract (Flycast profile, 2026-12-28: 6.94 million calls of each of the three over 4,200 fields, all with the
divisor 100 and from this routine).

Rewritten in its place: x / 100 is the upper half of x times 0x51EB851F shifted down by 5 (DMULU.L; exact for every
32-bit x, as 0x51EB851F * 100 - 2^37 = 28 and 28 * 2^32 < 2^37), the remainder x less the quotient times 100, and its
128ths the same multiply on the remainder times 128 (under 2^14): 23 instructions, no loop. It returns the same r0
for every x, and leaves r1 (the quotient), r2 (the library's divide address), r3 (the remainder's 128ths), r4, r5
(100), T (the quotient's bit 25, from the original's last shift) and every other register as the original did, and writes nothing above the stack pointer.

Two things it leaves otherwise: MACH and MACL hold the second product (the library's DIV1 steps do not touch them),
and the status register's Q bit is not what the last DIV1 left. Neither is read before it is written again: the game's
code is compiled with MACH and MACL as scratch (1,186 MUL.L and 230 DMULU.L in it, and no saving of them but in its
interrupt code), none of this routine's callers or theirs, five levels up, reads them before writing them, and Q is
read only by DIV1, whose runs begin with DIV0U or DIV0S, which set it. The multiplier is in the literal word that held
the remainder routine's address (0x8C15A824), which only this routine reads."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = 0x8C15A722
SIZE = 0x34                             # the routine, to the next one's start (0x8C15A756)
LIT_M = 0x8C15A824                      # the literal words: the remainder routine's address (now the multiplier)
LIT_DIV = 0x8C15A828                    # and the divide routine's (kept, for r2)
DIV, MOD = 0x8C12100C, 0x8C12117C
M = 0x51EB851F                          # ceil(2^37 / 100)

# the original (the tests compare against it, the converter checks it is there)
ORIG = (0x4F22, 0xD33F, 0x6143, 0xE564, 0x430B, 0x6053, 0x6103, 0x4108, 0x4108, 0xD33C, 0x4108, 0x4100, 0x430B,
        0x6053, 0xD23A, 0x6143, 0x6303, 0x420B, 0x6053, 0x4008, 0x4F26, 0x4008, 0x4008, 0x4000, 0x000B, 0x303C)

SRC = """
        mov.l @(lm,pc),r0       ; 0x51EB851F
        dmulu.l r0,r4           ; x * M
        mov #-5,r2
        sts mach,r1
        mov #100,r5
        shld r2,r1              ; r1 = x / 100
        mul.l r5,r1
        sts macl,r3             ; the quotient times 100
        neg r3,r3
        add r4,r3               ; the remainder (0-99)
        shll8 r3
        shlr r3                 ; times 128
        dmulu.l r0,r3
        mov r1,r0
        shll2 r0
        shll2 r0
        shll2 r0
        shll r0                 ; the quotient times 128 (mod 2^32), T its bit 25, as the original's shifts
        sts mach,r3
        shld r2,r3              ; r3 = (remainder * 128) / 100
        mov.l @(ld,pc),r2       ; r2 as the original left it (the divide routine's address)
        rts
        add r3,r0
        nop
        nop
        nop
"""


def patches(game='fotns'):
    """[(RAM address, words)]: the routine in its place and the multiplier in its literal word"""
    w = sh4asm.assemble(SRC, AT, {'lm': LIT_M, 'ld': LIT_DIV})
    if 2 * len(w) != SIZE:
        raise ValueError('%d of %d bytes' % (2 * len(w), SIZE))
    return [(AT, w), (LIT_M, [M & 0xFFFF, M >> 16])]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %s' % (at, ' '.join('%04X' % x for x in w)))
