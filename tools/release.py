#!/usr/bin/env python3
"""Make a finished Quartus build a release (after the owner's tecmosys-mister tool): copy the RBF to
releases/AtomiswaveDV1_<YYYYMMDDx>.rbf with the fitter's and the timing analyser's summaries (.fit.summary / .sta.summary) from
the same build directory, and print the numbers. MiSTer finds the core by the MRAs' <rbf> name (AtomiswaveDV1) plus the date in
the file name, so keep both. A release is first qualified at 115.7 MHz on all 27 games (../work/board6/qual.sh).

  python tools/release.py <build dir or RBF> <YYYYMMDDx> [--hdmi]

The build directory holds Atomiswave.rbf (or the RBF named), Atomiswave.fit.summary and Atomiswave.sta.summary: a project's
output_files/, or a seed build's output directory (../work/exp/<clone>_out). --hdmi: the HDMI build (AtomiswaveHDMI_*).
Exit status 1 if any setup or hold slack at 73.6 MHz is negative (the CPU's clock above that is checked on the board, not here).
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
REL = os.path.join(REPO, 'releases')


def kv(path):
    d = {}
    for line in open(path, errors='replace'):
        if ' : ' in line:
            k, v = line.split(' : ', 1)
            d[k.strip()] = v.strip()
    return d


def main(argv):
    hdmi = '--hdmi' in argv
    argv = [a for a in argv if a != '--hdmi']
    if len(argv) != 2 or not re.fullmatch(r'\d{8}[a-z]{0,2}', argv[1]):
        print(__doc__)
        return 2
    src, date = argv
    rbf = src if src.endswith('.rbf') else os.path.join(src, 'Atomiswave.rbf')
    bdir = os.path.dirname(rbf) if src.endswith('.rbf') else src
    fit, sta = os.path.join(bdir, 'Atomiswave.fit.summary'), os.path.join(bdir, 'Atomiswave.sta.summary')
    for p in (rbf, fit, sta):
        if not os.path.exists(p):
            print('missing: ' + p)
            return 1
    os.makedirs(REL, exist_ok=True)
    stem = os.path.join(REL, '%s_%s' % ('AtomiswaveHDMI' if hdmi else 'AtomiswaveDV1', date))
    shutil.copyfile(rbf, stem + '.rbf')
    shutil.copyfile(fit, stem + '.fit.summary')
    shutil.copyfile(sta, stem + '.sta.summary')
    f = kv(stem + '.fit.summary')
    worst, cur = {}, None
    for line in open(stem + '.sta.summary', errors='replace'):
        m = re.match(r"Type\s*:\s*(.+?) '(.*)'", line)
        if m:
            cur = (m.group(1), m.group(2))
        m = re.match(r'Slack\s*:\s*(-?[\d.]+)', line)
        if m and cur:
            worst[cur] = float(m.group(1))
    neg = {k: v for k, v in worst.items() if v < 0}
    tight = sorted(worst.items(), key=lambda x: x[1])[:4]
    print('release %s: %s (%d bytes)' % (date, os.path.basename(stem + '.rbf'), os.path.getsize(stem + '.rbf')))
    print('Quartus %s, fitter %s' % (f.get('Quartus Prime Version', '?'), f.get('Fitter Status', '?')))
    print('Logic %s, RAM blocks %s, DSP %s' % (f.get('Logic utilization (in ALMs)', '?'), f.get('Total RAM Blocks', '?'),
                                               f.get('Total DSP Blocks', '?')))
    print('Timing: %d slack entries, %d negative' % (len(worst), len(neg)))
    print('Tightest: ' + '; '.join('%s %s %.3f ns' % (t, c.split('|')[1] if '|' in c else c, s) for (t, c), s in tight))
    others = sorted(n for n in os.listdir(REL) if n.startswith(os.path.basename(stem).split('_')[0] + '_')
                    and not n.startswith(os.path.basename(stem)))
    if others:
        print('older files in releases/ (git rm them when this release is out): ' + ', '.join(others))
    return 1 if neg else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
