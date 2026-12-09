#!/bin/bash
# round 22: rebuild every test build from its sheet / drawings, render, validate.   usage: bash cycle22.sh <tag>
#   large (LLM-sized): robarts university_college mississauga_ss        small, new list (materials + spires): castle tavern pagoda onion_church santorini_chapel
#   small, old list (no materials, no spire kind; regression): fox bus panda
cd "$(dirname "$0")"
PY="${PY:-python}"     # a python with numpy, scipy, scikit-image, pillow
S="${LOGDIR:-${TMPDIR:-/tmp}}"
export PYTHONIOENCODING=utf-8 MC_BLOCKS="${MC_BLOCKS:?set MC_BLOCKS to the mc-blocks folder of the repo}" N19_PROUD=1 M18_LLM_CAP=${M18_LLM_CAP:-2.6}
date
$PY old20.py castle tavern pagoda onion_church santorini_chapel > "$S/$1.old.log" 2>&1; grep -E "Traceback|Error" -A 6 "$S/$1.old.log" | cut -c1-300
M18_OFFLINE=1 N19_NOMAT=1 N21_NOSPIRE=1 N22_NOROOF=1 $PY old20.py fox bus panda > "$S/$1.reg.log" 2>&1; grep -E "Traceback|Error" -A 6 "$S/$1.reg.log" | cut -c1-300
$PY new19.py build robarts university_college mississauga_ss st_james > "$S/$1.log" 2>&1; grep -E "Traceback|Error" -A 6 "$S/$1.log" | cut -c1-300
date
$PY - <<'PYEOF'
import json
R=json.load(open("run19.json")); Q=json.load(open("run20.json"))
for k,r in [(f"M18_{s}", R[f"M18_{s}"]) for s in ("robarts","university_college","mississauga_ss","st_james")]+list(Q.items()):
    print(k, r["dims"], r["blocks"], "pieces", r["pieces"], "glass", r["glass"], "recessed", r.get("recessed"), "landed", r["landed"], "/", r["placements"], "list $", round(r.get("list_usd") or 0, 4))
    for q in r.get("spires") or []: print("     spire", {a: q.get(a) for a in ("name", "status", "x", "z", "y0", "y1", "ranks")})
PYEOF
$PY new19.py show 2>&1 | tail -3
$PY - <<'PYEOF'
import json
import render21; MR = render21.mr()
from PIL import Image
Q=json.load(open("run20.json")); O=json.load(open("../v18/run18.json"))
subs=["castle","tavern","pagoda","onion_church","santorini_chapel","fox","bus","panda"]
im=Image.new("RGB",(len(subs)*380, 2*380),"white")
for k,s in enumerate(subs):
    for row,r in enumerate((O[f"M18_sonnet_{s}"], Q[f"R20_{s}"])):
        pic,_=MR.render("../"+r["model"], azim=35, elev=18, size=380); im.paste(pic.resize((380,380)), (k*380, row*380))
im.save("renders/r22_small.png"); print("small", im.size)
PYEOF
$PY valid19.py robarts university_college mississauga_ss st_james 2>&1 | grep -E "^(robarts|university|mississ|st_james)" | cut -c1-330
M18_OFFLINE=1 $PY valid19.py r20 2>&1 | grep -E "^(castle|tavern)|Traceback|Error" | cut -c1-330
date
