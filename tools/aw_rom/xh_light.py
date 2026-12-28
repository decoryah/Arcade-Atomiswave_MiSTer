#!/usr/bin/env python3
"""xh_light.py (2026-12-28): Extreme Hunting's vertex lighting routine (0x8C030B44, called from 0x8C01D5C8 through the
literal word at 0x8C01D604), the game's biggest piece of CPU work in play. It is the same hand-written lamp loop as
Sega Bass Fishing Challenge's (bass_light.py), byte for byte but for its lamp table's address (0x8C1FE310): for each
vertex of a block (r4: count, source, a cache-line pointer, a store-queue output; r5 the viewport) it moves the
position and the normal by XMTRX (FTRV), lights the normal by the lamps of the table (a mask at +0, three bits a lamp:
present, point, last; 32-byte lamps from +16: a position or a direction, range squared, a threshold, a colour), sends
-z, x and y on the screen, 1 / -z, 1.0 and the colour through a store queue (OCBI on the line, then PREF), and counts
the vertices with 1.0 > -z (r0).

In play the lamps are the set 0x1DB: three point lamps. For each point lamp of each vertex the original works out
d = lamp - P, d . N and |d|^2 (FIPR), and 1 / |d| (FSRRA, 39-47 of the core's clocks in a divider that FIPR and FTRV
wait for) whether or not the lamp faces the vertex, and walks the mask with ROTR and a branch a lamp.

A routine for that set alone, in the room of a function the game never calls (0x8C07D500-0x8C07DB3F; the function
before it keeps two of its constants at 0x8C07D534-0x8C07D53F, so the room starts at 0x8C07D540; no word in the RAM
dumps of play and attract points into it, no branch from outside reaches it, the Flycast profiles never ran it), and
the caller's literal word pointed at it. It reads the mask each call and leaves any other set, and an output not on a
32-byte block, to the original, untouched, by a jump. For 0x1DB it does the same arithmetic on the same operands in
the same roles (FIPR's operands are not interchangeable on the chip; every fourth term is 0 times 0 as the original's),
the lamps' sums in the same order (lamp 0, 1, 2), in an order of its own around them: the division for 1 / -z beside
the subtractions and the screen's x and y, then the three dot products and squared distances back to back, and a
lamp's 1 / |d| only when it faces and reaches the vertex (it is used for nothing else). It sends the same words in the
same places, the OCBI before each send as the original, and leaves r0 (the count), r1 (0x8C1FE380), r2 (0x1DB rotated
right by 9), r3-r7, T = 1, PR, FPUL, FPSCR, fr12-fr15 and the stack's words as the original does. It leaves fr0-fr11
otherwise: the call's scratch registers, and the caller's loop has no FPU instruction at all. On the core's CPU bench
(a real call of 272 vertices from play, every lamp reaching most of them) 349 clocks a vertex against the original's
397; each lit lamp's 1 / |d| is most of what is left.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

ORIG = 0x8C030B44                       # the original routine (kept, for every other lamp set)
CALL_LIT = 0x8C01D604                   # the caller's literal word (0x8C030B44 in the game)
AT = 0x8C07D540                         # the room: a function nothing calls, after the constants kept before it
ROOM_END = 0x8C07DB40
ROOM_CRC = 0xF16EF3BF                   # CRC-32 of the room as the game loads it (the same in the dumps of play and attract)
LAMPS = 0x8C1FE310
MASK = 0x1DB

SRC = """
entry:
        mov.l @(l_tab,pc),r1    ; the lamp table: its mask at +0
        mov.l @(l_mask,pc),r0
        mov.l @r1,r2
        cmp/eq r0,r2
        bf orig
        mov.l @(12,r4),r0       ; the output: whole store-queue blocks
        tst #31,r0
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
        mov.l r8,@-r15
        mov r5,r8
        mov.l @r4+,r3           ; the count
        mov.l @r4+,r5           ; the vertices: position, normal
        mov.l @r4+,r6           ; the output's cache lines (OCBI)
        mov.l @r4+,r7           ; the output (a store queue)
        mov r8,r4               ; the viewport
        mov #0,r8
        fmov.s @r5+,fr12        ; the first vertex's position
        fmov.s @r5+,fr13
        fmov.s @r5+,fr14
        fldi1 fr15
        ftrv xmtrx,fv12         ; P (the next one's at the end of the loop)
        fmov.s @r5+,fr8         ; the normal
        fmov.s @r5+,fr9
        fmov.s @r5+,fr10
        fldi0 fr11
loop:
        ftrv xmtrx,fv8          ; N
        mov.l @(l_lamp0,pc),r1
        mov r4,r2
        fmov fr14,fr7
        fneg fr7                ; -z
        fldi1 fr0
        add #20,r7
        fmov.s fr0,@-r7         ; +16: 1.0
        fmov.s @r1+,fr4         ; lamp 0's position
        fmov.s @r1+,fr5
        fmov.s @r1+,fr6
        fmov.s @r2+,fr1         ; the viewport
        fmov.s @r2+,fr2
        fcmp/gt fr7,fr0         ; 1.0 > -z: counted
        fdiv fr7,fr0            ; 1 / -z, in the divider beside what follows
        fsub fr12,fr4           ; d0 = lamp 0 - P
        movt r0
        add r0,r8
        fmov.s @r2+,fr3
        fsub fr13,fr5
        fmov.s @r2+,fr15
        add #20,r1              ; lamp 1
        fsub fr14,fr6
        fldi0 fr11
        fmul fr12,fr1           ; the screen's x and y
        fmul fr13,fr2
        fmac fr0,fr2,fr15
        fmov.s fr0,@-r7         ; +12: 1 / -z
        fmac fr0,fr1,fr3
        fmov.s @r1+,fr0         ; lamp 1's position
        fmov.s @r1+,fr1
        fmov.s @r1+,fr2
        fsub fr12,fr0           ; d1 = lamp 1 - P
        fmov.s fr15,@-r7        ; +8: y
        fsub fr13,fr1
        fmov.s fr3,@-r7         ; +4: x
        fmov.s fr7,@-r7         ; +0: -z
        fldi0 fr3
        fsub fr14,fr2
        fldi0 fr7
        fipr fv4,fv8            ; d0 . N
        fipr fv4,fv4            ; |d0|^2 (FR7)
        add #20,r1              ; lamp 2
        fmov.s @r1+,fr15        ; d2 = lamp 2 - P, into FV12 through FR15
        fsub fr12,fr15
        fmov fr15,fr12
        fmov.s @r1+,fr15
        fsub fr13,fr15
        fmov fr15,fr13
        fmov.s @r1+,fr15
        fsub fr14,fr15
        fmov fr15,fr14
        fldi0 fr15
        fmov fr11,fr4           ; d0 . N
        fldi0 fr11
        fipr fv0,fv8            ; d1 . N
        fipr fv0,fv0            ; |d1|^2 (FR3)
        add #24,r5
        pref @r5                ; the vertex after the next
        add #-24,r5
        fmov fr11,fr5           ; d1 . N
        fldi0 fr11
        fipr fv12,fv8           ; d2 . N (FR11)
        fipr fv12,fv12          ; |d2|^2 (FR15)
        fldi0 fr6
        fldi0 fr8               ; the sums
        fldi0 fr9
        fldi0 fr10
        mov.l @(l_l0w3,pc),r1   ; lamp 0's range, threshold, colour
        fmov.s @r1+,fr12
        fcmp/gt fr6,fr4         ; d0 . N > 0: lamp 0 faces the vertex
        bf n0
        fcmp/gt fr7,fr12        ; range > |d0|^2
        bf n0
        fmov fr7,fr1
        fsrra fr1               ; 1 / |d0|
        fmov.s @r1+,fr2
        fmov.s @r1+,fr12
        fmov.s @r1+,fr13
        fmov.s @r1+,fr14
        fmov fr4,fr0
        fmul fr1,fr0            ; (d0 . N) / |d0|
        fcmp/gt fr2,fr7         ; |d0|^2 > threshold
        fmul fr1,fr1
        bf a0
t0:     fmul fr2,fr0
        fmul fr1,fr0
a0:     fmac fr0,fr12,fr8
        fmac fr0,fr13,fr9
        fmac fr0,fr14,fr10
n0:     mov.l @(l_l1w3,pc),r1   ; lamp 1
        fmov.s @r1+,fr12
        fcmp/gt fr6,fr5         ; d1 . N > 0
        bf n1
        fcmp/gt fr3,fr12        ; range > |d1|^2
        bf n1
        fmov fr3,fr1
        fsrra fr1               ; 1 / |d1|
        fmov.s @r1+,fr2
        fmov.s @r1+,fr12
        fmov.s @r1+,fr13
        fmov.s @r1+,fr14
        fmov fr5,fr0
        fmul fr1,fr0
        fcmp/gt fr2,fr3         ; |d1|^2 > threshold
        fmul fr1,fr1
        bf a1
t1:     fmul fr2,fr0
        fmul fr1,fr0
a1:     fmac fr0,fr12,fr8
        fmac fr0,fr13,fr9
        fmac fr0,fr14,fr10
n1:     mov.l @(l_l2w3,pc),r1   ; lamp 2
        fmov.s @r1+,fr12
        fcmp/gt fr6,fr11        ; d2 . N > 0
        bf store
        fcmp/gt fr15,fr12       ; range > |d2|^2
        bf store
        fmov fr15,fr1
        fsrra fr1               ; 1 / |d2|
        fmov.s @r1+,fr2
        fmov.s @r1+,fr12
        fmov.s @r1+,fr13
        fmov.s @r1+,fr14
        fmov fr11,fr0
        fmul fr1,fr0
        fcmp/gt fr2,fr15        ; |d2|^2 > threshold
        fmul fr1,fr1
        bf a2
t2:     fmul fr2,fr0
        fmul fr1,fr0
a2:     fmac fr0,fr12,fr8
        fmac fr0,fr13,fr9
        fmac fr0,fr14,fr10
store:
        dt r3
        bt last
        fmov.s @r5+,fr12        ; the next vertex's position
        fmov.s @r5+,fr13
        fmov.s @r5+,fr14
        fldi1 fr15
        ftrv xmtrx,fv12         ; its P
        add #32,r7
        fmov.s fr10,@-r7        ; +28, +24, +20: the colour
        fmov.s fr9,@-r7
        fmov.s fr8,@-r7
        add #-20,r7
        ocbi @r6
        add #32,r6
        pref @r7                ; sent
        fmov.s @r5+,fr8         ; the next vertex's normal
        fmov.s @r5+,fr9
        fmov.s @r5+,fr10
        fldi0 fr11
        bra loop
        add #32,r7
last:
        add #32,r7
        fmov.s fr10,@-r7
        fmov.s fr9,@-r7
        fmov.s fr8,@-r7
        add #-20,r7
        ocbi @r6
        add #32,r6
        pref @r7
        add #32,r7
        mov r8,r0
        mov.l @r15+,r8
        fmov.s @r15+,fr12
        fmov.s @r15+,fr13
        fmov.s @r15+,fr14
        mov.l @(l_r1end,pc),r1
        mov.l @(l_r2end,pc),r2
        rts
        fmov.s @r15+,fr15
        .align 4
l_tab:  .long 0x8C1FE310
l_mask: .long 0x1DB
l_orig: .long 0x8C030B44
l_lamp0:
        .long 0x8C1FE320
l_l0w3: .long 0x8C1FE32C
l_l1w3: .long 0x8C1FE34C
l_l2w3: .long 0x8C1FE36C
l_r1end:
        .long 0x8C1FE380
l_r2end:
        .long 0xED800000
"""


def patches(game='xtrmhunt', src=SRC):
    """[(RAM address, words)]: the routine in the room, and the caller's literal word pointed at it"""
    w = sh4asm.assemble(src, AT)
    if AT + 2 * len(w) > ROOM_END:
        raise ValueError('%d bytes, the room has %d' % (2 * len(w), ROOM_END - AT))
    return [(AT, w), (CALL_LIT, [AT & 0xFFFF, AT >> 16])]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %d words' % (at, len(w)))
    assert struct.pack('<I', 0x1DB >> 9 | (0x1DB << 23) & 0xFFFFFFFF) == struct.pack('<I', 0xED800000)
