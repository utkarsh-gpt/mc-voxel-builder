import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, numpy as np
E=f"{MFROOT}"
sys.path.insert(0,f"{E}/v2"); sys.path.insert(0,f"{E}/scripts"); sys.path.insert(0,f"{E}/v8/sheet")
import lib, lv8; lv8.install(); sys.path.append(f"{E}/v8"); import extras
from evaluate import drawing_metrics
from compare import load
SEL=json.load(open(f"{E}/v14/hybrid_sel.json")); B=json.load(open(f"{E}/v14/baseline14.json")); M={r["input"]:r for r in json.load(open(f"{E}/v14/run14_metrics.json"))}
OUT = {}
print("subject | v8 thin(orig4) | P14 thin(orig4) | P14 thin(own views) | P14 match(own) | v8 thin(own P14 views)")
for s in B:
    S0=lib.SUBJECTS[s]; Vo={v:lib.load_view(p) for v,p in S0["views"].items()}
    Vp={v:lib.load_view(p) for v,p in SEL[s]["views"].items()}
    m14,_,_,_=load(M[f"P14_{s}"]["model"]); m8,_,_,_=load(f"{E}/v8/results/{s}__V8/model.json")
    a=drawing_metrics(Vo,m14); b=drawing_metrics(Vp,m14); c=drawing_metrics(Vp,m8); d=drawing_metrics(Vo,m8)
    OUT[s] = dict(v8_orig=d["thin_recall"], p14_orig=a["thin_recall"], p14_orig_match=a["drawing_match"], p14_own=b["thin_recall"], p14_own_match=b["drawing_match"], v8_on_p14panels=c["thin_recall"], v8_on_p14panels_match=c["drawing_match"])
    print(f"{s:17s} v8 own-draw {d['thin_recall']} | P14 vs orig {a['thin_recall']} (match {a['drawing_match']}) | P14 vs own panels {b['thin_recall']} (match {b['drawing_match']}, yaw {b['yaw']}) | v8 model vs P14 panels {c['thin_recall']} (match {c['drawing_match']})")

import json; json.dump(OUT, open(f"{E}/v15/own_views.json", "w"), indent=1)
