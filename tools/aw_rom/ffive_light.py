#!/usr/bin/env python3
"""ffive_light.py (2026-12-28): Force Five's vertex lighting routine (0x8C07A830, called through the literal word at
0x8C06A624), the same hand-written lamp loop as Sega Bass Fishing Challenge's (bass_light.py): for each vertex of a
block (r4: count, source, a cache-line pointer, a store-queue output, then the viewport) it moves the position and the
normal by XMTRX (FTRV), lights the normal by the lamps of the table at 0x8C1673D0 (a mask at +0, three bits a lamp:
present, point, last; 32-byte lamps from +16: a direction or a position, range squared, a threshold, a colour), and
sends z, x and y on the screen, 1 / z, 1.0 and the colour through a store queue (OCBI on the line, then PREF), and
counts the vertices with 1.0 > z (r0).

The core's FPU runs one operation at a time beside the integer pipe, and the original walks the mask with ROTR and
branches for each lamp of each vertex, its compare waiting for each lamp's dot product (FIPR, 10 clocks) and the
branch for the compare: 241 of the core's clocks a vertex (Flycast trace, the core's CPU bench), four lamps a vertex.
In play the lamps are the set 0xA49: four directional lamps, the last the fourth.

A routine for that set alone, in the room of a function the game never calls (0x8C074656-0x8C0747DB, its literal
pool after it shared with the function before it and kept; no word in six whole RAM dumps of play and attract points
into it, no branch or PC-relative load from outside reaches it, and the Flycast profiles never ran it), and the caller's literal word pointed at it. It reads
the mask each call and leaves any other set, and an output not on a 32-byte block, to the original, untouched, by a
jump. For 0xA49 it does the same arithmetic on the same operands in the same roles (FIPR's operands are not
interchangeable on the chip, and its fourth terms are kept: the first lamp of the first vertex takes the caller's
FR7 times zero, as the original), the lamps' sums in the same order, in an order of its own around them: the four
dot products back to back, each lamp's compare in the next one's shadow, the lit lamps' sums after them beside the
division for 1 / z. It sends the same words in the same places, the OCBI before each send as the original, and
leaves r0 (the count), r1 (0x8C167460), r2 (0xA49 rotated right by 12), r3-r7, T = 1, PR, FPUL, FPSCR, fr12-fr15
and the stack's words as the original does. It leaves fr0-fr11 otherwise: the caller writes every one before reading
it (a scan of its code after the call).
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

ORIG = 0x8C07A830                       # the original routine (kept, for every other lamp set)
CALL_LIT = 0x8C06A624                   # the caller's literal word (0x8C07A830 in the game)
AT = 0x8C074658                         # the room: a function nothing calls
ROOM_LO = 0x8C074656
ROOM_END = 0x8C0747DC                   # its literal pool, from here, is the function before it's too
ROOM_CRC = 0xF18505D6                   # CRC-32 of 0x8C074656-0x8C0747DB as the game loads it (the test checks it)
LAMPS = 0x8C1673D0
MASK = 0xA49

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
        mov.l @r4+,r3           ; the count
        mov.l @r4+,r5           ; the vertices: position, normal
        mov.l @r4+,r6           ; the output's cache lines (OCBI)
        mov.l @r4+,r7           ; the output (a store queue); r4 the viewport
        mov #0,r8
        mov.l @(l_lamp0,pc),r1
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
        mov r1,r2
        fmov.s @r2+,fr4         ; lamp 0's direction
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        add #20,r2
        add #24,r5
        pref @r5                ; the vertex after the next (as the original)
        add #-24,r5
        fldi1 fr0
        fldi0 fr11              ; N's fourth term, once the FTRV has written it
        fcmp/gt fr14,fr0        ; 1.0 > z: counted
        fipr fv4,fv8            ; lamp 0 . N (FR7 the caller's on the first, then 0, as the original)
        movt r0
        add r0,r8
        fldi0 fr7
        fmov.s @r2+,fr4         ; lamp 1's
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        add #20,r2
        fmov fr11,fr1           ; d0
        fldi0 fr11
        fcmp/gt fr1,fr7         ; 0 > d0: lamp 0 lights the vertex
        fipr fv4,fv8            ; lamp 1 . N
        movt r0
        fmov.s @r2+,fr4         ; lamp 2's
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        add #20,r2
        fmov fr11,fr2           ; d1
        fldi0 fr11
        fcmp/gt fr2,fr7
        fipr fv4,fv8            ; lamp 2 . N
        rotcl r0
        fmov.s @r2+,fr4         ; lamp 3's
        fmov.s @r2+,fr5
        fmov.s @r2+,fr6
        fmov fr11,fr3           ; d2
        fldi0 fr11
        fcmp/gt fr3,fr7
        fipr fv4,fv8            ; lamp 3 . N
        rotcl r0
        fldi0 fr8               ; the sums
        fldi0 fr9
        fldi0 fr10
        fldi1 fr15
        mov r1,r2
        add #20,r2              ; lamp 0's colour
        fcmp/gt fr11,fr7        ; 0 > d3
        fdiv fr14,fr15          ; 1 / z, beside the sums
        fmov.s @r4+,fr4         ; the viewport's x and y scales
        fmov.s @r4+,fr5
        fmul fr4,fr12           ; x scaled
        rotcl r0                ; lit: lamp 0 bit 3 ... lamp 3 bit 0
        fmul fr5,fr13           ; y scaled
        tst #8,r0
        bt s0
        fmov fr1,fr0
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
        fmov fr2,fr0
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
        fmov fr3,fr0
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
        fmov.s @r4+,fr2
        add #-16,r4
        fmov fr15,fr0           ; 1 / z
        fmac fr0,fr13,fr2       ; y on the screen
        fmac fr0,fr12,fr6       ; x
        fldi1 fr1
        add #32,r7
        fmov.s fr10,@-r7        ; +28, +24, +20: the colour
        fmov.s fr9,@-r7
        fmov.s fr8,@-r7
        fmov.s fr1,@-r7         ; +16: 1.0
        fmov.s fr0,@-r7         ; +12: 1 / z
        fmov.s fr2,@-r7         ; +8: y
        fmov.s fr6,@-r7         ; +4: x
        fmov.s fr14,@-r7        ; +0: z
        dt r3
        bt last
        fmov.s @r5+,fr12        ; the next vertex's position
        fmov.s @r5+,fr13
        fmov.s @r5+,fr14
        fldi1 fr15
        ftrv xmtrx,fv12         ; its P
        ocbi @r6
        add #32,r6
        pref @r7                ; sent
        fmov.s @r5+,fr8         ; its normal
        fmov.s @r5+,fr9
        fmov.s @r5+,fr10
        fldi0 fr11
        bra loop
        add #32,r7
last:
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
l_tab:  .long 0x8C1673D0
l_mask: .long 0xA49
l_orig: .long 0x8C07A830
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
    """the patches as awproto.py's LIGHT_RUNS: (program offset from 0x8C010000, the bytes in hex)"""
    return [(at - 0x8C010000, b''.join(struct.pack('<H', x) for x in w).hex()) for at, w in patches()]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %d words' % (at, len(w)))
    import awproto
    print('awproto.py\'s LIGHT_RUNS:', 'the same' if awproto.LIGHT_RUNS['T0020M'] == awproto_runs() else 'DIFFERENT')
