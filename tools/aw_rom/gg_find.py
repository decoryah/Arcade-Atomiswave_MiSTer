#!/usr/bin/env python3
"""gg_find.py (2026-12-28): Guilty Gear X ver. 1.5's search of a table of 68-byte entries (0x8C0D9082: r4 the table,
r5 the entry count, r6 the key; returns in r0 the index of the first entry whose first word is the key, or -1, also
for no table or no entries). Its loop works the entry's address out again from the index with shifts and adds:
13 instructions an entry, two of them taken branches. In the game's heaviest stretch of its attract it is 56% of the
work, some 300 calls a field of about 175 entries each (Flycast profile, 2026-12-27). The same library routine is in
the other Atomiswave games, but there it is 0.5% of the work or less, so only this game gets it.

The routine rewritten in its place (its 24 instructions): the entry's address kept (68 added an entry, in the
delay slot of a decrement-and-branch loop), the entries left counted down: 6 instructions an entry, one taken
branch. It reads the same entries in the same order, writes nothing, and leaves every register and T as the
original did (r1 the last entry read, r2 its first word, r3 and r7 the index and the count or the index, as the
original's loop left them), so callers see no difference but the time."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = {'ggx15': 0x8C0D9082}
SIZE = 0x30                             # the routine, to the next one's start

# the original (the tests compare against it, the converter checks it is there)
ORIG = (0x2448, 0x8912, 0xE700, 0x6373, 0x3352, 0x890E, 0x6173, 0x4108, 0x4108, 0x6373, 0x313C, 0x4108,
        0x314C, 0x6212, 0x3260, 0x8B01, 0x000B, 0x6073, 0x7701, 0x3752, 0x8BF0, 0xE0FF, 0x000B, 0x0009)

SRC = """
        tst r4,r4               ; no table: -1
        bt none
        mov r5,r7               ; the entries left
        mov r5,r3
        tst r5,r5               ; no entries: -1 (r7 and r3 0, as the original left them)
        bt none
        mov r4,r1               ; the entry
lp:     mov.l @r1,r2
        cmp/eq r6,r2
        bt found
        dt r7
        bf/s lp
        add #68,r1
        add #-68,r1             ; not found: the last entry's address, the count,
        mov r5,r7
        add #-1,r3              ; the last index; T 1 (the dt's)
none:   rts
        mov #-1,r0
found:  mov r5,r0               ; T 1 (the cmp/eq's)
        sub r7,r0               ; the index: the count less the entries left
        mov r0,r7
        rts
        mov r0,r3
        nop
"""


def patches(game):
    """[(RAM address, words)]: the routine in its place"""
    at = AT[game]
    w = sh4asm.assemble(SRC, at)
    if 2 * len(w) != SIZE:
        raise ValueError('%s: %d of %d bytes' % (game, 2 * len(w), SIZE))
    return [(at, w)]


if __name__ == '__main__':
    for at, w in patches('ggx15'):
        print('%08X: %s' % (at, ' '.join('%04X' % x for x in w)))
