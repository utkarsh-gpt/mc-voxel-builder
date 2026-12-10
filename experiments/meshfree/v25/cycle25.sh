#!/bin/bash
# round 25: one full base cycle (N23_A=1, N24_STATE=1, cycle22 defaults N19_PROUD=1 M18_LLM_CAP=2.6, M18_OFFLINE=1) incl. the
# cathedral, through v24/cycle24.sh; outputs moved to v25/runs/<tag>/. Ledgers checked before/after. usage: bash cycle25.sh <tag>
set -u
cd "$(dirname "$0")"; V25=$(pwd); MF=$(dirname "$V25")
export N19_PROUD=1 M18_LLM_CAP=${M18_LLM_CAP:-2.6} N24_STATE=1 N24_EXTRA="${N24_EXTRA:-cathedral}" LOGDIR="${LOGDIR:-/tmp/r25}"; mkdir -p "$LOGDIR"
sha() { sha256sum "$1" 2>/dev/null | cut -c1-12; }
B="llm $(sha "$MF/v18/llm_ledger.jsonl") fal19 $(sha "$MF/v19/fal_ledger.jsonl") fal24 $(sha "$MF/v24/fal_ledger.jsonl")"
bash "$MF/v24/cycle24.sh" "r25_$1"
rm -rf "$V25/runs/$1"; mkdir -p "$V25/runs"; mv "$MF/v24/runs/r25_$1" "$V25/runs/$1"
A="llm $(sha "$MF/v18/llm_ledger.jsonl") fal19 $(sha "$MF/v19/fal_ledger.jsonl") fal24 $(sha "$MF/v24/fal_ledger.jsonl")"
echo "ledger sha before: $B" | tee -a "$V25/runs/$1/cycle.txt"; echo "ledger sha after:  $A" | tee -a "$V25/runs/$1/cycle.txt"
