#!/usr/bin/env python3
"""rf_flag.py (2026-12-27): a library routine of the Rumble Fishes (the same bytes but for one literal in 21 other
programs, not patched) that clears bit 0 of the first halfword of the 24-byte entry at r4 of a 4,096-entry table (The
Rumble Fish's 0x8C425C30-0x8C43DC30) by comparing every entry's address with r4: 4,096 times round a loop of six
instructions a call. About 9% of The Rumble Fish's CPU clocks in its attract (five calls a field) and 3% of The Rumble
Fish 2's (Flycast profiles, 2026-12-27).

Rewritten without the loop: d = r4 - the table's base is an entry's offset exactly when it is below the table's size
(24 << 12) and a multiple of 24. A long division by 24 in 12 steps (24 << 11 down to 24: the size halved each step)
leaves d's remainder when d is below the size and 24 or more when it is not, so that one test of the remainder does
both. The same memory accesses (the base stored below the stack pointer; at a hit the halfword read and written) and
every register, MACH, MACL and T as the loop leaves them: r1, r5 and r6 the table's end, r3 its size, r7 0xFFFE, r2
the masked halfword after a hit (unchanged else), T 1. 19 instructions in place, 9 in the padding after its literal
pool (+0xA0, 20 bytes) and 3 in the padding before it (+0x8C, 8 bytes): NOPs no branch or PC-relative load reaches
(work/exp/spd27/poolscan.py). About 90 instructions a call instead of about 24,600."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = {'rumblef': 0x8C245D2C, 'rumblef2': 0x8C2373AC, 'rumblefp': 0x8C225FEC, 'rumblf2p': 0x8C24EF8C}
SIZE = 0x26                             # the routine, to the next one
PAD_B, PAD_B_SIZE = 0x8C, 8             # the padding before the literal pool (+0x94: base, size, 0xFFFE)
PAD_C, PAD_C_SIZE = 0xA0, 20            # the padding after it, to the code at +0xB4

MAIN = """
        add #-4,r15
        mov.l @(base,pc),r5
        mov.l @(size,pc),r3
        mov r5,r1
        mov r4,r6
        add r3,r1               ; r1: the table's end
        mov.l r5,@r15           ; as the routine stores it
        sub r5,r6               ; d
        mov #12,r7              ; steps
        bra div
        mov r3,r5               ; the divisor before its first halving: the size
tail:   extu.w r7,r7            ; 0xFFFE (r7 -2 from div)
        bf done                 ; T: the remainder was 0
        mov.w @r4,r2
        and r7,r2
        mov.w r2,@r4
done:   mov r1,r5
        bra fin
        mov r1,r6
"""
PAD_B_SRC = """
fin:    sett
        rts
        add #4,r15
"""
PAD_C_SRC = """
div:    shlr r5                 ; 24 << 11, ..., 24
        cmp/hs r5,r6
        bf/s skip
        dt r7
        sub r5,r6
skip:   bf div
        tst r6,r6
        bra tail
        mov #-2,r7
"""


def patches(game):
    """[(RAM address, words)]: the routine in its place and its two pieces in the paddings"""
    at = AT[game]
    known = {'base': at + 0x94, 'size': at + 0x98, 'fin': at + PAD_B, 'div': at + PAD_C}
    parts = []
    for src, org, room in ((MAIN, at, SIZE), (PAD_B_SRC, at + PAD_B, PAD_B_SIZE), (PAD_C_SRC, at + PAD_C, PAD_C_SIZE)):
        lab = dict(known)
        lab.update(sh4asm.labels_of(MAIN, at))
        lab.update(sh4asm.labels_of(PAD_C_SRC, at + PAD_C))
        lab.update(sh4asm.labels_of(PAD_B_SRC, at + PAD_B))
        w = sh4asm.assemble(src, org, lab)
        if 2 * len(w) > room:
            raise ValueError('%s at %08X: %d of %d bytes' % (game, org, 2 * len(w), room))
        w += [0x0009] * ((room - 2 * len(w)) // 2)
        parts.append((org, w))
    return parts


if __name__ == '__main__':
    for at, w in patches('rumblef'):
        print('%08X: %s' % (at, ' '.join('%04X' % x for x in w)))
