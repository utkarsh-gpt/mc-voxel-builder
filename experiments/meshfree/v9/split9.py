#!/usr/bin/env python3
"""compose each option's outputs into one sheet (+json layout) and run the v8 split8 parser/validator on it."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
import numpy as np
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v9"; SH = f"{HERE}/sheets"
sys.path.insert(0, f"{E}/v8/sheet"); sys.path.append(f"{E}/v7/sheet"); import split8
split8.V7S = SH; split8.HERE = HERE
G = 60
def stack(rows, W):
    rows = [[Image.open(p).convert("RGB") for p in r] for r in rows]; out = []
    for r in rows:
        cw = (W - G * (len(r) + 1)) // len(r); ims = [i.resize((cw, int(i.height * cw / i.width))) for i in r]; h = max(i.height for i in ims)
        row = Image.new("RGB", (W, h + G), "white")
        for k, i in enumerate(ims): row.paste(i, (G + k * (cw + G), G // 2 + (h - i.height) // 2))
        out.append(row)
    im = Image.new("RGB", (W, sum(r.height for r in out) + G), "white"); y = G // 2
    for r in out: im.paste(r, (0, y)); y += r.height
    return im
def compose(opt, s):
    tag = f"o{opt}_{s}"; R = f"{HERE}/raw"; opt = 4 if opt == "4r" else int(opt)
    if opt == 1:
        ps = [f"{HERE}/inputs/{s}_front_1024.png"] + [f"{R}/o1_{s}_{v}.png" for v in ("right", "back", "top")]
        if not all(map(os.path.exists, ps)): return None
        stack([ps[:2], ps[2:]], 2048).save(f"{SH}/{tag}_sheet.png"); meta = {"rows": 2, "cols": 2, "order": ["front", "right", "back", "top"]}
    elif opt == 2:
        a, b = f"{R}/o2_{s}_A.png", f"{R}/o2_{s}_B.png"
        if not (os.path.exists(a) and os.path.exists(b)): return None
        A = Image.open(a).convert("RGB"); B = Image.open(b).convert("RGB"); W = 2048
        A = A.resize((W, int(A.height * W / A.width))); B = B.resize((W, int(B.height * W / B.width)))
        im = Image.new("RGB", (W, A.height + B.height + G), "white"); im.paste(A, (0, 0)); im.paste(B, (0, A.height + G)); im.save(f"{SH}/{tag}_sheet.png")
        meta = {"rows": 3, "cols": 2, "order": ["front", "back", "right", "left", "top", "iso"]}
    else:
        p = f"{R}/{tag}.png"
        if not os.path.exists(p): return None
        Image.open(p).convert("RGB").save(f"{SH}/{tag}_sheet.png"); meta = {"rows": 2, "cols": 3, "order": ["front", "back", "top", "right", "left", "iso"]}
    json.dump(meta, open(f"{SH}/{tag}_sheet.json", "w")); return tag
if __name__ == "__main__":
    os.makedirs(SH, exist_ok=True); rp = f"{HERE}/split9_report.json"; allrep = json.load(open(rp)) if os.path.exists(rp) else {}
    for a in sys.argv[1:]:
        opt, s = a.split("_")[0][1:], a.split("_", 1)[1]; tag = compose(opt, s)
        if not tag: print("missing", a); continue
        keep, rep, iso = split8.process(tag)
        if opt == "1":   # option 1's front is the pipeline's own drawing: use the original file (not the re-split cell) for the front
            keep["front"] = __import__("lib").SUBJECTS[s]["views"]["front"]
        allrep[tag] = {"views": keep, "iso": iso, "checks": rep}
        print(tag, "kept", rep["kept"], "dropped", rep["dropped"], "cells", rep["cells"])
    json.dump(allrep, open(rp, "w"), indent=1)
