#!/bin/bash
# round 26: one full cycle (base A env from v25/cycle25.sh + whatever N26_* / N24_* switches are exported by the caller),
# outputs in v26/runs/<tag>/, ledger shas before/after.   usage: [N26_X=1 ...] bash cycle26.sh <tag>
set -u
cd "$(dirname "$0")"; V26=$(pwd); MF=$(dirname "$V26")
export PY="${PY:?set PY to your python (round 30 B5)}" MC_BLOCKS="${MC_BLOCKS:?set MC_BLOCKS to the repo mc-blocks folder}" LOGDIR="${LOGDIR:-/tmp/r26_$1}"
bash "$MF/v25/cycle25.sh" "r26_$1" > "/tmp/r26_$1.cycle.out" 2>&1
rm -rf "$V26/runs/$1"; mv "$MF/v25/runs/r26_$1" "$V26/runs/$1"
env | grep -E "^N2[3-6]_" | sort > "$V26/runs/$1/switches.txt"; tail -3 "$V26/runs/$1/cycle.txt"
