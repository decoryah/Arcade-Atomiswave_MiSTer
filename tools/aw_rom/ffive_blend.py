#!/usr/bin/env python3
"""ffive_blend.py (2026-12-28): Force Five's vertex blend routine (0x8C07A670, called through the literal word at
0x8C06A628 by the same dispatcher as the lighting routine of ffive_light.py), rewritten for the lamp set the game
uses, the same results bit for bit, as a cartridge patch of the prototype (awproto.py's BLEND_RUNS).

The routine (r4: the count, the items, the entries, a word, then the viewport: x and y scales, x and y offsets; r5:
the mode in bits 8-15) takes each item (28 bytes: a position, a normal and a word: a weight in its high half, an
entry in its low half, signed, 32 bytes an entry) through XMTRX (FTRV: the position with 1.0, the normal with 0.0)
and the weight (w = the high half as a float times 1 / 255, the word at 0x8C07A828). Mode 0 writes the entry: the
position and the normal times w, and the two FTRVs' fourth terms (one pass of a vertex skinned by two bones). Modes
2 and above add w times the position and the normal to the entry's (FMAC), light the blended normal by the lamps of
the table at 0x8C1673D0 (the same table and the same loop as ffive_light.py's routine: a mask at +0, three bits a
lamp, 32-byte lamps from +16) and write the entry over: z, x and y on the screen, 1 / z, 1.0 and the colour, and
count the items with 1.0 > z (r0). Mode 1 adds without the lamps (never seen in play).

In play, half the items are mode 0 and half mode 2 with the lamps 0xA49 (four directional lamps, the last the
fourth), 1,434 items a field. The original takes 322.6 of the core's clocks a mode-2 item (the core's CPU bench, a
call of 147 items from a trace of play), about 6% of the game's time with its mode-0 items: each FMAC of the blend
waits for its load and each move for its FMAC, and the lamp loop walks the mask with ROTR and branches for each
lamp, its compare waiting for the lamp's dot product (FIPR) and the branch for the compare. The rewrite does the
blend's six FMACs back to back beside the loads, the four dot products back to back with each lamp's compare in the
next one's shadow (ffive_light.py's lamp code), and the division for 1 / z beside the colour's sums: 242.5 clocks a
mode-2 item on the same call, 1.33 times as fast (about 1.2% of the game's time saved). Prefetching the next item or
its entry was tried and is slower.

It reads the mode and the mask each call and leaves mode 0, mode 1 and any other lamp set to the original,
untouched, by a jump (r0 and T are all it changes before that, and the original writes both before reading them).
For mode 2 and up with 0xA49 it does the same arithmetic on the same operands in the same roles (FIPR's operands
are not interchangeable on the chip, and its fourth terms are kept: the first lamp of the first item takes the
caller's FR7 times zero, as the original), the lamps' sums in the same order; its memory accesses for an item are
the original's (the item, the entry, the lamps, then the entry's eight stores), each item's after the item before's
stores, so items naming the same entry, or arrays that overlap, give the same results. It leaves r0 (the count), r1
(0x8C167460), r2 (0xA49 rotated right by 12), r3-r7, T = 1, PR, FPUL (the last weight), FPSCR, fr12-fr15 and the
stack's words as the original does; fr0-fr11 otherwise: the caller writes every one before reading it (as for
ffive_light.py, the same caller). It drops the original's prefetches (the entry and each lamp). It assumes, as
ffive_light.py does, that no entry is the lamp table's mask (the original reads the mask again for each item).

The room: the program's function at 0x8C033FD6-0x8C0343B3, which nothing calls (no word in six whole RAM dumps of
play and attract points into it, no branch or PC-relative load from outside reaches it but two words of its first
literal pool, 0x8C034080-0x8C034087, kept, and the Flycast profiles never ran it), from the word after that pool.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

ORIG = 0x8C07A670                       # the original routine (kept, for mode 0, mode 1 and every other lamp set)
CALL_LIT = 0x8C06A628                   # the caller's literal word (0x8C07A670 in the game)
AT = 0x8C034088                         # the room: a function nothing calls, after the pool words read from outside
ROOM_LO = 0x8C034088
ROOM_END = 0x8C0343B4                   # the function's end (its last pool, after it, kept)
ROOM_CRC = 0x3961110F                   # CRC-32 of 0x8C034088-0x8C0343B3 as the game loads it (the test checks it)
LAMPS = 0x8C1673D0
MASK = 0xA49

SRC = """
entry:
        mov r5,r0
        shlr8 r0
        tst #0xFE,r0            ; the mode (r5 bits 8-15): 0 or 1 to the original
        bt orig
        mov.l @(l_tab,pc),r0    ; the lamp table's mask
        mov.l @r0,r0
        xor #0x49,r0
        tst #0xFF,r0
        bf orig
        shlr8 r0
        cmp/eq #10,r0           ; 0xA49
        bt fast
orig:
        mov.l @(l_orig,pc),r0   ; any other: the original routine
        jmp @r0
        nop
fast:
        fmov.s fr15,@-r15       ; the original's frame
        fmov.s fr14,@-r15
        fmov.s fr13,@-r15
        fmov.s fr12,@-r15
        mov.l r11,@-r15
        mov.l r10,@-r15
        mov.l r9,@-r15
        mov.l r8,@-r15
        mov.l @r4+,r3           ; the count
        mov.l @r4+,r7           ; the items
        mov.l @r4+,r6           ; the entries
        add #4,r4               ; the viewport
        shlr8 r5
        extu.b r5,r5            ; the mode, as the original leaves r5
        mov #0,r8
        mov.l @(l_k,pc),r11     ; 1 / 255 (the original's word)
        mov.l @(l_lamp0,pc),r1
loop:
        fmov.s @r7+,fr12        ; the item's position
        fmov.s @r7+,fr13
        fmov.s @r7+,fr14
        fldi1 fr15
        ftrv xmtrx,fv12         ; P
        fmov.s @r7+,fr8         ; its normal
        fmov.s @r7+,fr9
        fmov.s @r7+,fr10
        fldi0 fr11
        mov.l @r7+,r9           ; the weight (high half), the entry (low half, signed)
        exts.w r9,r10
        shlr16 r9
        lds r9,fpul
        fmov.s @r11,fr1
        float fpul,fr0
        shll2 r10
        shll2 r10
        fmul fr1,fr0            ; w
        shll r10
        ftrv xmtrx,fv8          ; N
        add r6,r10              ; the entry
        fmov.s @r10+,fr1        ; its position
        fmov.s @r10+,fr2
        fmov.s @r10+,fr3
        add #4,r10
        fmac fr0,fr12,fr1       ; the position blended: w P + the entry's
        fmov.s @r10+,fr4        ; its normal
        fmov.s @r10+,fr5
        fmac fr0,fr13,fr2
        fmov.s @r10+,fr6
        add #4,r10              ; the entry's end, for the stores
        fmac fr0,fr14,fr3
        mov r1,r2
        fmac fr0,fr8,fr4        ; the normal blended
        fmac fr0,fr9,fr5
        fmac fr0,fr10,fr6
        fmov fr4,fr8
        fmov.s @r2+,fr4         ; lamp 0's direction
        fmov fr5,fr9
        fmov.s @r2+,fr5
        fmov fr6,fr10
        fmov.s @r2+,fr6
        add #20,r2
        fldi0 fr11              ; N's fourth term, once the FTRV has written it
        fldi1 fr0
        fcmp/gt fr3,fr0         ; 1.0 > z: counted
        fipr fv4,fv8            ; lamp 0 . N (FR7 the caller's on the first, then 0, as the original)
        movt r0
        add r0,r8
        fldi0 fr7
        fmov.s @r2+,fr4         ; lamp 1's
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        add #20,r2
        fmov fr11,fr12          ; d0
        fldi0 fr11
        fcmp/gt fr12,fr7        ; 0 > d0: lamp 0 lights the vertex
        fipr fv4,fv8            ; lamp 1 . N
        movt r0
        fmov.s @r2+,fr4         ; lamp 2's
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        add #20,r2
        fmov fr11,fr13          ; d1
        fldi0 fr11
        fcmp/gt fr13,fr7
        fipr fv4,fv8            ; lamp 2 . N
        rotcl r0
        fmov.s @r2+,fr4         ; lamp 3's
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        fmov fr11,fr14          ; d2
        fldi0 fr11
        fcmp/gt fr14,fr7
        fipr fv4,fv8            ; lamp 3 . N
        rotcl r0
        fldi0 fr8               ; the sums
        fldi0 fr9
        fldi0 fr10
        fldi1 fr15
        mov r1,r2
        add #20,r2              ; lamp 0's colour
        fcmp/gt fr11,fr7        ; 0 > d3
        fdiv fr3,fr15           ; 1 / z, beside the sums
        fmov.s @r4+,fr4         ; the viewport's x and y scales
        fmov.s @r4+,fr5
        fmul fr4,fr1            ; x scaled
        rotcl r0                ; lit: lamp 0 bit 3 ... lamp 3 bit 0
        fmul fr5,fr2            ; y scaled
        tst #8,r0
        bt s0
        fmov fr12,fr0
        fmov.s @r2+,fr4
        fneg fr0
        fmov.s @r2+,fr5
        fmac fr0,fr4,fr8
        fmov.s @r2+,fr6
        fmac fr0,fr5,fr9
        add #-12,r2
        fmac fr0,fr6,fr10
s0:     add #32,r2
        tst #4,r0
        bt s1
        fmov fr13,fr0
        fmov.s @r2+,fr4
        fneg fr0
        fmov.s @r2+,fr5
        fmac fr0,fr4,fr8
        fmov.s @r2+,fr6
        fmac fr0,fr5,fr9
        add #-12,r2
        fmac fr0,fr6,fr10
s1:     add #32,r2
        tst #2,r0
        bt s2
        fmov fr14,fr0
        fmov.s @r2+,fr4
        fneg fr0
        fmov.s @r2+,fr5
        fmac fr0,fr4,fr8
        fmov.s @r2+,fr6
        fmac fr0,fr5,fr9
        add #-12,r2
        fmac fr0,fr6,fr10
s2:     add #32,r2
        tst #1,r0
        bt s3
        fmov fr11,fr0
        fmov.s @r2+,fr4
        fneg fr0
        fmov.s @r2+,fr5
        fmac fr0,fr4,fr8
        fmov.s @r2+,fr6
        fmac fr0,fr5,fr9
        fmac fr0,fr6,fr10
s3:
        fmov.s @r4+,fr6         ; the viewport's x and y offsets
        fmov.s @r4+,fr4
        add #-16,r4
        fmov fr15,fr0           ; 1 / z
        fmac fr0,fr2,fr4        ; y on the screen
        fmac fr0,fr1,fr6        ; x
        fldi1 fr5
        fmov.s fr10,@-r10       ; +28, +24, +20: the colour
        fmov.s fr9,@-r10
        fmov.s fr8,@-r10
        fmov.s fr5,@-r10        ; +16: 1.0
        fmov.s fr0,@-r10        ; +12: 1 / z
        fmov.s fr4,@-r10        ; +8: y
        fmov.s fr6,@-r10        ; +4: x
        fmov.s fr3,@-r10        ; +0: z
        dt r3
        bt last
        bra loop
        nop
last:
        mov r8,r0
        mov.l @r15+,r8
        mov.l @r15+,r9
        mov.l @r15+,r10
        mov.l @r15+,r11
        fmov.s @r15+,fr12
        fmov.s @r15+,fr13
        fmov.s @r15+,fr14
        mov.l @(l_r1end,pc),r1
        mov.l @(l_r2end,pc),r2
        rts
        fmov.s @r15+,fr15
        .align 4
l_tab:  .long 0x8C1673D0
l_orig: .long 0x8C07A670
l_k:    .long 0x8C07A828
l_lamp0:
        .long 0x8C1673E0
l_r1end:
        .long 0x8C167460
l_r2end:
        .long 0xA4900000
"""


def patches(game='ffivep', src=SRC):
    """[(RAM address, words)]: the routine in the room, and the caller's literal word pointed at it"""
    w = sh4asm.assemble(src, AT)
    if AT + 2 * len(w) > ROOM_END:
        raise ValueError('%d bytes, the room has %d' % (2 * len(w), ROOM_END - AT))
    return [(AT, w), (CALL_LIT, [AT & 0xFFFF, AT >> 16])]


def awproto_runs():
    """the patches as awproto.py's BLEND_RUNS: (program offset from 0x8C010000, the bytes in hex)"""
    return [(at - 0x8C010000, b''.join(struct.pack('<H', x) for x in w).hex()) for at, w in patches()]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %d words' % (at, len(w)))
