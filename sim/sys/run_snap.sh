#!/bin/bash
# run_snap.sh [options]: build (NOBUILD=1 skips) and run the video memory copy's bench (tb_snap.cpp) in ~/build_aw/snap.
# RTL=<file> runs it against another version of vram_snap.sv (e.g. the one-set design, with -old).
export PATH=~/tools/oss-cad-suite/bin:$PATH
S=$(cd "$(dirname "$0")" && pwd)
R=$S/../../rtl
B=${BDIR:-~/build_aw/snap}
mkdir -p $B
if [ -z "$NOBUILD" ]; then
verilator --cc --exe --build -j 0 -O3 --sv -Wall -Wno-fatal -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL --top-module vram_snap -Mdir $B/obj -CFLAGS -O2 ${RTL:-$R/vram_snap.sv} $S/tb_snap.cpp > $B/build.log 2>&1 || { grep -E "%Error|error:" -A3 $B/build.log | head -40; exit 1; }
fi
$B/obj/Vvram_snap "$@"
