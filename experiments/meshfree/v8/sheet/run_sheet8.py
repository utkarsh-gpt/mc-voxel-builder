#!/usr/bin/env python3
"""run v8 on the v8-parsed sheets (cached Sonnet parts of the same object, no LLM call) + the same sheet without its top panel
(ghost-grid % with vs without the top view). Metrics vs the ORIGINAL 4 drawings + Tripo + cleanliness."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, importlib.util, traceback
import numpy as np
from scipy import ndimage
E = f"{MFROOT}"; HERE = f"{E}/v8/sheet"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/scripts")
import lib
sys.path.insert(0, HERE); import lv8; lv8.install()
from evaluate import drawing_metrics
from compare import load, norm_iou
sp = importlib.util.spec_from_file_location("v8b", f"{E}/v8/build.py"); B8 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B8)
sp7 = importlib.util.spec_from_file_location("rs7", f"{E}/v7/sheet/run_sheet.py")
SPL = json.load(open(f"{HERE}/split8_report.json"))
def fullness(B, A): return round(float((ndimage.binary_fill_holes(B).sum() / B.size) / (ndimage.binary_fill_holes(A).sum() / A.size)), 2)
def main(tags):
    rows = []; Vo_c = {}
    for tag in tags:
        subj = tag.split("_try")[0]; S0 = lib.SUBJECTS[subj]; info = SPL[tag]; n = tag.split("_try")[1]
        variants = [(f"{subj}_sheet{n}", info["views"])]
        if "top" in info["views"]: variants.append((f"{subj}_sheet{n}notop", {k: v for k, v in info["views"].items() if k != "top"}))
        A, _, _, _ = load(S0["base"])
        if subj not in Vo_c: Vo_c[subj] = {v: lib.load_view(p) for v, p in S0["views"].items()}
        for name, views in variants:
            lib.SUBJECTS[name] = {"views": views, "base": S0["base"], "ref": S0.get("ref"), "organic": S0.get("organic")}
            B8.PARTS_ALIAS[name] = subj
            row = {"subject": subj, "input": tag + (" (no top)" if name.endswith("notop") else ""), "views_used": ",".join(views)}
            try:
                B8.build(name)
                od = f"{E}/v8/results/{name}__V8"; Bm, Bc, _, _ = load(f"{od}/model.json"); rep = json.load(open(f"{od}/report.json")); C = rep["checks"]
                dm = drawing_metrics(Vo_c[subj], Bm)
                row.update(route=rep["route"]["route"], llm=rep["llm_called"], ghost_pct=round(100 * C["a_ghost_grid"]["value"], 1), ghost_fired=C["a_ghost_grid"]["fired"],
                           pair_fb=C.get("b_front/back", {}).get("value"), pair_rl=C.get("b_right/left", {}).get("value"),
                           match_orig4=dm["drawing_match"], thin_orig4=dm["thin_recall"], iou_tripo=round(norm_iou(A, Bm)[0], 3), fullness=fullness(Bm, A),
                           clean=rep["cleanliness"]["score"], dims=rep["dims"], model=f"{od}/model.json")
            except Exception as e:
                row.update(error=f"{type(e).__name__}: {e}"); traceback.print_exc()
            rows.append(row); print(json.dumps(row), flush=True)
    json.dump(rows, open(f"{HERE}/sheet8_metrics.json", "w"), indent=1)
if __name__ == "__main__": main(sys.argv[1:] or sorted(SPL))
