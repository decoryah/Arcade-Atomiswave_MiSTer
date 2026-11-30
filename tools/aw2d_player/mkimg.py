"""mkimg.py <dump.bin> ... <out dir>: frame images for the 2D renderer's frame player (rtl/aw2d_sys.sv) from the profiler's
frame dumps (../work/awprof/tool, AWPROF_DUMP_AT, format AWD2). One .awp file per dump, 9 MB each.

Image layout (little endian), loaded at DDR3 byte 0x30000000:
  0x000000  "AWP1", stream words, background ARGB, background depth (float bits), PAL_RAM_CTRL, 0, 0, 0
  0x000020  the dump's name (up to 32 bytes, zero padded)
  0x001000  palette: 1024 x 32 bits
  0x002000  the polygon stream as the game sent it, 32-bit words (up to 1016 KB)
  0x100000  video memory, 8 MB
The background is the colour of the dump's background plane (its first vertex), as the bench uses it.

The images hold the game's own graphics: keep them with your ROMs, do not share them.
"""
import os
import struct
import sys


def convert(path, out_dir):
    d = open(path, 'rb').read()
    head = struct.unpack_from('<11I', d, 0)
    if head[0] != 0x32445741:
        print('%s: not an AWD2 frame dump, skipped' % path)
        return None
    pal = d[44:44 + 4096]
    o = 44 + 4096
    nstrips = head[6] + head[7] + head[8]
    strips = [struct.unpack_from('<7I', d, o + 28 * i) for i in range(nstrips)]
    o += 28 * nstrips
    verts_at = o
    o += 28 * head[9]
    vram = d[o:o + head[10]]
    o += head[10]
    nreg, = struct.unpack_from('<I', d, o)
    o += 4 + nreg
    nta, = struct.unpack_from('<I', d, o)
    stream = d[o + 4:o + 4 + nta]
    if len(stream) > 0x100000 - 0x2000:
        print('%s: stream of %d bytes does not fit, skipped' % (path, len(stream)))
        return None
    # the background plane: the first opaque strip's first vertex (x, y, z, then b, g, r, a)
    bg_argb, bg_depth = 0, 0
    if head[6] > 0 and strips[0][6] >= 3:
        v = verts_at + 28 * strips[0][5]
        z, = struct.unpack_from('<f', d, v + 8)
        col = d[v + 12:v + 16]          # the profiler's Vertex.col: r, g, b, a
        bg_argb = col[3] << 24 | col[0] << 16 | col[1] << 8 | col[2]
        bg_depth = struct.unpack('<I', struct.pack('<f', z))[0] if z > 0 else 0
    name = os.path.basename(path)[:-4]
    img = bytearray(0x100000 + 0x800000)
    struct.pack_into('<8I', img, 0, 0x31505741, nta // 4, bg_argb, bg_depth, head[4] & 3, 0, 0, 0)
    nb = name.encode('ascii', 'replace')[:32]
    img[0x20:0x20 + len(nb)] = nb
    img[0x1000:0x2000] = pal
    img[0x2000:0x2000 + len(stream)] = stream
    img[0x100000:0x100000 + len(vram)] = vram
    out = os.path.join(out_dir, name + '.awp')
    open(out, 'wb').write(img)
    return out, nta // 4


def main():
    out_dir = sys.argv[-1]
    os.makedirs(out_dir, exist_ok=True)
    for p in sys.argv[1:-1]:
        r = convert(p, out_dir)
        if r:
            print('%s: %d stream words' % r)


main()
