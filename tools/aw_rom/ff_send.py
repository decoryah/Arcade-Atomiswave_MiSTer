#!/usr/bin/env python3
"""ff_send.py (2026-12-28): Force Five's strip sender (0x8C079EB0, called through the literal word at 0x8C06A424),
the biggest piece of its CPU work in play beside its vertex lighting (ffive_light.py). For each strip of a list (r4:
16-bit words, a count, then for each vertex an index, u and v; r5 the vertices, 32 bytes each; r6 the number of
strips, and from bit 14 a pad after each record from the third) it sends each vertex to the graphics chip as two
32-byte store-queue blocks: the command word, the vertex's first three words after its first, u and v times FR8 (from
the 16-bit words, FLOAT), then a * FR4, b + FR5, c + FR6, d + FR7 from its last four words, one added to the last
three, and the four again without it. It runs with FPSCR.SZ = 1 (FSCHG): every FMOV moves a register pair.

The original takes 98.8 of the core's clocks a vertex (the core's CPU bench, a real call from play of 148
strips, 1,202 vertices): its additions and its multiply start back to back, so each waits for the one before in the
core's single FPU, and each block's stores wait for the additions just before them. Rewritten in its place: one loop
for each vertex of a strip but the last (the original's first two vertices before its loop are the same steps); the
next record read before the vertex's own loads, the next vertex prefetched with only register work and stores behind
it, the additions spread among the stores and the values stored as they are kept in DR12 and DR14 (saved and
restored), no load just behind a store-queue send; and the record list's prefetch left out (it cost more than the
misses it saved). The same operations on the same operands, the same reads, the same words in the same store-queue
blocks in the same order: 79.3 clocks a vertex, 1.25 times faster (the whole call: 118,801 clocks, now 95,373).

It leaves every register as the original does (r0 the output's end, r1 0, r2 and r3 the vertex count, r4-r7 as the
original's end loads them, r8-r14, FPUL, fr0-fr15, FPSCR, T = 1) and the totals at 0x8C11FD3C and 0x8C11FD38. It
writes eight more words below the stack pointer than the original (r13, r14, DR12, DR14), where nothing is kept.
A strip of fewer than three vertices, which would loop four thousand million times in the original, is not kept.

The same sender, the same bytes but for its two totals' addresses, is in Sega Bass Fishing Challenge (both versions,
0x8C02F578, 9% of its CPU work in its attract and a fourth in play) and Extreme Hunting (0x8C0301AC, 1-5%): GAMES
gives each one's place, caller and totals, patches(game) the rewrite for it.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

AT = 0x8C079EB0                         # the original, rewritten in its place
ROOM_END = 0x8C07A02C                   # its literal pool's end; nothing outside reads inside it
ORIG_CRC = 0xBD2545D4                   # CRC-32 of 0x8C079EB0-0x8C07A02B as the game loads it (checked by the test)
CALL_LIT = 0x8C06A424                   # the caller's literal word (0x8C079EB0)
CNT = (0x8C11FD3C, 0x8C11FD38)          # the totals (the strips' vertices, then their counts)

# each game's sender: its place, the CRC-32 of its room as the game loads it, the caller's literal word, its totals
GAMES = {
    'ffivep': (AT, ORIG_CRC, CALL_LIT, CNT),
    'basschal': (0x8C02F578, 0x5AC14593, 0x8C01E1F8, (0x8C1CF440, 0x8C1CF43C)),
    'basschalo': (0x8C02F578, 0x9E9F9E2B, 0x8C01E1F8, (0x8C1CD740, 0x8C1CD73C)),
    'xtrmhunt': (0x8C0301AC, 0x2CB12C72, 0x8C01D48C, (0x8C1EADB4, 0x8C1EADB0)),
}
ROOM = ROOM_END - AT                    # 0x17C bytes in each

SRC = """
entry:
        mov.l r8,@-r15
        mov.l r9,@-r15
        mov.l r10,@-r15
        mov.l r11,@-r15
        mov.l r12,@-r15
        mov.l r13,@-r15
        mov.l r14,@-r15
        mov.l @(l_3fff,pc),r0
        mov r4,r2
        add #6,r2
        pref @r2
        mov r6,r1
        and r0,r1               ; the strips
        mov #-14,r2
        shld r2,r6
        mov #3,r3
        mov #0,r2
        and r3,r6
        mov #0,r3
        fldi1 fr9
        shll r6                 ; the pad after each record from the third
        fsub fr9,fr5
        fsub fr9,fr6
        fsub fr9,fr7
        fschg                   ; SZ = 1: every FMOV moves a pair from here
        fmov.s fr12,@-r15       ; DR12
        fmov.s fr14,@-r15       ; DR14
        mov.l @(l_cmd,pc),r11   ; a vertex
        mov #5,r14
strip:
        mov.w @r4+,r8           ; the count (negative: the same, its size)
        mov.w @r4+,r9           ; the first vertex's index
        shld r14,r9
        add r5,r9
        pref @r9
        cmp/pz r8
        bt pos
        neg r8,r8
pos:    mov.w @r4+,r0           ; its u and v
        mov.w @r4+,r10
        lds r0,fpul
        mov r4,r0
        float fpul,fr10
        add #6,r0
        lds r10,fpul
        pref @r0
        float fpul,fr11
        add r8,r3
        fmul fr8,fr10
        add r8,r2
        fmul fr8,fr11
        add #-1,r8              ; the vertices before the last
        mov #0,r13              ; no pad after the second record
vtx:
        mov.w @r4+,r12          ; the next record: its index, u and v
        mov.w @r4+,r0
        mov.w @r4+,r10
        fmov.s @r9+,fr12        ; DR12, DR14: the vertex's first half
        fmov.s @r9+,fr14
        fmov.s @r9+,fr0         ; DR0, DR2: its second half
        fmov.s @r9+,fr2
        add #24,r7
        fadd fr5,fr1            ; b
        fmov.s fr10,@-r7        ; +16: u, v
        fmov.s fr14,@-r7        ; +8
        fadd fr6,fr2            ; c
        fmov.s fr12,@-r7        ; +0
        mov.l r11,@r7           ; the command word
        fadd fr7,fr3            ; d
        pref @r7                ; the first block (no load behind it for a while)
        shld r14,r12
        fmul fr4,fr0            ; a
        add r5,r12
        add #64,r7
        add r13,r4              ; the pad
        fmov fr2,fr14           ; DR14 = c, d
        lds r0,fpul
        fadd fr9,fr2            ; c + 1
        fmov fr0,fr12           ; DR12 = a, b
        pref @r12               ; the next vertex
        fmov.s fr14,@-r7        ; +24: c, d
        fadd fr9,fr3            ; d + 1
        fmov.s fr12,@-r7        ; +16: a, b
        float fpul,fr10
        mov r12,r9
        fadd fr9,fr1            ; b + 1
        lds r10,fpul
        fmov.s fr2,@-r7         ; +8: c + 1, d + 1
        float fpul,fr11
        fmov.s fr0,@-r7         ; +0: a, b + 1
        pref @r7                ; the second block
        fmul fr8,fr10
        add #32,r7
        fmul fr8,fr11
        dt r8
        bf/s vtx
        mov r6,r13
        fmov.s @r9+,fr12        ; the last vertex: no record after it, the strip's end
        fmov.s @r9+,fr14
        fmov.s @r9+,fr0
        fmov.s @r9+,fr2
        add #24,r7
        fadd fr5,fr1
        mov.l @(l_end,pc),r12
        fmov.s fr10,@-r7
        fmov.s fr14,@-r7
        fadd fr6,fr2
        fmov.s fr12,@-r7
        mov.l r12,@r7           ; the strip's end
        fadd fr7,fr3
        pref @r7
        fmul fr4,fr0
        add #64,r7
        fmov fr2,fr14
        fadd fr9,fr2
        fmov fr0,fr12
        fadd fr9,fr3
        fmov.s fr14,@-r7
        fadd fr9,fr1
        fmov.s fr12,@-r7
        dt r1
        fmov.s fr2,@-r7
        fmov.s fr0,@-r7
        pref @r7
        bf/s strip
        add #32,r7
        mov.l @(l_cnt0,pc),r4   ; the totals
        mov r7,r0
        mov.l @(l_cnt1,pc),r5
        mov.l @r4,r6
        mov.l @r5,r7
        add r2,r6
        add r3,r7
        mov.l r6,@r4
        mov.l r7,@r5
        fmov.s @r15+,fr14
        fmov.s @r15+,fr12
        fschg
        mov.l @r15+,r14
        mov.l @r15+,r13
        mov.l @r15+,r12
        mov.l @r15+,r11
        mov.l @r15+,r10
        mov.l @r15+,r9
        rts
        mov.l @r15+,r8
        .align 4
l_3fff: .long 0x3FFF
l_cmd:  .long 0xE0000000
l_end:  .long 0xF0000000
l_cnt0: .long 0x8C11FD3C
l_cnt1: .long 0x8C11FD38
"""


def game_src(game, src=SRC):
    """the source with the game's totals"""
    cnt = GAMES[game][3]
    for name, old, new in zip(('l_cnt0', 'l_cnt1'), CNT, cnt):
        a, b = '%s: .long 0x%08X' % (name, old), '%s: .long 0x%08X' % (name, new)
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    return src


def patches(game='ffivep', src=SRC):
    """[(RAM address, words)]: the routine in its place, the rest of its old room as NOPs"""
    at = GAMES[game][0]
    w = sh4asm.assemble(game_src(game, src), at)
    room = ROOM // 2
    if len(w) > room:
        raise ValueError('%d words, the room has %d' % (len(w), room))
    return [(at, w + [0x0009] * (room - len(w)))]


def awproto_runs(src=SRC):
    """the patches as awproto.py's runs: (program offset from 0x8C010000, the bytes in hex)"""
    return [(at - 0x8C010000, b''.join(struct.pack('<H', x) for x in w).hex()) for at, w in patches('ffivep', src)]


if __name__ == '__main__':
    w = sh4asm.assemble(SRC, AT)
    print('%08X: %d words of %d' % (AT, len(w), (ROOM_END - AT) // 2))
    import awproto
    print('awproto.py\'s SEND_RUNS:', 'the same' if awproto.SEND_RUNS['T0020M'] == awproto_runs() else 'DIFFERENT')
