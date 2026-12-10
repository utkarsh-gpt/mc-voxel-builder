#!/bin/bash
# round 24: one full cycle of EVERY test build with round 23 track A on (N23_A=1, the new base), lists from the cache only
# (M18_OFFLINE=1 forced), then the outputs are kept under v24/runs/<tag>/.
#   usage: [N24_FRAME=1 [N24_FRAME_RULES=...]] [N24_EXTRA="cathedral st_james_S ..."] bash cycle24.sh <tag>
# N24_EXTRA: round-24 sheet subjects built after the standard set (their lists must already be cached).
set -u
cd "$(dirname "$0")"; V24=$(pwd); MF=$(dirname "$V24")
export N23_A=1 M18_OFFLINE=1 PYTHONIOENCODING=utf-8 LOGDIR="${LOGDIR:-/tmp/r24}"; mkdir -p "$LOGDIR" "$V24/runs/$1/models"
L18=$(wc -l < "$MF/v18/llm_ledger.jsonl"); LF=$(cat "$V24/fal_ledger.jsonl" 2>/dev/null | wc -l)
rm -f "$V24/frame24_log.json"
echo "variant $1: N23_A=1 N24_FRAME=${N24_FRAME:-} RULES=${N24_FRAME_RULES:-all} EXTRA=${N24_EXTRA:-}" | tee "$V24/runs/$1/cycle.txt"
bash "$MF/v19/cycle22.sh" "$1" 2>&1 | tee -a "$V24/runs/$1/cycle.txt"
if [ -n "${N24_EXTRA:-}" ]; then
  (cd "$MF/v19" && $PY new19.py build $N24_EXTRA > "$LOGDIR/$1.extra.log" 2>&1; grep -E "Traceback|Error" -A 6 "$LOGDIR/$1.extra.log" | cut -c1-300
   $PY valid19.py $N24_EXTRA 2>&1 | grep -E "^[a-z_]+ \{" | cut -c1-330) | tee -a "$V24/runs/$1/cycle.txt"
fi
cp "$MF/v19/run19.json" "$MF/v19/run20.json" "$MF/v19/valid19.json" "$V24/runs/$1/"; cp "$V24/frame24_log.json" "$V24/runs/$1/" 2>/dev/null
for d in "$MF"/v18/results/m18_*__V8 "$MF"/v18/results/r20_*__V8; do
  n=$(basename "$d" __V8); mkdir -p "$V24/runs/$1/models/$n"; cp "$d"/model.json "$d"/features.json "$V24/runs/$1/models/$n/" 2>/dev/null; done
cp "$LOGDIR/$1".*log "$V24/runs/$1/" 2>/dev/null
echo "ledger lines: llm $L18 -> $(wc -l < "$MF/v18/llm_ledger.jsonl"), round-24 fal $LF -> $(cat "$V24/fal_ledger.jsonl" 2>/dev/null | wc -l)" | tee -a "$V24/runs/$1/cycle.txt"
