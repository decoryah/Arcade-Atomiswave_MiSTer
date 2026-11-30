#!/bin/bash
# run_cart.sh: build and run the cartridge board bench (tb_cart.cpp on rtl/aw_cart.sv behind rtl/aw2d_ddrarb.sv) in
# ~/build_aw/cart. Argument: operations per image.
export PATH=~/tools/oss-cad-suite/bin:$PATH
S=$(cd "$(dirname "$0")" && pwd)
R=$S/../../rtl
B=${BDIR:-~/build_aw/cart}
mkdir -p $B
verilator --cc --exe --build -j 0 -O2 --sv -Wall -Wno-fatal -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL --top-module tb_cart_top -Mdir $B/obj -CFLAGS -I$S/../common -CFLAGS -O2 $R/aw_cart.sv $R/aw2d_ddrarb.sv $S/tb_cart_top.sv $S/tb_cart.cpp > $B/build.log 2>&1 || { grep -E "%Error|error:" -A3 $B/build.log | head -40; exit 1; }
grep -E "%Warning" $B/build.log | grep -v PINCONNECTEMPTY | head -20
$B/obj/Vtb_cart_top "$@"
