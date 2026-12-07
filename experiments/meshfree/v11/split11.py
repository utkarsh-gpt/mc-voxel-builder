#!/usr/bin/env python3
"""round 11: register the NB2 sheet (2x2: front(pasted user drawing) | right / back | top) and run the v8 split8 parser/validator on it."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v11"; SH = f"{HERE}/sheets"
sys.path.insert(0, f"{E}/v8/sheet"); sys.path.append(f"{E}/v7/sheet"); import split8
split8.V7S = SH; split8.HERE = HERE
os.makedirs(SH, exist_ok=True); rp = f"{HERE}/split11_report.json"; allrep = json.load(open(rp)) if os.path.exists(rp) else {}
for s in sys.argv[1:]:
    tag = f"o5_{s}"; Image.open(f"{HERE}/raw/{tag}.png").convert("RGB").save(f"{SH}/{tag}_sheet.png")
    json.dump({"rows": 2, "cols": 2, "order": ["front", "right", "back", "top"]}, open(f"{SH}/{tag}_sheet.json", "w"))
    keep, rep, iso = split8.process(tag); allrep[tag] = {"views": keep, "iso": iso, "checks": rep}
    print(tag, "kept", rep["kept"], "dropped", rep["dropped"], "cells", rep["cells"])
json.dump(allrep, open(rp, "w"), indent=1)
