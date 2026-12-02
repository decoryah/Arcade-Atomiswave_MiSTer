#!/usr/bin/env python3
# awaud.py <seconds> <out.wav> [<mra> <delay s>] (on the board, python3): records what the core sends to the speakers,
# from an audio build (AW_DBGLOG + AW_AUDLOG, rtl/aw_sys.sv): its register-log ring (rtl/dbg_log.sv) then holds a record
# a sample (address A0D10, data {left, right}, 44.1 kHz) and, at each vertical blank, the counter records (FFFF01..).
# The ring holds 2^17 records (about 3 s), so it is read every 0.2 s and the new records are taken. With an MRA, the
# game is started first and the recording begins <delay> seconds after. Writes a 16-bit stereo WAV and, beside it,
# <out>.fields: a line a vertical blank (the sample it fell after, the sound chip's sample ticks and voice passes so far).
# Prints the samples taken against the time, the loss (ring overrun or the log's own lost bit), peak and clipped samples.
import mmap, os, struct, sys, time, wave
BASE = 0x39C00000; RING = 1 << 17
secs = float(sys.argv[1]); out = sys.argv[2]
if len(sys.argv) > 4:
    open('/dev/MiSTer_cmd', 'w').write('load_core %s\n' % sys.argv[3])
    time.sleep(float(sys.argv[4]))
fd = os.open('/dev/mem', os.O_RDONLY | os.O_SYNC)
m = mmap.mmap(fd, 8 * (RING + 1), mmap.MAP_SHARED, mmap.PROT_READ, offset=BASE)
cnt = lambda: struct.unpack_from('<Q', m, 0)[0]
c = cnt(); prev = c & 0xFFFFFFFF
pcm = bytearray(); fields = []; overrun = 0; nsmp = 0; peak = 0; clip = 0
smp_tick = pass_n = 0
chunks = []
t0 = time.time()
while time.time() - t0 < secs:
    time.sleep(0.2)
    c = cnt(); now = c & 0xFFFFFFFF
    n = (now - prev) & 0xFFFFFFFF
    if n > RING - 256:                  # the ring went round before it was read: keep the newest part
        overrun += n - (RING - 256); prev = (now - (RING - 256)) & 0xFFFFFFFF; n = RING - 256
    a = prev % RING; b = a + n
    if b <= RING: raw = m[8 + 8 * a:8 + 8 * b]
    else: raw = m[8 + 8 * a:8 + 8 * RING] + m[8:8 + 8 * (b - RING)]
    chunks.append(raw)                  # (unpacked after the recording: the board's Python is too slow to keep up)
    prev = now
el = time.time() - t0
for raw in chunks:
    for (r,) in struct.iter_unpack('<Q', raw):
        addr = (r >> 32) & 0xFFFFFF; d = r & 0xFFFFFFFF
        if addr == 0xA0D10:
            l = d >> 16; rr = d & 0xFFFF
            pcm += struct.pack('<HH', l, rr); nsmp += 1
            for v in (l, rr):
                v = v - 65536 if v & 0x8000 else v
                if abs(v) > peak: peak = abs(v)
                if v >= 32767 or v <= -32768: clip += 1
        elif addr == 0xFFFF08: smp_tick = d
        elif addr == 0xFFFF09: pass_n = d; fields.append((nsmp, smp_tick, pass_n))
w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100); w.writeframes(bytes(pcm)); w.close()
with open(out + '.fields', 'w') as f:
    for x in fields: f.write('%d %d %d\n' % x)
print('%d samples in %.1f s (%.0f a second), overrun %d, log lost bit %d, %d fields, peak %d, clipped %d' % (
    nsmp, el, nsmp / el, overrun, c >> 63, len(fields), peak, clip))
