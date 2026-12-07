#!/usr/bin/env python3
"""run v7 on the split six-view sheets (4 sides + top where the panel passed validation) and compare with v7 on the original 4
drawings. Parts: the cached Sonnet parts of the same object (no LLM call). Metrics: pair IoUs, ghost-grid %, drawing match / thin
recall vs the sheet's own views AND vs the original 4 drawings, IoU vs Tripo, fullness, and the 3/4-view silhouette IoU."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, importlib.util
import numpy as np
from scipy import ndimage
E = f"{MFROOT}"; HERE = f"{E}/v7/sheet"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/scripts")
import lib
from evaluate import drawing_metrics
from compare import load, norm_iou, render
sp = importlib.util.spec_from_file_location("v7b", f"{E}/v7/build.py"); B7 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B7)
from skimage.transform import resize
SPL = json.load(open(f"{HERE}/split_report.json"))
def iso_iou(occ, iso_path):
    if not iso_path or not os.path.exists(iso_path): return None
    m = lib.load_view(iso_path)["mask"]; best = 0
    for k in range(4):
        o = np.rot90(occ, k, axes=(0, 2)); col = np.full(o.shape + (3,), 120, np.uint8)
        im = np.asarray(render(o, col, s=6)); sil = np.abs(im.astype(int) - 245).max(-1) > 10
        ys, xs = np.nonzero(sil); sil = sil[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        M = resize(m.astype(float), sil.shape, order=1) >= 0.5; best = max(best, float((M & sil).sum() / max((M | sil).sum(), 1)))
    return round(best, 3)
def fullness(B, A): return round(float((ndimage.binary_fill_holes(B).sum() / B.size) / (ndimage.binary_fill_holes(A).sum() / A.size)), 2)
def main(tags):
    rows = []; Vo_c = {}
    for tag in tags:
        subj = tag.split("_try")[0]; S0 = lib.SUBJECTS[subj]; info = SPL[tag]
        name = f"{subj}_sheet{tag.split('_try')[1]}"
        lib.SUBJECTS[name] = {"views": info["views"], "base": S0["base"], "ref": S0["ref"], "organic": S0.get("organic")}
        B7.PARTS_ALIAS[name] = subj
        B7.build(name)
        A, _, _, _ = load(S0["base"])
        if subj not in Vo_c: Vo_c[subj] = {v: lib.load_view(p) for v, p in S0["views"].items()}
        Vo = Vo_c[subj]; Vs = {v: lib.load_view(p) for v, p in info["views"].items()}
        for label, od in (("orig4", f"{E}/v7/results/{subj}__V7"), ("sheet", f"{E}/v7/results/{name}__V7")):
            if label == "orig4" and any(r["subject"] == subj and r["input"] == "orig4" for r in rows): continue
            Bm, Bc, _, _ = load(f"{od}/model.json"); rep = json.load(open(f"{od}/report.json")); C = rep["checks"]
            dm_o = drawing_metrics(Vo, Bm); dm_s = drawing_metrics(Vs, Bm) if label == "sheet" else dm_o
            rows.append({"subject": subj, "input": label if label == "orig4" else tag,
                         "views_used": ",".join(info["views"]) if label == "sheet" else ",".join(S0["views"]),
                         "pair_fb": C["b_front/back"]["value"], "pair_rl": C["b_right/left"]["value"], "ghost_pct": round(100 * C["a_ghost_grid"]["value"], 1),
                         "llm": rep["llm_called"], "route": rep["route"]["route"], "match_own": dm_s["drawing_match"], "match_orig4": dm_o["drawing_match"],
                         "thin_orig4": dm_o["thin_recall"], "iou_tripo": round(norm_iou(A, Bm)[0], 3), "fullness": fullness(Bm, A),
                         "iso_iou": iso_iou(Bm, info.get("iso")), "blocks_solid": rep.get("solid_blocks"), "dims": rep["dims"], "model": f"{od}/model.json"})
            print(json.dumps(rows[-1]), flush=True)
    json.dump(rows, open(f"{HERE}/sheet_metrics.json", "w"), indent=1)
if __name__ == "__main__": main(sys.argv[1:])
