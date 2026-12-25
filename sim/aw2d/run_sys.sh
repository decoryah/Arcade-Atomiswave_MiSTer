#!/bin/bash
# run_sys.sh [args...]: builds the frame player's bench in WSL (~/build_aw/aw2d_sys) and runs it. See tb_sys.cpp.
set -e
R=/mnt/c/repos/atomiswave-mister/mister
B=${BDIR:-~/build_aw/aw2d_sys}
mkdir -p $B
export PATH=~/tools/oss-cad-suite/bin:$PATH
if [ -z "$NOBUILD" ]; then
verilator --cc --exe --build -j 8 -O3 -Wno-fatal -Wno-WIDTH --top-module aw2d_sys -Mdir $B $EXTRA \
  -CFLAGS "-O2 -std=c++17 $EXTRA_CFLAGS" \
  $R/rtl/aw2d_ddrarb.sv $R/rtl/aw2d_fbw.sv $R/rtl/aw2d_scanout.sv $R/rtl/bram_be.sv $R/rtl/aw2d_tex.sv $R/rtl/aw2d_core.sv \
  $R/rtl/aw2d_lb.sv $R/rtl/aw2d_sys.sv $R/sim/aw2d/tb_sys.cpp \
  > $B/build.log 2>&1 || { grep -E "%Error|error:" -A3 $B/build.log | head -60; exit 1; }
fi
$B/Vaw2d_sys "$@"
