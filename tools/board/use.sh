#!/bin/bash
# use.sh <Atomiswave_<build>.rbf in /media/fat/aw_hold>: make it the only Atomiswave core in _Arcade/cores, there named
# AtomiswaveDV1_<build>.rbf (the core the DV1 .mra files ask for since 2026-11-30); the one it replaces goes back to
# aw_hold under its old name
ssh -o BatchMode=yes mister "cd /media/fat/_Arcade/cores; for f in Atomiswave_*.rbf; do [ -f \"\$f\" ] && mv \"\$f\" /media/fat/aw_hold/; done; for f in AtomiswaveDV1_*.rbf; do [ -f \"\$f\" ] && mv \"\$f\" \"/media/fat/aw_hold/Atomiswave_\${f#AtomiswaveDV1_}\"; done; mv /media/fat/aw_hold/$1 AtomiswaveDV1_${1#Atomiswave_}; ls | grep -i atomis"
