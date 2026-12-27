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
import struct
import sys

DOLPHIN = (0x8C31AB58, 0x8C3F21D0, 0x8C36BB0C)
PORTS = {
    'dolphin': DOLPHIN,
    'demofist': (0x8C105A94, 0x8C2BC868, 0x8C12F230),
    'maxspeed': (0x8C13E918, 0x8C244204, 0x8C193BE8),
    'rumblef': (0x8C1E9E38, 0x8C4095F4, 0x8C261514),
    'rumblef2': (0x8C1DB4B8, 0x8C3C58F0, 0x8C252C04),
    'ftspeed': (0x8C101E78, 0x8C348924, 0x8C12EF74),
    # the same library, found by work/exp/scan/derive.py from each program (2026-12-27): Knights of Valour, Ranger
    # Mission, Sports Shooting USA, the Rumble Fishes' prototypes, and three of the four prototypes awproto.py
    # rebuilds (Kenju, Force Five, Premier Eleven: their programs as it makes them)
    'kov7sprt': (0x8C25B784, 0x8C475BB4, 0x8C2D96D0),
    'rangrmsn': (0x8C0D2FC8, 0x8C70D04C, 0x8C0F93BC),
    'sprtshot': (0x8C16E0BC, 0x8C27B494, 0x8C1E2D88),
    'rumblefp': (0x8C1CA0F8, 0x8C3E99F4, 0x8C2417D4),
    'rumblf2p': (0x8C1F18E8, 0x8C3F4638, 0x8C28B464),
    'kenjup': (0x8C107238, 0x8C17FE5C, 0x8C123770),
    'ffivep': (0x8C0788B8, 0x8C11FD3C, 0x8C0A1E94),
    'premierp': (0x8C1E1774, 0x8C35EAC4, 0x8C257870),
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

def awproto_runs(prog):
    """awproto.py's STRIP_RUNS from Dolphin Blue's program (prog: its bytes from 0x8C010000): the words the strip
    patches (mkmra._strips) change, in runs of whole longs (so that a literal is in one piece), each (offset from the
    strip routine, the bytes in hex)"""
    import mkmra
    new = bytearray(prog)
    for at, w in mkmra._strips('dolphin'):
        struct.pack_into('<%dH' % len(w), new, at - 0x8C010000, *w)
    runs = []
    for o in range((DOLPHIN[0] - 0x8C010000) & ~3, len(prog), 4):
        if new[o:o + 4] != prog[o:o + 4]:
            if runs and runs[-1][0] + len(runs[-1][1]) == o:
                runs[-1][1] += new[o:o + 4]
            else:
                runs.append([o, bytearray(new[o:o + 4])])
    return [(o + 0x8C010000 - DOLPHIN[0], bytes(b).hex()) for o, b in runs]


if __name__ == '__main__':
    # strip_ports.py <MAME ROM folder>: awproto.py's STRIP_RUNS, printed for it, then checked: awproto's
    # strip_rewrites() on each released game there that has the library gives the program with mkmra.py's patches
    import awproto
    import mkmra
    sets = awproto.Sets(sys.argv[1])
    end = max(at + 2 * len(w) for at, w in mkmra._strips('dolphin')) - 0x8C010000
    dp = sets.piece('dolphin', 0, end)
    runs = awproto_runs(dp)
    print('STRIP_RUNS = [')
    for off, hx in runs:
        if len(hx) <= 100:
            print("    (0x%04X, '%s')," % (off, hx))
        else:
            cut = [hx[i:i + 112] for i in range(0, len(hx), 112)]
            print('    (0x%04X,' % off)
            print('\n'.join("     '%s'" % c for c in cut) + '),')
    print(']')
    for game in PORTS:
        if game not in awproto.SOURCES:
            continue
        end = max(at + 2 * len(w) for at, w in mkmra._strips(game)) - 0x8C010000
        prog = sets.piece(game, 0, end)
        if prog is None:
            print('# %s: no set' % game)
            continue
        want = bytearray(prog)
        for at, w in mkmra._strips(game):
            struct.pack_into('<%dH' % len(w), want, at - 0x8C010000, *w)
        got = bytearray(prog)
        awproto.strip_rewrites(got, PORTS[game], runs)
        print('# %s: %s' % (game, 'the same' if got == want else 'DIFFERENT'))
