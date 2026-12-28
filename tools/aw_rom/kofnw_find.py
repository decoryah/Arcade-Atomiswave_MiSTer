#!/usr/bin/env python3
"""kofnw_find.py (2026-12-28): The King of Fighters NeoWave's search of a table of 24-byte entries (0x8C01C310: r4 the
key; the table's address in the word at 0x8C3028CC and its entry count in the next one; returns in r0 the index of
the first entry whose object (the pointer at +12, skipped when 0) has the key as its first word, or -1). Its loop
works the entry's address out again from the index (times 24: seven dependent shifts and adds), so 18 instructions
and two taken branches an entry. When the game loads its attract's fights it registers some 5,300 objects, each
searched for in a table of 7,700 entries: about 300 fields at 6.2M core clocks a field (Flycast profile, 2026-12-28),
this routine 29% of them.

Rewritten in its place: the entry's offset kept (24 added in the delay slot of the loop's branch), 13 instructions and
one taken branch an entry, 9 for an empty one. It makes the same reads in the same order as the original (the table's
address and the count again for every entry, the object pointer twice), so it finds the same entry even if another
thread changed the table during the search; it writes nothing and leaves every register and T as the original did
(r2 the count or the key, r3 and r6 the last object pointer and entry read, r5 the index, r7 the count's address)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = 0x8C01C310
SIZE = 0x38                             # the routine, to the next one's start (0x8C01C348)
LIT_TAB = 0x8C01C454                    # its literal word holding 0x8C3028CC (the table's address; the count follows)

# the original (the tests compare against it, the converter checks it is there)
ORIG = (0xD751, 0xD050, 0xA012, 0xE500, 0x6653, 0x4600, 0x6353, 0x363C, 0x6202, 0x4608, 0x4600, 0x362C, 0x5363,
        0x2338, 0x8905, 0x5363, 0x6232, 0x3240, 0x8B01, 0x000B, 0x6053, 0x7501, 0x6272, 0x3523, 0x8BEA, 0xE0FF,
        0x000B, 0x0009)

SRC = """
        mov.l @(lt,pc),r7       ; 0x8C3028CC: the table's address, the count after it
        mov #-24,r0             ; the entry's offset (24 added before the first)
        bra test
        mov #0,r5
lp:     mov.l @r7,r6            ; the table, read for every entry as the original does
        add r0,r6               ; the entry
        mov.l @(12,r6),r3
        tst r3,r3
        bt nx                   ; no object
        mov.l @(12,r6),r3       ; read again, as the original
        mov.l @r3,r2
        cmp/eq r4,r2
        bt found
nx:     add #1,r5
test:   mov.l @(4,r7),r2        ; the count, read for every entry as the original does
        cmp/ge r2,r5
        bf/s lp
        add #24,r0
        add #4,r7               ; the count's address, as the original left r7; T 1 (the cmp/ge's)
        rts
        mov #-1,r0
found:  add #4,r7               ; T 1 (the cmp/eq's)
        rts
        mov r5,r0
        nop
        nop
        nop
        nop
"""


def patches(game='kofnw'):
    """[(RAM address, words)]: the routine in its place"""
    w = sh4asm.assemble(SRC, AT, {'lt': LIT_TAB})
    if 2 * len(w) != SIZE:
        raise ValueError('%d of %d bytes' % (2 * len(w), SIZE))
    return [(AT, w)]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %s' % (at, ' '.join('%04X' % x for x in w)))
