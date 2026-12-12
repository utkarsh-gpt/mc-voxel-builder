#!/bin/bash
# round 29: one full cycle of every test build (5 photo builds incl. the cathedral + castle tavern pagoda onion_church santorini_chapel
# + fox bus panda regression) with the base env exported: N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1, P_calm_two
# defaults (no N27_* set), plus whatever N29_* switches the caller exports. Outputs in v29/runs/<tag>/ (+ plans/), ledger shas.
#   usage: [N29_X=1 ...] bash cycle29.sh <tag>      (cycles share v19/run19.json: run SEQUENTIALLY)
set -u
cd "$(dirname "$0")"; V29=$(pwd); MF=$(dirname "$V29")
export N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1 PY="${PY:?set PY to your python (round 30 B5)}" MC_BLOCKS="${MC_BLOCKS:?set MC_BLOCKS to the repo mc-blocks folder}" LOGDIR="${LOGDIR:-/tmp/r29_$1}"
mkdir -p "$V29/runs" "$MF/v27/cache"; rm -f "$MF"/v27/cache/pal_*.json "$MF"/v27/cache/pal_*.png
bash "$MF/v25/cycle25.sh" "r29_$1" > "/tmp/r29_$1.cycle.out" 2>&1
rm -rf "$V29/runs/$1"; mv "$MF/v25/runs/r29_$1" "$V29/runs/$1"
mkdir -p "$V29/runs/$1/plans"; cp "$MF"/v27/cache/pal_* "$V29/runs/$1/plans/" 2>/dev/null
env | grep -E "^N(19|2[3-9])_" | sort > "$V29/runs/$1/switches.txt"; tail -3 "$V29/runs/$1/cycle.txt"
