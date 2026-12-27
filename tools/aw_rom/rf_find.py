#!/usr/bin/env python3
"""rf_find.py (2026-12-27): the Rumble Fishes' search of a list of 68-byte entries (The Rumble Fish's 0x8C017C1A, its
list's address and count in the words at 0x8C261550 and 0x8C261554) for the entry whose first word is the key r12,
remembering the first free one (first word -1) on the way: 18 instructions an entry, 21 before a free one is found
(the entry's address worked out again from its index with shifts and adds each time). About 4% of The Rumble Fish's
work in its attract, some 600 entries five times a field (Flycast profile, 2026-12-27).

The loop rewritten in its place (the 32 instructions from +0x18 to +0x58, where the routine goes on with what it
found): the entry's offset kept in r0 (68 added an entry), and once a free entry is known (r6 not negative) the free
test skipped: 13 instructions an entry, 15 before. It reads the list's address and count from memory each entry as
the loop did, and leaves every register the code after it reads as the loop left it (r2, r3, r4, r5, r6, T; r0 is
set again there, 64 on the way to the found entry, r6 at the end); an entry found goes on as before (its count at +64
raised, 1 returned). r6 is the free entry's index or -1, so not negative once one is found as long as the list is
shorter than 2^31 entries."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

FN = {'rumblef': 0x8C017C1A, 'rumblef2': 0x8C01F50A, 'rumblefp': 0x8C017C1A, 'rumblf2p': 0x8C01EF22}
FROM, TO = 0x18, 0x58                   # the loop and its set-up: after the key's range test, to the code after it

SRC = """
        mov.l @(lst,pc),r7      ; the word holding the list's address
        mov #-1,r6              ; no free entry yet
        mov.l @(cnt,pc),r14     ; the word holding the count
        mov #0,r4
        bra chk
        mov #0,r0               ; the entry's offset
found:  mov #64,r0
        mov.w @(r0,r5),r3
        add #1,r3
        bra ret
        mov.w r3,@(r0,r5)
        nop
        nop
        nop
        nop
        nop
lp:     mov.l @r7,r2
        mov r0,r5
        add r2,r5
        mov.l @r5,r3
        cmp/eq r12,r3
        bt found
        cmp/pz r6               ; a free entry known already
        bt next
        cmp/eq r6,r3            ; (r6 -1 here) a free one?
        bf next
        mov r4,r6
next:   add #1,r4
        add #68,r0
chk:    mov.l @r14,r2
        cmp/hs r2,r4
        bf lp
"""


def patches(game):
    """[(RAM address, words)]: the loop in its place"""
    fn = FN[game]
    known = {'lst': fn + 0x152, 'cnt': fn + 0x14E, 'ret': fn + 0x11C}
    w = sh4asm.assemble(SRC, fn + FROM, known)
    if 2 * len(w) != TO - FROM:
        raise ValueError('%s: %d of %d bytes' % (game, 2 * len(w), TO - FROM))
    return [(fn + FROM, w)]


if __name__ == '__main__':
    for at, w in patches('rumblef'):
        print('%08X: %s' % (at, ' '.join('%04X' % x for x in w)))
