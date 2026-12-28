#!/usr/bin/env python3
"""kj_huff.py (2026-12-28): Kenju's Huffman decoder (0x8C065482, called from one place, 0x8C06553E, the first step of
its two-step decompressor; the second, an LZ step at 0x8C0652CC, is left as it is). It has the tree read from the
stream by the game's own builder (0x8C06543E: nodes from 0x100 up, a node's children for a 0 bit at 0x8C17291C + 4n,
for a 1 at 0x8C173118 + 4n), then writes r6 bytes to r4, each found by walking the tree from its root one bit at a
time. Each bit comes from a call of the game's bit reader (0x8C06538A), which keeps the stream's state in memory:
the byte at 0x8C0CA644, how many of its bits are left at 0x8C0CA648 (from its top bit down), the stream pointer at
0x8C173914, the next byte read only when a bit is wanted and none is left.

A single call unpacks a whole asset (424 KB in one seen in the attract), so it is a load time: about 33 of the core's
clocks a bit, most of them the call and the reader's loads and stores. Rewritten in its place: the same tree walk
with the reader's state kept in registers (the byte's bits left at the top of a register, shifted out one at a time)
and written back at the end, the next byte read at the same moments, so the same bytes are written and the reader's
three words, the tree and the stream are left as the original leaves them; a 1 bit's child found by adding the
distance between the two tables to the index. The builder still runs first, as it was. On the core's CPU bench (a
real call's tree and stream): 259 clocks a byte before, 110 now, 2.3 times faster; about half a second less for the
asset above.

The registers the C calling convention keeps (r8-r15, PR, the FPU's, MACH, MACL, GBR) are as the original leaves
them, and T (1); r0-r7 hold other leftovers. The one caller is compiled code that sets what it uses after the call
(checked at 0x8C065542). It uses what the builder leaves: the builder always ends with the game's 8-bit read
(0x8C0653E0), which leaves r1 = the bits left, r3 = minus that, r6 = the stream pointer's address and r7 = the byte's.
It writes fewer words below the stack pointer than the original, where nothing is kept. Assumed, as the caller and
the readers have it: the bits-left word is 0-8 when the tree is read (the caller sets it to 0), and the output does
not overlap the bit reader's two words.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = 0x8C065482                         # the original, rewritten in its place
ROOM_END = 0x8C0654F0                   # its own literal (0x100) and a pad word end here; the pool after is shared
ORIG_CRC = 0x73E6A499                   # CRC-32 of 0x8C065482-0x8C0654EF as the game loads it (checked by the test)
CALLER = 0x8C065542                     # the only return address (one BSR, at 0x8C06553E)
KNOWN = {
    'build': 0x8C06543E,                # the game's tree builder (unchanged)
    'l_src': 0x8C0654F4,                # the shared pool's words: 0x8C173914, the stream pointer's address
    'l_left': 0x8C065500,               # 0x8C17291C
}

SRC = """
entry:  mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        sts.l pr,@-r15
        mov.l @(l_src,pc),r3
        mov r6,r9               ; the bytes to write
        mov r4,r11              ; where
        bsr build               ; the tree, from the stream's start: r0 its root
        mov.l r5,@r3            ; the stream
        mov r0,r5               ; r5: the root
        mov.l @r7,r2            ; the byte
        add #32,r3
        shld r3,r2              ; r2: its bits left, from the top
        add #1,r1               ; r1: the bits left, plus one
        mov #1,r4
        shll8 r4                ; r4: 0x100, the first inner node
        mov.w @(l_7fc,pc),r8    ; r8: from a node's child for a 0 to its child for a 1
        mov.l @(l_left,pc),r10  ; the children for a 0
        tst r9,r9
        bt done
next:   mov r5,r0               ; from the root
        cmp/ge r4,r0
        bf leaf
bit:    dt r1
        bt load                 ; none left: the next byte
got:    shll2 r0
        shll r2                 ; T: the bit
        bf zero
        add r8,r0
zero:   mov.l @(r0,r10),r0      ; the child
        cmp/ge r4,r0
        bt bit                  ; an inner node: one more bit
leaf:   mov.b r0,@r11
        dt r9
        bf/s next
        add #1,r11
done:   add #-1,r1
        mov.l r1,@(4,r7)        ; the bits left
        lds.l @r15+,pr
        mov.l @r15+,r11
        mov.l @r15+,r10
        mov.l @r15+,r9
        rts
        mov.l @r15+,r8
load:   mov.l @r6,r3
        mov #8,r1               ; eight bits (and one)
        mov.b @r3+,r2
        mov.l r3,@r6            ; the stream moved on
        extu.b r2,r3
        mov.l r3,@r7            ; the byte, as the reader keeps it
        shll16 r2
        bra got
        shll8 r2
l_7fc:  .word 0x7FC
"""


def patches(game='kenjup', src=SRC):
    """[(RAM address, words)]: the routine in its place, the rest of its old room as NOPs (only Kenju has it)"""
    assert game == 'kenjup'
    w = sh4asm.assemble(src, AT, KNOWN)
    room = (ROOM_END - AT) // 2
    if len(w) > room:
        raise ValueError('%d words, the room has %d' % (len(w), room))
    return [(AT, w + [0x0009] * (room - len(w)))]


def awproto_runs(src=SRC):
    """the patches as awproto.py's runs: (program offset from 0x8C010000, the bytes in hex)"""
    return [(at - 0x8C010000, b''.join(struct.pack('<H', x) for x in w).hex()) for at, w in patches(src=src)]


if __name__ == '__main__':
    w = sh4asm.assemble(SRC, AT, KNOWN)
    print('%08X: %d words of %d' % (AT, len(w), (ROOM_END - AT) // 2))
    import awproto
    print('awproto.py\'s HUFF_RUNS:', 'the same' if awproto.HUFF_RUNS['T0019M'] == awproto_runs() else 'DIFFERENT')
