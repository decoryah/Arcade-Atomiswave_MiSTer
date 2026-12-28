#!/usr/bin/env python3
"""bass_light.py (2026-12-28): Sega Bass Fishing Challenge's vertex lighting routine (0x8C02FF10, called from
0x8C01E334 through the literal word at 0x8C01E370), most of the game's CPU work in play: for each vertex of a block
(r4: count, source, a cache-line pointer, a store-queue output; r5 the viewport) it moves the position and the normal by
XMTRX (FTRV), lights the normal by up to the lamps of the table at 0x8C1E29D0 (a mask at +0, three bits a lamp:
present, point, last; 32-byte lamps from +16: a direction or a position, range squared, a threshold, a colour), and
sends -z, x and y on the screen, 1 / -z, 1.0 and the colour through a store queue (OCBI on the line, then PREF), and
counts the vertices with 1.0 > -z (r0).

The core's FPU runs one operation at a time beside the integer pipe (FIPR 10 clocks, FTRV 13, FSRRA 39-47 in a divider
that FIPR and FTRV wait for), and the original walks the mask with ROTR and branches for each lamp of each vertex, and
works out every point lamp's 1 / distance (FSRRA) whether the lamp reaches the vertex or not: 324 of the core's clocks
a vertex in play (Flycast trace of a fishing scene, the core's CPU bench), the next lamp's loads waiting for the unused
FSRRA. In play the lamps are nearly always the set 0x15B (Flycast profile of 2.49 million vertices over 600 fields:
all of them): lamp 0 a point, lamp 1 a point, lamp 2 a direction and the last.

A routine for that set alone, in the room of two library functions the game never calls (0x8C0CD200-0x8C0CD61F; no
word in four whole RAM dumps of play and attract points into 0x8C0CD1F4-0x8C0CD620, no branch from outside reaches it,
and the three Flycast profiles never ran it), and the caller's literal word pointed at it. It reads the mask each call
and leaves any other set, and an output not on a 32-byte block, to the original, untouched, by a jump. For 0x15B it
does the same arithmetic on the same operands in the same roles (FIPR's operands are not interchangeable on the chip,
and its fourth terms are kept: lamp 2's dot product takes lamp 1's |d|^2 times zero, as the original's leftover FR7),
the lamps' sums in the same order (lamp 0, 1, 2), in an order of its own around them: the division for 1 / -z beside
both point lamps' subtractions and the screen's x and y, then the dot products, a point lamp's |d|^2 only when it faces
the vertex (it is used for nothing else) and its 1 / distance (FSRRA) only when the lamp reaches it, both lamps'
tests folded into one branch, the next vertex's FTRV beside the colour's stores. It sends the same words in the same
places, the OCBI before each send as the original, and leaves r0 (the count), r1 (0x8C1E2A40), r2 (0x15B rotated right
by 9), r3-r7, T = 1, PR, FPUL, FPSCR, fr12-fr15 and the stack's words as the original does. It leaves fr0-fr11
otherwise: the caller writes every one before reading it (a scan of its code after the call in two RAM dumps). The
core's CPU bench on 1,500 vertices of play: 214 clocks a vertex, from 325 (1.52 times faster).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

ORIG = 0x8C02FF10                       # the original routine (kept, for every other lamp set)
CALL_LIT = 0x8C01E370                   # the caller's literal word (0x8C02FF10 in the game)
AT = 0x8C0CD200                         # the room: two library functions nothing calls
ROOM_END = 0x8C0CD620
ROOM_CRC = 0xAE2F60D1                   # CRC-32 of the room as the game loads it (the test checks it)
LAMPS = 0x8C1E29D0
MASK = 0x15B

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
        fmov.s @r2+,fr15        ; (P's fourth is not used)
        add #20,r1              ; lamp 1
        mov.l @(l_l0w3,pc),r2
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
        fmov.s @r2+,fr15        ; lamp 0's range
        fmov.s @r1+,fr13        ; lamp 1's range
        add #24,r5
        pref @r5                ; the vertex after the next
        add #-24,r5
        add #16,r1              ; lamp 2
        mov #0,r2
        fcmp/gt fr7,fr11        ; d0 . N > 0: lamp 0 faces the vertex
        fmov fr11,fr12
        fldi0 fr11
        fipr fv0,fv8            ; d1 . N
        bt face0
        add #20,r1
        fmov.s @r1+,fr4         ; lamp 2's colour
        fmov.s @r1+,fr5
        fmov.s @r1+,fr6
        add #-32,r1
        fcmp/gt fr3,fr11        ; d1 . N > 0
        fipr fv0,fv0            ; |d1|^2
        movt r0
lamp1:
        fmov fr11,fr14
        fldi0 fr11
        fmov.s @r1+,fr0         ; lamp 2's direction
        fmov.s @r1+,fr1
        fmov.s @r1+,fr2
        fcmp/gt fr3,fr13        ; range > |d1|^2
        fipr fv0,fv8            ; lamp 2 . N (FR3 |d1|^2, as the original's leftover FR7)
        rotcl r0
        fldi0 fr8
        fldi0 fr9
        fldi0 fr10
        cmp/eq #3,r0
        bt in1                  ; lamp 1 reaches the vertex
        tst r2,r2
        bf only0                ; lamp 0 does
        fcmp/gt fr11,fr8        ; 0 > lamp 2 . N: lit
        fmov fr11,fr0
        fneg fr0
        bf store
        fmac fr0,fr4,fr8
        fmac fr0,fr5,fr9
        fmac fr0,fr6,fr10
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
face0:
        fcmp/gt fr3,fr11        ; d1 . N > 0
        fipr fv4,fv4            ; |d0|^2
        movt r0
        add #20,r1
        fmov.s @r1+,fr4         ; lamp 2's colour
        fmov.s @r1+,fr5
        fmov.s @r1+,fr6
        add #-32,r1
        fcmp/gt fr7,fr15        ; range > |d0|^2
        fipr fv0,fv0            ; |d1|^2
        bra lamp1
        movt r2
only0:
        fcmp/gt fr11,fr8        ; lit
        movt r1
        mov.l @(l_l0w4,pc),r0   ; lamp 0's threshold and colour
        fmov.s @r0+,fr2
        fmov.s @r0+,fr4
        fmov.s @r0+,fr5
        fmov.s @r0+,fr6
        fmov fr7,fr1
        fsrra fr1               ; 1 / |d0|
        fmov fr12,fr0
        fmul fr1,fr0            ; (d0 . N) / |d0|
        fcmp/gt fr2,fr7         ; |d0|^2 > threshold
        fmul fr1,fr1
        bf o0
        fmul fr2,fr0
        fmul fr1,fr0
o0:     fmac fr0,fr4,fr8
        fmac fr0,fr5,fr9
        bra lamp2r
        fmac fr0,fr6,fr10
in1:
        fcmp/gt fr11,fr8        ; lit
        movt r1
        tst r2,r2
        bf both
        mov.l @(l_l1w4,pc),r0   ; only lamp 1
        fmov.s @r0+,fr2
        fmov.s @r0+,fr4
        fmov.s @r0+,fr5
        fmov.s @r0+,fr6
        fmov fr3,fr1
        fsrra fr1               ; 1 / |d1|
        fmov fr14,fr0
        fmul fr1,fr0
        fcmp/gt fr2,fr3
        fmul fr1,fr1
        bf o1
        fmul fr2,fr0
        fmul fr1,fr0
o1:     fmac fr0,fr4,fr8
        fmac fr0,fr5,fr9
        bra lamp2r
        fmac fr0,fr6,fr10
both:
        mov.l @(l_l0w4,pc),r0   ; lamp 0
        fmov.s @r0+,fr2
        fmov.s @r0+,fr4
        fmov.s @r0+,fr5
        fmov.s @r0+,fr6
        fmov fr7,fr1
        fsrra fr1               ; 1 / |d0|
        fmov fr12,fr0
        fmul fr1,fr0
        fcmp/gt fr2,fr7
        fmul fr1,fr1
        bf b0
        fmul fr2,fr0
        fmul fr1,fr0
b0:     fmov fr3,fr1
        fsrra fr1               ; lamp 1's, beside lamp 0's sums
        fmac fr0,fr4,fr8
        fmac fr0,fr5,fr9
        fmac fr0,fr6,fr10
        mov.l @(l_l1w4,pc),r0   ; lamp 1
        fmov.s @r0+,fr2
        fmov.s @r0+,fr4
        fmov.s @r0+,fr5
        fmov.s @r0+,fr6
        fmov fr14,fr0
        fmul fr1,fr0
        fcmp/gt fr2,fr3
        fmul fr1,fr1
        bf b1
        fmul fr2,fr0
        fmul fr1,fr0
b1:     fmac fr0,fr4,fr8
        fmac fr0,fr5,fr9
        fmac fr0,fr6,fr10
lamp2r:
        mov.l @(l_lamp2c,pc),r0
        fmov.s @r0+,fr4         ; lamp 2's colour again
        fmov.s @r0+,fr5
        fmov.s @r0+,fr6
        tst r1,r1
        bf lit2r
        bra store
        nop
lit2r:  fmov fr11,fr0
        fneg fr0
        fmac fr0,fr4,fr8
        fmac fr0,fr5,fr9
        bra store
        fmac fr0,fr6,fr10
        .align 4
l_tab:  .long 0x8C1E29D0
l_mask: .long 0x15B
l_orig: .long 0x8C02FF10
l_lamp0:
        .long 0x8C1E29E0
l_l0w3: .long 0x8C1E29EC
l_lamp2c:
        .long 0x8C1E2A34
l_l0w4: .long 0x8C1E29F0
l_l1w4: .long 0x8C1E2A10
l_r1end:
        .long 0x8C1E2A40
l_r2end:
        .long 0xAD800000
"""


def patches(game='basschal', src=SRC):
    """[(RAM address, words)]: the routine in the room, and the caller's literal word pointed at it"""
    w = sh4asm.assemble(src, AT)
    if AT + 2 * len(w) > ROOM_END:
        raise ValueError('%d bytes, the room has %d' % (2 * len(w), ROOM_END - AT))
    return [(AT, w), (CALL_LIT, [AT & 0xFFFF, AT >> 16])]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %d words' % (at, len(w)))
