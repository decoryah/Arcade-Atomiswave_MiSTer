#!/usr/bin/env python3
"""Build the release zips in MiSTer's SD card structure from the repository (after the owner's tecmosys-mister tool), one
zip per build, so that a CRT user never gets the HDMI build by accident (the owner, 2026-12-27):

  Atomiswave_MiSTer_DV1_<YYYYMMDDx>.zip    the DV1 / CRT build (direct video, analogue output; 480i, 240p, 480p)
    _Arcade/_Atomiswave/_DV1/<title>.mra         its MRAs, with _alternatives/ (and _preliminary/, if any)
    _Arcade/cores/AtomiswaveDV1_<YYYYMMDDx>.rbf  its core (releases/AtomiswaveDV1_*.rbf, the newest)
  Atomiswave_MiSTer_HDMI_<YYYYMMDDx>.zip   the HDMI build (480p through the scaler, to HDMI only), if releases/ has one
    _Arcade/_Atomiswave/_HDMI/<title>.mra        its MRAs: mra/_DV1/'s, only their <rbf> line asks for AtomiswaveHDMI
    _Arcade/cores/AtomiswaveHDMI_<YYYYMMDDx>.rbf its core (releases/AtomiswaveHDMI_*.rbf, the newest)

  python tools/package.py [DV1 YYYYMMDDx] [HDMI YYYYMMDDx]     (default: the newest RBF of each in releases/)

Writes the zips to dist/ (each named after its own core's date), copies the prototype converter tools/aw_rom/awproto.py to
dist/awproto.py (it rebuilds the four unreleased games from their Dreamcast ports and the player's own sets), and prints the
SHA-256 of the zips, the converter and the RBFs for the release notes (dist/RELEASE_NOTES_<DV1 YYYYMMDDx>.md, written by
hand). dist/ is not in the repository: attach the zips and awproto.py to the GitHub release. dist/ keeps only the latest
release: the zips and notes of other dates are removed. The repository keeps one set of MRAs, mra/_DV1/: the HDMI zip's
are made from it (file names and set names stay the same, so both builds share each game's settings and NVRAM, and the
two sets can't drift apart). Unzip one zip over the root of the SD card. No ROMs are in them:
the MAME 0.289 romsets (awbios.zip and the games' zips) go to /media/fat/games/mame/.
"""
import glob
import hashlib
import os
import re
import shutil
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DIST = os.path.join(REPO, 'dist')
SETS = [('DV1', '_DV1', 'AtomiswaveDV1'), ('HDMI', '_HDMI', 'AtomiswaveHDMI')]   # zip name, the zip's MRA folder, its core
MRA = os.path.join(REPO, 'mra', '_DV1')          # the one set of MRAs in the repository; they ask for SRC
SRC = 'AtomiswaveDV1'
ZIP = 'Atomiswave_MiSTer_%s_%s.zip'                                               # zip name, the core's date


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def newest(core, date=None):
    rbfs = sorted(r for r in glob.glob(os.path.join(REPO, 'releases', core + '_*.rbf'))
                  if re.search(core + r'_\d{8}[a-z]{0,2}\.rbf$', r))
    if date:
        rbfs = [r for r in rbfs if r.endswith('%s_%s.rbf' % (core, date))]
    return rbfs[-1] if rbfs else None


def main(argv):
    rbfs = {}
    for i, (name, sub, core) in enumerate(SETS):
        rbfs[name] = newest(core, argv[i] if len(argv) > i else None)
        if len(argv) > i and not rbfs[name]:
            print('no releases/%s_%s.rbf' % (core, argv[i]))
            return 1
    if not rbfs['DV1']:
        print('no releases/AtomiswaveDV1_YYYYMMDDx.rbf')
        return 1
    date = re.search(r'_(\d{8}[a-z]{0,2})\.rbf$', rbfs['DV1']).group(1)     # the release's date (its notes)
    os.makedirs(DIST, exist_ok=True)
    outs = []
    for name, sub, core in SETS:
        rbf = rbfs[name]
        if not rbf:
            print('%s: no releases/%s_*.rbf, no zip' % (name, core))
            continue
        mras = sorted(glob.glob(os.path.join(MRA, '**', '*.mra'), recursive=True),
                      key=lambda p: (os.path.dirname(p).lower(), os.path.basename(p).lower()))
        out = os.path.join(DIST, ZIP % (name, re.search(r'_(\d{8}[a-z]{0,2})\.rbf$', rbf).group(1)))
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            for full in mras:
                with open(full, 'rb') as f:
                    data = f.read()
                # each MRA asks for SRC exactly once and goes into the zip asking for this zip's own core only: an MRA
                # that started the other build would defeat the split
                old, new = ('<rbf>%s</rbf>' % SRC).encode(), ('<rbf>%s</rbf>' % core).encode()
                if data.count(old) != 1 or b'<rbf>' in data.replace(old, b''):
                    print('%s does not ask for %s (once, and nothing else)' % (os.path.relpath(full, REPO), SRC))
                    return 1
                zi = zipfile.ZipInfo('_Arcade/_Atomiswave/%s/%s' % (sub, os.path.relpath(full, MRA).replace(os.sep, '/')),
                                     time.localtime(os.path.getmtime(full))[:6])
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, data.replace(old, new))
            z.write(rbf, '_Arcade/cores/' + os.path.basename(rbf))
        outs.append(out)
        print('%s: %s, %d MRAs + %s' % (name, os.path.basename(out), len(mras), os.path.basename(rbf)))
        with zipfile.ZipFile(out) as z:
            for n in z.namelist():
                print('  ' + n)
    for old in glob.glob(os.path.join(DIST, 'Atomiswave_MiSTer_*.zip')) + glob.glob(os.path.join(DIST, 'RELEASE_*_*.md')):
        # only another release's dated files (a draft or other notes stay)
        if re.search(r'_\d{8}[a-z]{0,2}\.(zip|md)$', old) and old not in outs and not old.endswith('_%s.md' % date):
            os.remove(old)
            print('removed older %s' % os.path.basename(old))
    proto = os.path.join(DIST, 'awproto.py')
    shutil.copyfile(os.path.join(HERE, 'aw_rom', 'awproto.py'), proto)
    print('(beside them) awproto.py')
    notes = os.path.join(DIST, 'RELEASE_NOTES_%s.md' % date)
    if not os.path.exists(notes):
        print('(no %s yet: write it)' % os.path.relpath(notes, REPO))
    print('SHA-256:')
    for p in outs + [proto] + [rbfs[n] for n, _, _ in SETS if rbfs[n]]:
        print('%s  %s' % (sha256(p), os.path.basename(p)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
