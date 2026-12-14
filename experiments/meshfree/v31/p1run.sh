#!/bin/bash
# round 31 P1: redraw + rebuild the "site" subjects with N31_SITE=1 (paid: one NB2 sheet $0.08 + list ~$0.05 + kind ~$0.023 each).
# Caps: wonders.py CAP 1.48 (spend ledger), N19_FAL_CAP 0.88 (wonders fal ledger: 0.72 + two sheets), M18_LLM_CAP 3.80, budget30 $2.00.
# The old caches of each subject are moved to v31/cache/p1_backup/ first (restore by copying them back). The key is read inside this
# script from the owner's env file and never printed.
set -u
MF=$(cd "$(dirname "$0")/.." && pwd); BK=$MF/v31/cache/p1_backup
PY=/c/Users/utkar/mc-voxel-builder/pipeline/.venv/Scripts/python.exe
export MC_BLOCKS=/c/Users/utkar/mcvb-meshfree/mc-blocks PYTHONIOENCODING=utf-8 N31_SITE=1 N19_FAL_CAP=0.88 M18_LLM_CAP=3.80 N23_A=1 N24_STATE=1 N19_PROUD=1
export FAL_KEY="$(grep '^FAL_KEY' /c/Users/utkar/mcvb-stamping/.env | head -1 | cut -d= -f2- | tr -d '\r')"
for s in "$@"; do
  cd $MF
  for f in v17/cache/panels/$s v18/cache/list_sonnet_${s}_s_m_p_r.json v27/cache/pal_$s.json v27/cache/pal_$s.png v31/cache/kind31_$s.json wonders/raw/o5_$s.png wonders/sheets/o5_${s}_sheet.json wonders/sheets/o5_${s}_sheet.png wonders/views/$s wonders/views/o5_$s wonders/models/$s wonders/renders/$s.png; do
    [ -e $f ] || continue
    [ -e $BK/$f ] || { mkdir -p $BK/$(dirname $f); cp -r $f $BK/$f; }
    rm -rf $f
  done
  ( cd $MF/wonders && $PY wonders.py one $s ) > $MF/v31/cache/p1_$s.log 2>&1
  echo "P1 $s exit $? $(grep -hE 'SITE31|KIND31|done \(spent|HARD CAP|CAP:|Traceback|NO SHEET' $MF/v31/cache/p1_$s.log | tr '\n' ' ' | cut -c1-400)"
  mkdir -p $MF/v29/runs/W_site/models; rm -rf $MF/v29/runs/W_site/models/w_$s; [ -d $MF/wonders/models/$s ] && cp -r $MF/wonders/models/$s $MF/v29/runs/W_site/models/w_$s
done
cd $MF && git checkout -- wonders/run19.json; echo P1DONE
