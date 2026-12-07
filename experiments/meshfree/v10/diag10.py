#!/usr/bin/env python3
"""per-panel registration diagnostics: height relative to the same sheet's front panel, aspect, IoU vs original front (bbox-normalised)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, os
import numpy as np
E = f"{MFROOT}"; V9 = f"{E}/v9"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/scripts")
import lib, lv8; lv8.install()
SPL = json.load(open(f"{V9}/split9_report.json"))
def iou(a, b): return float((a & b).sum() / max((a | b).sum(), 1))
def rsz(m, sh): return lib.rs(m, sh)
out = {}
for s in ("castle", "tavern", "fox", "bus"):
    O = lib.load_view(lib.SUBJECTS[s]["views"]["front"]); Om = O["mask"]; oa = Om.shape[1] / Om.shape[0]
    for opt in ("o1", "o4", "o4r"):
        tag = f"{opt}_{s}"
        if tag not in SPL: continue
        views = SPL[tag]["views"]; res = {}
        # raw cell heights from the sheet's own front cell (o1: the cropped original front pasted on the sheet)
        cell_front = f"{V9}/views/{tag}/front.png" if os.path.exists(f"{V9}/views/{tag}/front.png") else None
        Vs = {}
        for v, p in views.items():
            if v == "front" and opt == "o1": p = cell_front or p
            if not p or not os.path.exists(p): continue
            Vs[v] = lib.load_view(p)
        fb = Vs["front"]["box"]; fh = fb[1] - fb[0]; fw = fb[3] - fb[2]
        for v, V in Vs.items():
            b = V["box"]; h = b[1] - b[0]; w = b[3] - b[2]; m = V["mask"]
            r = {"h": int(h), "w": int(w), "rh": round(h / fh, 3), "aspect": round(w / h, 3)}
            if v == "front":
                r["iou_vs_orig_front"] = round(iou(rsz(m, Om.shape), Om), 3); r["aspect_ratio_vs_orig"] = round((w / h) / oa, 3)
            if v == "back":
                r["iou_vs_mirror_front"] = round(iou(rsz(m, Om.shape), Om[:, ::-1]), 3); r["aspect_ratio_vs_orig"] = round((w / h) / oa, 3)
            res[v] = r
        out[tag] = {"orig_front_aspect": round(oa, 3), "panels": res}
        print(tag, "origA", round(oa, 2), {v: (r["rh"], r["aspect"], r.get("iou_vs_orig_front", r.get("iou_vs_mirror_front"))) for v, r in res.items()})
json.dump(out, open("diag10.json", "w"), indent=1)
