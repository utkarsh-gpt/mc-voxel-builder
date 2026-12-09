#!/bin/bash
# round 23: one full cycle (v19/cycle22.sh: every test build from its sheet to the final model, renders, valid19) for one
# variant, then the outputs are kept under v23/runs/<tag>/.   usage: [N23_A=1] [N23_B=1] bash cycle23.sh <tag>
# Lists come from the cache only (M18_OFFLINE=1 is forced): no LLM call, no fal call.
set -u
cd "$(dirname "$0")"; V23=$(pwd); MF=$(dirname "$V23")
export M18_OFFLINE=1 LOGDIR="${LOGDIR:-/tmp/r23}"; mkdir -p "$LOGDIR" "$V23/runs/$1/models"
L18=$(wc -l < "$MF/v18/llm_ledger.jsonl"); LF=$(wc -l < "$MF/v19/fal_ledger.jsonl")
echo "variant $1: N23_A=${N23_A:-} N23_B=${N23_B:-}" | tee "$V23/runs/$1/cycle.txt"
bash "$MF/v19/cycle22.sh" "$1" 2>&1 | tee -a "$V23/runs/$1/cycle.txt"
cp "$MF/v19/run19.json" "$MF/v19/run20.json" "$MF/v19/valid19.json" "$V23/runs/$1/"
for d in "$MF"/v18/results/m18_{robarts,university_college,mississauga_ss,st_james}__V8 "$MF"/v18/results/r20_*__V8; do
  n=$(basename "$d" __V8); mkdir -p "$V23/runs/$1/models/$n"; cp "$d"/model.json "$d"/features.json "$V23/runs/$1/models/$n/" 2>/dev/null; done
for s in robarts university_college mississauga_ss st_james; do cp "$MF/v19/renders/$s.png" "$V23/runs/$1/show_$s.png"; cp "$MF/v19/renders/valid_$s.png" "$V23/runs/$1/" 2>/dev/null; done
cp "$MF/v19/renders/r22_small.png" "$V23/runs/$1/small.png"
cp "$LOGDIR/$1".*log "$V23/runs/$1/" 2>/dev/null
echo "ledger lines: llm $L18 -> $(wc -l < "$MF/v18/llm_ledger.jsonl"), fal $LF -> $(wc -l < "$MF/v19/fal_ledger.jsonl")" | tee -a "$V23/runs/$1/cycle.txt"
