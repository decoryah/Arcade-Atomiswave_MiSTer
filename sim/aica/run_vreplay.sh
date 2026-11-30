#!/bin/bash
# run_vreplay.sh <trace.bin> [args...]: builds vreplay (voice.h against an AICA trace) in WSL and runs it.
set -e
B=~/build_aw/aica_voice
mkdir -p $B
g++ -O2 -std=c++17 -o $B/vreplay /mnt/c/repos/atomiswave-mister/mister/sim/aica/vreplay.cpp
$B/vreplay "$@"
