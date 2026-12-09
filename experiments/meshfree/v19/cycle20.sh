#!/bin/bash
# rebuild the five test builds from their sheets, render, validate. usage: cycle.sh <tag>
cd "$(dirname "$0")"
PY="${PY:-python}"     # a python with numpy, scipy, scikit-image, pillow
S="${TMPDIR:-/tmp}"
export PYTHONIOENCODING=utf-8 MC_BLOCKS="${MC_BLOCKS:?set MC_BLOCKS to the mc-blocks folder of the repo}"
date
$PY old20.py castle tavern > "$S/$1.old.log" 2>&1; grep -E "Traceback|Error" "$S/$1.old.log" | cut -c1-300
$PY new19.py build robarts university_college mississauga_ss > "$S/$1.log" 2>&1; grep -E "Traceback|Error" "$S/$1.log" | cut -c1-300
date
$PY - <<'PYEOF'
import json, collections
R=json.load(open("run19.json")); Q=json.load(open("run20.json"))
for k,r in [(f"M18_{s}", R[f"M18_{s}"]) for s in ("robarts","university_college","mississauga_ss")]+list(Q.items()):
    c=r.get("colour") or {}
    print(k, r["dims"], r["blocks"], "pieces", r["pieces"], "glass", r["glass"], "recessed", r.get("recessed"), "landed", r["landed"], "/", r["placements"])
    print("   materials", [(m["name"], m["named"], "->", m["block"], m["share"]) for m in c.get("materials", [])])
    d=json.load(open("../"+r["model"])); pal=d["palette"]; cc=collections.Counter(v["b"] for v in d["voxels"]); n=sum(cc.values())
    print("   blocks", [(pal[a]["id"], round(x/n,3)) for a,x in cc.most_common(8)])
PYEOF
$PY new19.py show 2>&1 | tail -3
$PY - <<'PYEOF'
import sys, os, json
sys.path.insert(0, os.path.abspath("../../../pipeline")); import mc_render as MR
from PIL import Image
Q=json.load(open("run20.json")); O=json.load(open("../v18/run18.json"))
for s in ("castle","tavern"):
    im=Image.new("RGB",(4*450, 2*450),"white")
    for row,(r) in enumerate((O[f"M18_sonnet_{s}"], Q[f"R20_{s}"])):
        for k,az in enumerate((35,125,215,305)):
            pic,_=MR.render("../"+r["model"], azim=az, elev=18, size=450); im.paste(pic.resize((450,450)), (k*450, row*450))
    im.save(f"renders/r20_{s}.png"); print(s, im.size)
PYEOF
$PY valid19.py 2>&1 | grep -E "^(robarts|university|mississ)" | cut -c1-330
M18_OFFLINE=1 $PY valid19.py r20 2>&1 | grep -E "^(castle|tavern)|Traceback|Error" | cut -c1-330
date
