#!/usr/bin/env python3
"""Build the release zips in MiSTer's SD card structure from the repository (after the owner's tecmosys-mister tool), one
zip per build, so that a CRT user never gets the HDMI build by accident (the owner, 2026-12-27):

  Atomiswave_MiSTer_DV1_<YYYYMMDDx>.zip    the DV1 / CRT build (direct video, analogue output; 480i, 240p, 480p)
    _Arcade/_Atomiswave/_DV1/<title>.mra         its MRAs, with _alternatives/ (and _preliminary/, if any)
    _Arcade/cores/AtomiswaveDV1_<YYYYMMDDx>.rbf  its core (releases/AtomiswaveDV1_*.rbf, the newest)
  Atomiswave_MiSTer_HDMI_<YYYYMMDDx>.zip   the HDMI build (480p through the scaler, to HDMI only), if releases/ has one
    _Arcade/_Atomiswave/_HDMI/<title>.mra        its MRAs: as the DV1 build's, only their <rbf> line asks for AtomiswaveHDMI
    _Arcade/cores/AtomiswaveHDMI_<YYYYMMDDx>.rbf its core (releases/AtomiswaveHDMI_*.rbf, the newest)

  python tools/package.py [DV1 YYYYMMDDx] [HDMI YYYYMMDDx]     (default: the newest RBF of each in releases/)

Writes the zips to dist/ (each named after its own core's date), copies the prototype converter tools/aw_rom/awproto.py to
dist/awproto.py (it rebuilds the four unreleased games from their Dreamcast ports and the player's own sets), and prints the
SHA-256 of the zips, the converter and the RBFs for the release notes (dist/RELEASE_NOTES_<DV1 YYYYMMDDx>.md, written by
hand). dist/ is not in the repository: attach the zips and awproto.py to the GitHub release. dist/ keeps only the latest
release: the zips and notes of other dates are removed. The repository has a set of MRAs for each build, mra/_DV1/ and
mra/_HDMI/, both written by tools/aw_rom/mkmra.py (the same file names and set names, so both builds share each game's
settings and NVRAM). It stops if the two sets differ in more than the <rbf> line. Unzip one zip over the root of the SD card. No ROMs are in them:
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
SETS = [('DV1', '_DV1', 'AtomiswaveDV1'), ('HDMI', '_HDMI', 'AtomiswaveHDMI')]   # zip name, the MRA folder (mra/ and the zip), its core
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


def mra_set(sub, core):
    """mra/<sub>/'s files, {path in it: (full path, bytes)}; each must ask for core exactly once and for nothing else: an
    MRA that started the other build would defeat the split"""
    top = os.path.join(REPO, 'mra', sub)
    files = {}
    for full in glob.glob(os.path.join(top, '**', '*.mra'), recursive=True):
        with open(full, 'rb') as f:
            data = f.read()
        ask = rbf_line(core)
        if data.count(ask) != 1 or b'<rbf>' in data.replace(ask, b''):
            sys.exit('%s does not ask for %s (once, and nothing else)' % (os.path.relpath(full, REPO), core))
        files[os.path.relpath(full, top).replace(os.sep, '/')] = (full, data)
    return files


def rbf_line(core):
    return ('<rbf>%s</rbf>' % core).encode()


def same_sets(sets):
    """stops unless every set has the first one's files, the same but for the <rbf> line"""
    (_, sub0, core0), files0 = sets[0]
    for (_, sub, core), files in sets[1:]:
        for n in sorted(set(files0) | set(files)):
            if n not in files0 or n not in files:
                sys.exit('%s is only in mra/%s (run tools/aw_rom/mkmra.py mra)' % (n, sub0 if n in files0 else sub))
            if files0[n][1].replace(rbf_line(core0), rbf_line(core)) != files[n][1]:
                sys.exit('%s differs between mra/%s and mra/%s (run tools/aw_rom/mkmra.py mra)' % (n, sub0, sub))


def main(argv):
    mras = {s[0]: mra_set(s[1], s[2]) for s in SETS}
    same_sets([(s, mras[s[0]]) for s in SETS])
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
        names = sorted(mras[name], key=lambda n: (os.path.dirname(n).lower(), os.path.basename(n).lower()))
        out = os.path.join(DIST, ZIP % (name, re.search(r'_(\d{8}[a-z]{0,2})\.rbf$', rbf).group(1)))
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            for n in names:
                full, data = mras[name][n]
                zi = zipfile.ZipInfo('_Arcade/_Atomiswave/%s/%s' % (sub, n), time.localtime(os.path.getmtime(full))[:6])
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, data)
            z.write(rbf, '_Arcade/cores/' + os.path.basename(rbf))
        outs.append(out)
        print('%s: %s, %d MRAs + %s' % (name, os.path.basename(out), len(names), os.path.basename(rbf)))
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
