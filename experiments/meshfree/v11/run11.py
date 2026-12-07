#!/usr/bin/env python3
"""v8 pipeline on v11 variants. S11 = sheet as parsed by split8 + user front + default dims (the v9 flow with the new prompt). H11 = v10 hybrid (+low-trust) before re-ask.
H11r = after the accepted re-asks. H11n = H11r without top. H11nl (castle) = H11r with the low-trust rule disabled (user front kept)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, importlib.util, traceback
import numpy as np
from scipy import ndimage
E = f"{MFROOT}"; HERE = f"{E}/v11"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, HERE)
import lib, lv8; lv8.install()
from evaluate import drawing_metrics
from compare import load, norm_iou
import hybrid11 as H
sp = importlib.util.spec_from_file_location("v8b", f"{E}/v8/build.py"); B8 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B8)
ANCH = {}; _o = lib.block_dims
def bd(V, organic):
    if not ANCH: return _o(V, organic)
    a0, rho = ANCH["a0"], ANCH["rho"]; Wr, Dr = a0, a0 * rho; foot, hcap = (32, 44) if organic else (40, 64)
    s = foot / max(Wr, Dr); s = min(s, hcap); return max(3, round(Wr * s)), max(3, round(s)), max(3, round(Dr * s))
lib.block_dims = bd
REF = {"fox": [28, 44, 31], "castle": [38, 31, 40], "tavern": [40, 38, 38], "bus": [13, 21, 40]}
RE_RAW = {"tavern": {"top": f"{HERE}/raw/o5re_tavern_top.png"}, "fox": {"top": f"{HERE}/raw/o5re_fox_top.png"}, "bus": {"right": f"{HERE}/raw/o5re_bus_right.png"}}
def fullness(B, A): return round(float((ndimage.binary_fill_holes(B).sum() / B.size) / (ndimage.binary_fill_holes(A).sum() / A.size)), 2)
def accepted(s):
    """re-asked panels that pass every offline check (re-evaluated as single images); a panel that still fails is rejected and the sheet's own panel is kept"""
    acc = {}
    for face, raw in RE_RAW.get(s, {}).items():
        c = H.analyse(s, {face: raw}); tr, _ = H.triggers(c)
        if not any(f == face for f, _ in tr): acc[face] = raw
    return acc
def variants(s):
    out = []; c0 = H.analyse(s); v0, a0, r0, sel0 = H.select(c0)
    kept = dict(H.SPL[f"o5_{s}"]["views"]); kept["front"] = lib.SUBJECTS[s]["views"]["front"]
    out.append((f"S11_{s}", kept, None, None, {"note": "sheet as parsed, user front, default dims"}))
    out.append((f"H11_{s}", v0, a0, r0, sel0))
    acc = accepted(s)
    if acc:
        c1 = H.analyse(s, acc); v1, a1, r1, sel1 = H.select(c1); sel1["reasks_accepted"] = list(acc); out.append((f"H11r_{s}", v1, a1, r1, sel1))
        out.append((f"H11n_{s}", {k: v for k, v in v1.items() if k != "top"}, a1, r1, {"note": "H11r without top"}))
    else:
        out.append((f"H11n_{s}", {k: v for k, v in v0.items() if k != "top"}, a0, r0, {"note": "H11 without top"}))
    if c0["low_trust"]:
        c2 = H.analyse(s, acc, force_trust=True); v2, a2, r2, sel2 = H.select(c2); out.append((f"H11nl_{s}", v2, a2, r2, sel2))
    return out
def main(subs):
    mp = f"{HERE}/run11_metrics.json"; rows = {r["input"]: r for r in (json.load(open(mp)) if os.path.exists(mp) else [])}
    for s in subs:
        S0 = lib.SUBJECTS[s]; A, _, _, _ = load(S0["base"]); Vo = {v: lib.load_view(p) for v, p in S0["views"].items()}
        for name, views, a0, rho, sel in variants(s):
            nm = name.split("_")[0].lower() + "11_" + s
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
