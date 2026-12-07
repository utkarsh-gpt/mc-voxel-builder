#!/usr/bin/env python3
"""v8 pipeline on v10 variants. A4/A4r = (a) only: sheet's own panels with the ORIGINAL front + front-anchored dims. H = full hybrid (a+b+c). Hn = H without top. H22 = post-hoc tol .22 sensitivity."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, importlib.util, traceback
import numpy as np
from scipy import ndimage
E = f"{MFROOT}"; HERE = f"{E}/v10"; V9 = f"{E}/v9"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, HERE)
import lib, lv8; lv8.install()
from evaluate import drawing_metrics
from compare import load, norm_iou
import hybrid10
sp = importlib.util.spec_from_file_location("v8b", f"{E}/v8/build.py"); B8 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B8)
SEL = json.load(open(f"{HERE}/hybrid_sel.json")); SEL22 = json.load(open(f"{HERE}/hybrid_sel_tol22.json"))
SPL = json.load(open(f"{V9}/split9_report.json"))
ANCH = {}
_orig_bd = lib.block_dims
def bd(V, organic):
    if not ANCH: return _orig_bd(V, organic)
    a0, rho = ANCH["a0"], ANCH["rho"]; Wr, Dr = a0, a0 * rho; foot, hcap = (32, 44) if organic else (40, 64)
    s = foot / max(Wr, Dr); s = min(s, hcap); return max(3, round(Wr * s)), max(3, round(s)), max(3, round(Dr * s))
lib.block_dims = bd
def fullness(B, A): return round(float((ndimage.binary_fill_holes(B).sum() / B.size) / (ndimage.binary_fill_holes(A).sum() / A.size)), 2)
REF = {"fox": [28, 44, 31], "castle": [38, 31, 40], "tavern": [40, 38, 38], "bus": [13, 21, 40]}
def variants(s):
    O = lib.load_view(lib.SUBJECTS[s]["views"]["front"]); out = []
    for tag in (f"o4_{s}", f"o4r_{s}"):
        if tag in SPL:
            a0, rho, views, sel = hybrid10.front_only_variant(s, tag, O); name = tag.replace("_", "A_", 1) if False else f"A{tag[1:].split('_')[0]}_{s}"
            out.append((f"A{tag.split('_')[0][1:]}_{s}", a0, rho, views, sel))
    h = SEL[s]; out.append((f"H2_{s}", h["a0"], h["rho"], h["views"], h["sel"]))
    out.append((f"Hn2_{s}", h["a0"], h["rho"], {k: v for k, v in h["views"].items() if k != "top"}, {"note": "H without top"}))
    if s in ("tavern", "bus"):
        h2 = SEL22[s]; out.append((f"H22_2_{s}", h2["a0"], h2["rho"], h2["views"], h2["sel"]))
    return out
def main(subs):
    mp = f"{HERE}/run10_metrics.json"; rows = {r["input"]: r for r in (json.load(open(mp)) if os.path.exists(mp) else [])}
    for s in subs:
        S0 = lib.SUBJECTS[s]; A, _, _, _ = load(S0["base"]); Vo = {v: lib.load_view(p) for v, p in S0["views"].items()}
        for name, a0, rho, views, sel in variants(s):
            nm = f"{name.split('_')[0].lower()}10_{s}"
            lib.SUBJECTS[nm] = {"views": views, "base": S0["base"], "ref": S0.get("ref"), "organic": S0.get("organic")}; B8.PARTS_ALIAS[nm] = s
            ANCH.clear(); ANCH.update(a0=a0, rho=rho)
            row = {"subject": s, "variant": name.split("_")[0], "input": name, "views_used": ",".join(views), "rho": round(rho, 3), "sel": sel}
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
