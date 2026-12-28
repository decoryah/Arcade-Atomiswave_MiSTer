#!/usr/bin/env python3
"""df_send.py (2026-12-28): Demolish Fist's shape sender (0x8C11A3B8, called from one place, 0x8C0F3590, through a
table of shapes), about a ninth of the game's CPU work in its heaviest attract stretch (Flycast profile). For each strip
of a list (r4: 16-bit words, a count whose sign flips the facing test, then for each vertex an index, u and v; r5 the
vertices, 32 bytes each; r6 the number of strips, and from bit 14 a pad after each record from the third) it tests
each triangle's facing on the screen (the cross product of two edges, times a sign that the word at 0x8C2BC838 and
the count set and that alternates along the strip) and sends the vertices of each run of facing triangles to the
graphics chip, one 32-byte store-queue block a vertex: a command word (0xE0000000, 0xF0000000 for a run's last), the
vertex's words 1-3, u and v times FR4 (from the 16-bit words, FLOAT), its words 4 and 5. Totals are added to
0x8C2BC868 (the vertices sent) and 0x8C2BC864 (the vertices in the list).

The original takes about 116 of the core's clocks a triangle (the core's CPU bench, a real call of 76 strips, 388
triangles): its twelve FPU operations a triangle start back to back on the core's single FPU, each waiting for the
one before, and each vertex's line is prefetched just before its first load. Rewritten in its place: the edge from
the triangle before (its two subtractions, the same operations on the same operands) kept instead of computed again,
the next vertex's index read a triangle ahead so its line is fetched a whole triangle early, the operations spread
among the loads, no FSCHG (the vertex words moved one by one, which takes the core as long as in pairs), and the
vertices sent counted from the output pointer. The facing results are the same bit for bit (the other edge is the
negation of the original's, which changes only the sign of a zero product, and a zero or NaN never faces), so the same
words go to the graphics chip in the same blocks, and the same totals and return value (r0, the output's end). It
takes about 96 clocks a triangle (that call: 49,224 clocks before, 41,340 now, 1.19 times faster); the FPU's
operations, one at a time, are still what bounds it.

The registers the C calling convention keeps (r8-r15, PR, fr12-fr15, FPSCR, the XF bank, MACH, MACL, GBR) and FR4,
FR5 are as the original leaves them; the scratch registers (r1-r7, fr0-fr3, fr6-fr11, FPUL, T) hold other leftovers.
The one caller is compiled code that sets what it uses after the call (checked at 0x8C0F3594). The words below the
stack pointer differ; nothing is kept there. A strip of fewer than three vertices, which would loop four thousand
million times in the original, is not kept.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = 0x8C11A3B8                         # the original, rewritten in its place
ROOM_END = 0x8C11A574                   # its literal pool's end; nothing outside reads or branches inside it
ORIG_CRC = 0x4902C867                   # CRC-32 of 0x8C11A3B8-0x8C11A573 as the game loads it (checked by the test)
CALLER = 0x8C0F3594                     # the only return address seen (Flycast, 3,600 fields of attract and play)

SRC = """
entry:  mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov.l r14,@-r15
        fmov.s fr5,@-r15
        fmov.s fr12,@-r15
        fmov.s fr13,@-r15
        fmov.s fr14,@-r15
        fmov.s fr15,@-r15
        mov.l @(l_flag,pc),r0
        mov.l @r0,r0
        fldi1 fr7               ; FR7: the flag word's sign for the facing test (its top bit)
        shll r0
        bf e1
        fneg fr7
e1:     add #32,r7              ; r7: the end of the next block
        mov.l r7,@-r15          ; @(4,r15): where it started
        mov.l @(l_3fff,pc),r0
        and r6,r0
        mov.l r0,@-r15          ; @r15: the strips left
        mov r0,r3
        add r3,r3               ; the vertices in the list: two a strip, and its triangles
        mov #-13,r0
        shld r0,r6
        mov #6,r0
        and r0,r6               ; the pad, in bytes
        mov.l @(l_cmd,pc),r13
        mov #5,r1
        add #4,r5               ; vertex pointers point at the vertex's word 1 (x)
        mov #4,r0               ; and word 2 (y) is 4 on
        fldi0 fr6
strip:  mov.w @r4+,r8           ; the count; its sign flips the facing test
        mov.w @r4+,r9           ; A: its index, u and v
        mov.w @r4+,r2
        mov.w @r4+,r12
        mov.w @r4+,r10          ; B
        mov.w @r4+,r14
        mov.w @r4+,r0
        mov.w @r4+,r11          ; C's index
        shld r1,r9
        add r5,r9
        pref @r9
        shld r1,r10
        lds r2,fpul
        add r5,r10
        float fpul,fr10         ; A's u and v
        pref @r10
        lds r12,fpul
        shld r1,r11
        float fpul,fr11
        add r5,r11
        lds r14,fpul
        pref @r11
        float fpul,fr12         ; B's
        lds r0,fpul
        mov #4,r0
        float fpul,fr13
        fmov fr7,fr5
        fmul fr4,fr10
        cmp/pz r8
        fmul fr4,fr11
        bt/s s2
        add #-2,r8              ; the triangles
        add #4,r8               ; (a negative count: its size)
        neg r8,r8
        fneg fr5
s2:     fmul fr4,fr12
        add r8,r3
        fmul fr4,fr13
        fmov.s @r9,fr8          ; A's x and y
        fmov.s @(r0,r9),fr9
        fmov.s @r10,fr2         ; B's
        fmov.s @(r0,r10),fr3
        fsub fr2,fr8            ; the first edge: xA - xB, yA - yB
        mov #0,r12              ; no run
        fsub fr3,fr9
vtx:    fmov.s @r10,fr0         ; B's x and y
        fmov.s @r11,fr2         ; C's (fetched a triangle ago)
        fmov.s @(r0,r10),fr1
        fmov.s @(r0,r11),fr3
        fsub fr2,fr0            ; xB - xC
        mov.w @r4+,r2           ; C's u
        lds r2,fpul
        mov.w @r4+,r2           ; and v
        fsub fr3,fr1            ; yB - yC
        add r6,r4               ; the pad
        mov.w @r4+,r14          ; the next vertex: its index, a triangle ahead
        shld r1,r14
        add r5,r14
        fmul fr0,fr9            ; (yA - yB)(xB - xC)
        pref @r14
        fmul fr1,fr8            ; (xA - xB)(yB - yC)
        float fpul,fr14         ; C's u and v
        lds r2,fpul
        fsub fr9,fr8            ; their difference: the original's cross product
        float fpul,fr15
        fmul fr5,fr8            ; times the sign
        fmul fr4,fr14
        fcmp/gt fr8,fr6         ; T: 0 > it, the triangle faces us
        fmul fr4,fr15
        fmov fr1,fr9            ; this edge is the next triangle's first
        fmov fr0,fr8
        bf/s back               ; facing away
        tst r12,r12
        bt newrun               ; not in a run: A first
sendb:  mov.l @(16,r10),r2      ; B: word 5 (an integer move: no wait for the FPU)
        fmov.s @r10+,fr0        ; words 1-4
        fmov.s @r10+,fr1
        fmov.s @r10+,fr2
        fmov.s @r10,fr3
        mov.l r2,@-r7
        fmov.s fr3,@-r7
        fmov.s fr13,@-r7
        fmov.s fr12,@-r7
        fmov.s fr2,@-r7
        fmov.s fr1,@-r7
        fmov.s fr0,@-r7
        mov.l r13,@-r7
        pref @r7
        add #64,r7
        mov #1,r12              ; in a run
tail:   mov r11,r10
        mov r14,r11
        fmov fr14,fr12
        fneg fr5
        dt r8
        bf/s vtx
        fmov fr15,fr13
        tst r12,r12
        bf endv
next:   mov.l @r15,r2
        dt r2
        bt/s done
        mov.l r2,@r15
        bra strip
        add #-2,r4              ; the index read ahead was the next strip's count
newrun: mov.l @(16,r9),r2       ; a new run: A, then B
        fmov.s @r9+,fr0
        fmov.s @r9+,fr1
        fmov.s @r9+,fr2
        fmov.s @r9,fr3
        mov.l r2,@-r7
        fmov.s fr3,@-r7
        fmov.s fr11,@-r7
        fmov.s fr10,@-r7
        fmov.s fr2,@-r7
        fmov.s fr1,@-r7
        fmov.s fr0,@-r7
        mov.l r13,@-r7
        pref @r7
        bra sendb
        add #64,r7
back:   bt tailx                ; no run to end
endv:   mov.l @(16,r10),r2      ; the run's last vertex: B (after the strip: its last)
        mov r10,r12
        fmov.s @r12+,fr0
        fmov.s @r12+,fr1
        fmov.s @r12+,fr2
        fmov.s @r12,fr3
        mov.l r2,@-r7
        fmov.s fr3,@-r7
        fmov.s fr13,@-r7
        fmov.s fr12,@-r7
        fmov.s fr2,@-r7
        fmov.s fr1,@-r7
        fmov.s fr0,@-r7
        mov.l @(l_end,pc),r12
        mov.l r12,@-r7
        pref @r7
        add #64,r7
        tst r8,r8
        bt/s next
        mov #0,r12
tailx:  mov r10,r9              ; A for a new run
        fmov fr12,fr10
        bra tail
        fmov fr13,fr11
done:   mov.l @(4,r15),r2
        mov r7,r1
        sub r2,r1
        mov #-5,r6
        shld r6,r1              ; the vertices sent
        mov.l @(l_cnt0,pc),r4
        mov.l @(l_cnt1,pc),r5
        mov.l @r4,r6
        mov.l @r5,r2
        add r1,r6
        add r3,r2
        mov.l r6,@r4
        mov.l r2,@r5
        add #8,r15
        fmov.s @r15+,fr15
        fmov.s @r15+,fr14
        fmov.s @r15+,fr13
        fmov.s @r15+,fr12
        fmov.s @r15+,fr5
        mov.l @r15+,r14
        mov.l @r15+,r13
        mov.l @r15+,r12
        mov.l @r15+,r11
        mov.l @r15+,r10
        mov.l @r15+,r9
        mov r7,r0
        add #-32,r0             ; the output's end
        rts
        mov.l @r15+,r8
        .align 4
l_flag: .long 0x8C2BC838
l_3fff: .long 0x3FFF
l_cmd:  .long 0xE0000000
l_end:  .long 0xF0000000
l_cnt0: .long 0x8C2BC868
l_cnt1: .long 0x8C2BC864
"""


def patches(game='demofist', src=SRC):
    """[(RAM address, words)]: the routine in its place, the rest of its old room as NOPs (only Demolish Fist has it)"""
    assert game == 'demofist'
    w = sh4asm.assemble(src, AT)
    room = (ROOM_END - AT) // 2
    if len(w) > room:
        raise ValueError('%d words, room for %d' % (len(w), room))
    return [(AT, w + [0x0009] * (room - len(w)))]


if __name__ == '__main__':
    w = sh4asm.assemble(SRC, AT)
    print('%08X: %d words of %d' % (AT, len(w), (ROOM_END - AT) // 2))
