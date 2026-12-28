#!/usr/bin/env python3
"""dp_light.py (2026-12-29): Dirty Pigskin Football's vertex lighting routine, rewritten for speed, as a cartridge
patch (mkmra.py CART_PATCHES['dirtypig'], with dp_skin.py's).

Why: in play the game spends about an eighth of its CPU time in this routine (0x8C086610), about 140 of the core's
clocks a vertex: each vertex's normal goes through a square root (FSQRT, 30 clocks) and a division (17), and the
routine waits for both, and for each FTRC and MUL.L result right after it, with nothing else to do.

The game's routine takes r4 a list of byte offsets (ended by a negative one; the first is taken as it is), r5 the
32-byte vertex records, r6 its light parameters: the light's direction (3 floats), the base colour, the diffuse
colour step, the diffuse scale (a float), the half vector (3 floats), a float it doesn't use, the specular colour
step. For each vertex it reads the record's first word (its low 24 bits, a float of it: the specular scale) and its
normal (3 floats), normalizes the normal (1 / its length, the previous vertex's factor kept if the length is 0),
and stores at +24 the base colour plus the diffuse step times the light's dot product times the diffuse scale (if
the dot is above 0; the base colour otherwise) and at +28 the specular step times the half vector's dot to the 16th
times the specular scale (if both dots are above 0; 0 otherwise).

The rewrite keeps the same results bit for bit: the same FPU operations on the same operands (FIPR, FSQRT, FDIV,
FMUL, FTRC, FLOAT; fr8, which the game keeps at 0, as a working register in place of fr7 here and there, compares
against fr3, also 0, and fr8 set to 0 again at the end), the same words stored, every register as the game leaves
it, the stack written as the game does. What it changes is when: a vertex's first word is masked and converted
while its square root runs, and the next vertex's record is prefetched then (PREF; the next offset read early only
when the vertex's two stores can't be its word); the diffuse product and its MUL.L run while the half vector's dot
works; and for a vertex with a specular part, its +24 word is stored, and if the next vertex has a record whose
normal the +28 store can't touch, and the next offset isn't the +28 word, the next normal is read and its square
root started before the specular part (four squarings, the scale, FTRC, MUL.L) and the +28 store: the next
vertex's offset and first word are read after the store, as the game does. A next record just above the
vertex's takes the game's order; the distances are compared modulo 16 MB, so that a record or offset at another
of the RAM's mirrors counts as the same place. (A record that isn't 4-aligned, or isn't in RAM, faults in the
game's own loads; here the fault may come at another instruction, and a prefetch in the store queues' area,
0xE0000000-0xE3FFFFFF, would send a queue: the records are in RAM in all the game's calls.)

The routine sits in the room of a function the game never calls (0x8C0845F0: no word in the program or RAM
names it, nothing branches to it, and it never ran in a Flycast run from the start to play): its
first 42 bytes there, the loop after the literals of the function before it (0x8C084638-0x8C084663, kept); the
caller's literal (0x8C03B914) points at it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sh4asm  # noqa: E402

ORIG = 0x8C086610                       # the game's routine
LIT = 0x8C03B914                        # the caller's literal naming it
AT, AT_END = 0x8C0845F0, 0x8C084638     # the room: the prologue
LOOP, LOOP_END = 0x8C084664, 0x8C084770  # and the loop (0x8C084638-0x8C084663: literals of the function before)

# r0 the base colour, r1 the diffuse step, r8 the specular step, r2 the record + 16, r3 the first word's 24 bits (then
# the products), r6/r7 the +28/+24 words (and the checks' work); fr0-fr2 (fr3 0) the light, fr4-fr6 the normal, fr7
# the dots, fr9 the diffuse scale, fr10 the factor, fr11 the specular scale, fr12-fr14 (fr15 0) the half vector
PROLOGUE = """
    fmov.s fr12,@-r15
    fmov.s fr13,@-r15
    fmov.s fr14,@-r15
    fmov.s fr15,@-r15
    mov.l r8,@-r15
    fmov.s @r6+,fr0
    fmov.s @r6+,fr1
    fmov.s @r6+,fr2
    fldi0 fr3
    fldi0 fr8
    mov.l @r6+,r0
    mov.l @r6+,r1
    fmov.s @r6+,fr9
    fmov.s @r6+,fr12
    fmov.s @r6+,fr13
    fmov.s @r6+,fr14
    fmov.s @r6+,fr11
    mov.l @r6+,r8
    fldi0 fr15
    bra head
    mov.l @r4+,r2
"""

SRC = """
head:
    add r5,r2
    mov.l @r2+,r3
    fmov.s @r2+,fr4
    fmov.s @r2+,fr5
    fmov.s @r2+,fr6
    fldi0 fr7
    fipr fv4,fv4
    shll8 r3
    shlr8 r3
    fsqrt fr7
    lds r3,fpul
    float fpul,fr11
; while the root runs: the next record prefetched, if the next offset (at r4) isn't the +24 or +28 word (the
; distances modulo 16 MB, the RAM's mirrors)
shadow:
    mov r4,r6
    sub r2,r6
    add #-8,r6
    shll8 r6
    shlr8 r6
    mov #8,r7
    cmp/hs r7,r6
    bf rooted
    mov.l @r4,r6
    cmp/pz r6
    bf rooted
    add r5,r6
    pref @r6
rooted:
    fcmp/eq fr7,fr3
    bt keep
    fldi1 fr10
    fdiv fr7,fr10
keep:
    fmul fr10,fr4
    fmul fr10,fr5
    fmul fr10,fr6
    fldi0 fr7
    fipr fv0,fv4
    mov #0,r6
    mov r0,r7
    fcmp/gt fr3,fr7
    bf store
    fmov fr7,fr10
    fmov fr7,fr8
    fmul fr9,fr8
    ftrc fr8,fpul
    fldi0 fr7
    fipr fv12,fv4
    sts fpul,r3
    mul.l r3,r1
    sts macl,r3
    add r3,r7
    fcmp/gt fr3,fr7
    bf store
; specular: +24 now; the next normal and its root ahead of the specular part, if the +28 store can't touch them
    mov.l r7,@(8,r2)
    mov r4,r3
    sub r2,r3
    add #-12,r3
    shll8 r3
    tst r3,r3
    bt inorder
    mov.l @r4,r6
    cmp/pz r6
    bf inorder
    add r5,r6
    mov r6,r3
    sub r2,r3
    shll8 r3
    shlr8 r3
    shlr2 r3
    add #-3,r3
    cmp/pz r3
    bf inorder
ahead:
    fmov fr7,fr8
    add #4,r6
    fmov.s @r6+,fr4
    fmov.s @r6+,fr5
    fmov.s @r6+,fr6
    fldi0 fr7
    fipr fv4,fv4
    fsqrt fr7
    fmul fr8,fr8
    fmul fr8,fr8
    fmul fr8,fr8
    fmul fr8,fr8
    fmul fr11,fr8
    ftrc fr8,fpul
    sts fpul,r3
    mul.l r3,r8
    sts macl,r6
    mov.l r6,@(12,r2)
    mov.l @r4+,r2
    add r5,r2
    mov.l @r2+,r3
    add #12,r2
    shll8 r3
    shlr8 r3
    lds r3,fpul
    bra shadow
    float fpul,fr11
inorder:
    fmul fr7,fr7
    fmul fr7,fr7
    fmul fr7,fr7
    fmul fr7,fr7
    fmul fr11,fr7
    ftrc fr7,fpul
    sts fpul,r3
    mul.l r3,r8
    sts macl,r6
store:
    mov.l r7,@(8,r2)
    mov.l r6,@(12,r2)
    mov.l @r4+,r2
    cmp/pz r2
    bt head
    mov.l @r15+,r8
    fmov.s @r15+,fr15
    fmov.s @r15+,fr14
    fmov.s @r15+,fr13
    fmov.s @r15+,fr12
    rts
    fldi0 fr8
"""


def patches(src=SRC):
    """[(RAM address, words)]: the prologue and the loop in the room, the caller's literal (src: the loop's source,
    for the tests' mutants)"""
    pro = sh4asm.assemble(PROLOGUE, AT, {'head': LOOP})
    loop = sh4asm.assemble(src, LOOP)
    for at, w, end in ((AT, pro, AT_END), (LOOP, loop, LOOP_END)):
        if at + 2 * len(w) > end:
            raise ValueError('%08X: %d of %d bytes' % (at, 2 * len(w), end - at))
    return [(AT, pro), (LOOP, loop), (LIT, [AT & 0xFFFF, AT >> 16])]


if __name__ == '__main__':
    for at, w in patches():
        print('%08X: %d bytes' % (at, 2 * len(w)))
