#!/bin/bash
# round 27: one full cycle (base A2 env from v25/cycle25.sh: N19_PROUD=1 M18_LLM_CAP=2.6 N24_STATE=1 N23_A=1 M18_OFFLINE=1, cathedral
# extra) + whatever N27_* / N24_FRAME switches the caller exports. Outputs in v27/runs/<tag>/ (+ plans/ = the palette plans of the
# cycle), ledger shas before/after.   usage: [N27_X=1 ...] bash cycle27.sh <tag>      (cycles share v19/run19.json: run SEQUENTIALLY)
set -u
cd "$(dirname "$0")"; V27=$(pwd); MF=$(dirname "$V27")
export N19_PROUD=1 PY="${PY:?set PY to your python (round 30 B5)}" MC_BLOCKS="${MC_BLOCKS:?set MC_BLOCKS to the repo mc-blocks folder}" LOGDIR="${LOGDIR:-/tmp/r27_$1}"
mkdir -p "$V27/cache" "$V27/runs"; rm -f "$V27"/cache/pal_*.json "$V27"/cache/pal_*.png
bash "$MF/v25/cycle25.sh" "r27_$1" > "/tmp/r27_$1.cycle.out" 2>&1
rm -rf "$V27/runs/$1"; mv "$MF/v25/runs/r27_$1" "$V27/runs/$1"
mkdir -p "$V27/runs/$1/plans"; cp "$V27"/cache/pal_* "$V27/runs/$1/plans/" 2>/dev/null
env | grep -E "^N(19|2[3-7])_" | sort > "$V27/runs/$1/switches.txt"; tail -3 "$V27/runs/$1/cycle.txt"
