#!/usr/bin/env python3
"""strip_ports.py (2026-12-27): where the triangle-strip library that dolphin_vtx.py, dolphin_clip.py and
dolphin_twin.py rewrite for Dolphin Blue lies in other games, so that their patches can be written there too.

The library's strip routine, clipper and second strip routine (Dolphin Blue's 0x8C31AB58-0x8C31B3B4, 2,140 bytes,
their literal pools included) are the same bytes in Demolish Fist, Maximum Speed, The Rumble Fish, The Rumble Fish 2
and Faster Than Speed but for 12 literal words, which are addresses: one into the code (the clipper's), the others
into two data areas, each area at a shift of its own (from the games' main RAM in Flycast, 2026-12-27; the cartridge
words are checked against it before a set is patched, work/exp/spd27/portzip.py). Each game here: the strip
routine's address, the word the vertices sent are added to (Dolphin Blue's 0x8C3F21D0) and the word whose being
non-zero gives the clipper's third and fourth points C's w (0x8C36BB0C). The routines' callers read no FP register
the patches leave changed in any of them (work/exp/kov/fpscan.py, as for Dolphin Blue)."""
import re

DOLPHIN = (0x8C31AB58, 0x8C3F21D0, 0x8C36BB0C)
PORTS = {
    'dolphin': DOLPHIN,
    'demofist': (0x8C105A94, 0x8C2BC868, 0x8C12F230),
    'maxspeed': (0x8C13E918, 0x8C244204, 0x8C193BE8),
    'rumblef': (0x8C1E9E38, 0x8C4095F4, 0x8C261514),
    'rumblef2': (0x8C1DB4B8, 0x8C3C58F0, 0x8C252C04),
    'ftspeed': (0x8C101E78, 0x8C348924, 0x8C12EF74),
}
CODE = (0x8C31AB58, 0x8C31B3B8)         # Dolphin Blue's routines and pools, and the end (0x8C31B3B4)
AREA_A = (0x8C3F2000, 0x8C3F3000)       # the first data area's words the routines use (0x8C3F2158-0x8C3F2E88)
AREA_B = (0x8C36BB0C, 0x8C36BB10)       # the second's


def reloc(game):
    """a function taking a Dolphin Blue address of the library's code or data to the game's"""
    code, a, b = PORTS[game]
    shift = (code - DOLPHIN[0], a - DOLPHIN[1], b - DOLPHIN[2])

    def at(x):
        for (lo, hi), s in zip((CODE, AREA_A, AREA_B), shift):
            if lo <= x < hi:
                return x + s
        raise ValueError('0x%08X: not an address of the library' % x)
    return at


def longs(src, game):
    """a routine's source with its literal addresses (`.long 0x8C......`) the game's"""
    at = reloc(game)
    return re.sub(r'(\.long )0x(8C[0-9A-Fa-f]{6})\b', lambda m: '%s0x%08X' % (m.group(1), at(int(m.group(2), 16))),
                  src)
