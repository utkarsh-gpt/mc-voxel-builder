#!/usr/bin/env python3
"""v8 pipeline on v12 variants. P12 = pooled hybrid (o5+o4+o4r+o1), P12n = without top. (old doc: S11 = sheet as parsed by split8 + user front + default dims (the v9 flow with the new prompt). H11 = v10 hybrid (+low-trust) before re-ask.
H11r = after the accepted re-asks. H11n = H11r without top. H11nl (castle) = H11r with the low-trust rule disabled (user front kept)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, importlib.util, traceback
import numpy as np
from scipy import ndimage
E = f"{MFROOT}"; HERE = f"{E}/v12"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, HERE)
import lib, lv8; lv8.install()
from evaluate import drawing_metrics
from compare import load, norm_iou
import hybrid12 as H
sp = importlib.util.spec_from_file_location("v8b", f"{E}/v8/build.py"); B8 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B8)
ANCH = {}; _o = lib.block_dims
def bd(V, organic):
    if not ANCH: return _o(V, organic)
    a0, rho = ANCH["a0"], ANCH["rho"]; Wr, Dr = a0, a0 * rho; foot, hcap = (32, 44) if organic else (40, 64)
    s = foot / max(Wr, Dr); s = min(s, hcap); return max(3, round(Wr * s)), max(3, round(s)), max(3, round(Dr * s))
lib.block_dims = bd
REF = {"fox": [28, 44, 31], "castle": [38, 31, 40], "tavern": [40, 38, 38], "bus": [13, 21, 40]}
def fullness(B, A): return round(float((ndimage.binary_fill_holes(B).sum() / B.size) / (ndimage.binary_fill_holes(A).sum() / A.size)), 2)
def variants(s):
    v, a, r, sel = H.select(s); vn, an, rn, seln = H.select(s, use_top=False)
    vl, al, rl, sell = H.select(s, use_left=False); vln, aln, rln, _ = H.select(s, use_left=False, use_top=False)
    return [(f"P12_{s}", v, a, r, sel), (f"P12n_{s}", vn, an, rn, {"note": "P12 without top"}), (f"P12L_{s}", vl, al, rl, sell), (f"P12Ln_{s}", vln, aln, rln, {"note": "P12L without top"})]
def main(subs):
    mp = f"{HERE}/run12_metrics.json"; rows = {r["input"]: r for r in (json.load(open(mp)) if os.path.exists(mp) else [])}
    for s in subs:
        S0 = lib.SUBJECTS[s]; A, _, _, _ = load(S0["base"]); Vo = {v: lib.load_view(p) for v, p in S0["views"].items()}
        for name, views, a0, rho, sel in variants(s):
            nm = name.split("_")[0].lower() + "12_" + s
            lib.SUBJECTS[nm] = {"views": views, "base": S0["base"], "ref": S0.get("ref"), "organic": S0.get("organic")}; B8.PARTS_ALIAS[nm] = s
            ANCH.clear()
            if a0 is not None: ANCH.update(a0=a0, rho=rho)
            row = {"subject": s, "variant": name.split("_")[0], "input": name, "views_used": ",".join(views), "rho": None if rho is None else round(rho, 3), "sel": sel}
            try:
                B8.build(nm); od = f"{E}/v8/results/{nm}__V8"; Bm, _, _, _ = load(f"{od}/model.json"); rep = json.load(open(f"{od}/report.json")); C = rep["checks"]
                dm = drawing_metrics(Vo, Bm); d = rep["dims"]; r = REF[s]
                err = max(abs(np.log((d[0] / d[1]) / (r[0] / r[1]))), abs(np.log((d[2] / d[1]) / (r[2] / r[1]))))
                row.update(route=rep["route"]["route"], llm=rep["llm_called"], ghost_pct=round(100 * C["a_ghost_grid"]["value"], 1), pair_fb=C.get("b_front/back", {}).get("value"), pair_rl=C.get("b_right/left", {}).get("value"),
                           match_orig4=dm["drawing_match"], thin_orig4=dm["thin_recall"], iou_tripo=round(norm_iou(A, Bm)[0], 3), fullness=fullness(Bm, A), clean=rep["cleanliness"]["score"], dims=d, ref_dims=r, aspect_err_pct=round(100 * (np.exp(err) - 1)), model=f"{od}/model.json")
            except Exception as e:
                row.update(error=f"{type(e).__name__}: {e}"); traceback.print_exc()
            rows[name] = row; print(json.dumps({k: v for k, v in row.items() if k != "sel"}), flush=True)
    json.dump(list(rows.values()), open(mp, "w"), indent=1, default=float)
if __name__ == "__main__": main(sys.argv[1:])
