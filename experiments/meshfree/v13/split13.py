#!/usr/bin/env python3
"""round 13: register (a) the NB2 sheet o5 (2x2: front | right / back | top) and (b) the Qwen side o1 ([user front | right]) with the v8 split8 parser."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v13"; SH = f"{HERE}/sheets"
sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/v2"); sys.path.append(f"{E}/v7/sheet"); import split8
split8.V7S = SH; split8.HERE = HERE
sys.path.insert(0, f"{E}/v8"); import lib, extras
G = 60
rp = f"{HERE}/split13_report.json"; allrep = json.load(open(rp)) if os.path.exists(rp) else {}
for s in sys.argv[1:]:
    tag = f"o5_{s}"; Image.open(f"{HERE}/raw/{tag}.png").convert("RGB").save(f"{SH}/{tag}_sheet.png")
    json.dump({"rows": 2, "cols": 2, "order": ["front", "right", "back", "top"]}, open(f"{SH}/{tag}_sheet.json", "w"))
    keep, rep, iso = split8.process(tag); allrep[tag] = {"views": keep, "iso": iso, "checks": rep}; print(tag, "kept", rep["kept"], "dropped", rep["dropped"], "cells", rep["cells"])
    tag = f"o1_{s}"; a = Image.open(f"{HERE}/inputs/{s}_front_1024.png").convert("RGB"); b = Image.open(f"{HERE}/raw/o1_{s}_right.png").convert("RGB")
    W = 2 * 1024 + 3 * G; im = Image.new("RGB", (W, 1024 + G), "white"); im.paste(a, (G, G // 2)); im.paste(b, (2 * G + 1024, G // 2)); im.save(f"{SH}/{tag}_sheet.png")
    json.dump({"rows": 1, "cols": 2, "order": ["front", "right"]}, open(f"{SH}/{tag}_sheet.json", "w"))
    keep, rep, iso = split8.process(tag); keep["front"] = lib.SUBJECTS[s]["views"]["front"]
    allrep[tag] = {"views": keep, "iso": iso, "checks": rep}; print(tag, "kept", rep["kept"], "dropped", rep["dropped"], "cells", rep["cells"])
json.dump(allrep, open(rp, "w"), indent=1)
