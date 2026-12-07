import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, numpy as np
from scipy import ndimage
E = f"{MFROOT}"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v8/sheet")
import lib, lv8; lv8.install()
sys.path.append(f"{E}/v8"); import extras
from evaluate import drawing_metrics
from compare import load, norm_iou
out = {}
for s in ("castle","tavern","fox","bus","pagoda", "santorini_chapel", "onion_church", "panda"):
    S0 = lib.SUBJECTS[s]; A, _, _, _ = load(S0["base"]); Vo = {v: lib.load_view(p) for v, p in S0["views"].items()}; od = f"{E}/v8/results/{s}__V8"; Bm, _, _, _ = load(f"{od}/model.json"); rep = json.load(open(f"{od}/report.json")); C = rep["checks"]
    dm = drawing_metrics(Vo, Bm); ful = round(float((ndimage.binary_fill_holes(Bm).sum() / Bm.size) / (ndimage.binary_fill_holes(A).sum() / A.size)), 2)
    out[s] = dict(route=rep["route"]["route"], dims=rep["dims"], ghost_pct=round(100 * C["a_ghost_grid"]["value"], 1), match=dm["drawing_match"], thin=dm["thin_recall"], iou=round(norm_iou(A, Bm)[0], 3), fullness=ful, clean=rep["cleanliness"]["score"], llm=rep["llm_called"], tripo_dims=list(A.shape))
    print(s, out[s])
json.dump(out, open("baseline14.json", "w"), indent=1)
