#!/usr/bin/env python3
"""evaluate.py <subject>... : metrics for every results/<subject>__<method>/ vs the Tripo model.json; renders v2/compare/<subject>_compare.png"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, glob
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, f"{MFROOT}/scripts")
import lib
from compare import load, norm_iou, render, fit
from skimage.transform import resize

def projections(o):
    return {"front": o.any(2).T[::-1], "back": o.any(2).T[::-1, ::-1], "right": o.any(0)[::-1, ::-1], "left": o.any(0)[::-1],
            "top": o.any(1).T}

def drawing_metrics(V, occ):
    """best yaw: mean IoU of projections vs drawing silhouettes; thin-part recall = share of the drawing's thin structures
    (narrower than ~3 blocks at the model's scale) covered by the model's projection"""
    best = None
    for k in range(4):
        o = np.rot90(occ, k, axes=(0, 2)); P = projections(o); r = {}; thin_hit = thin_all = 0
        for v in V:
            if v == "top": continue
            p = P[v]; ys, xs = np.nonzero(p); p = p[ys.min():ys.max()+1, xs.min():xs.max()+1]
            m = V[v]["mask"]; M = resize(m.astype(float), p.shape, order=1, anti_aliasing=True) >= 0.5
            r[v] = round(float((M & p).sum() / max((M | p).sum(), 1)), 3)
            # thin structures at drawing resolution
            # thin structures: drawing resampled to 6 px per block of THIS model; thinner than ~3 blocks = removed by a 3-block opening
            m6 = resize(m.astype(float), (p.shape[0] * 6, p.shape[1] * 6), order=1, anti_aliasing=True) >= 0.5
            st = np.ones((19, 19), bool)
            thin = m6 & ~ndimage.binary_opening(m6, st)
            thin = ndimage.binary_opening(thin, np.ones((3, 3)))
            m = m6
            if thin.sum() > 0:
                P2 = resize(p.astype(float), m.shape, order=0) > 0.5
                thin_hit += int((thin & P2).sum()); thin_all += int(thin.sum())
        mean = float(np.mean(list(r.values())))
        if best is None or mean > best[0]: best = (mean, r, k * 90, thin_hit / thin_all if thin_all else None)
    return {"drawing_match": round(best[0], 3), "views": best[1], "yaw": best[2],
            "thin_recall": None if best[3] is None else round(best[3], 3)}

def evaluate(subj):
    S = lib.SUBJECTS[subj]; V = {v: lib.load_view(p) for v, p in S["views"].items()}
    A, Ac, dA, _ = load(S["base"]); out = {}
    fillA = ndimage.binary_fill_holes(A).sum() / A.size
    out["tripo"] = {"size": list(A.shape), "blocks": int(A.sum()), "fill": round(float(fillA), 3), **drawing_metrics(V, A),
                    "note": f"BPM {S.get('base_bpm', 1)}"}
    rows = []
    for od in sorted(glob.glob(f"{lib.V2}/results/{subj}__*")):
        meth = od.split("__")[-1]
        if not os.path.exists(f"{od}/model.json"): continue
        B, Bc, dB, idB = load(f"{od}/model.json"); rep = json.load(open(f"{od}/report.json"))
        i, yaw = norm_iou(A, B); fillB = ndimage.binary_fill_holes(B).sum() / B.size
        m = {"size": list(B.shape), "blocks": int(B.sum()), "iou_vs_tripo": round(i, 3), "iou_yaw": yaw, "fill": round(float(fillB), 3),
             "fullness_ratio": round(float(fillB / fillA), 2), **drawing_metrics(V, B), "seconds": rep.get("seconds"),
             "audit": rep.get("audit"), "llm_usd": (rep.get("parts") or {}).get("llm_usd", 0.0)}
        out[meth] = m; rows.append((meth, B, Bc, m))
    # panel
    try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
    except Exception: font = ImageFont.load_default()
    rh = 300
    drw = [fit(Image.open(S["views"][v]).convert("RGB"), 200) for v in S["views"]]
    def mrow(B, Bc): return [fit(render(B, Bc, s=7), rh), fit(render(B, Bc, s=7, back=True), rh)]
    allrows = [("drawings: " + ", ".join(S["views"]), drw),
               (f"TRIPO (current): {out['tripo']['size']} {out['tripo']['blocks']} blk, match {out['tripo']['drawing_match']}, thin {out['tripo']['thin_recall']} ({out['tripo']['note']})", mrow(A, Ac))]
    names = {"A": "A carve+priors", "B": "B carve+depth", "C": "C LLM parts (Opus)", "Cs": "Cs LLM parts (Sonnet)", "C2": "C2 parts&hull", "D": "D single view"}
    for meth, B, Bc, m in rows:
        allrows.append((f"{names.get(meth, meth)}: {m['size']} {m['blocks']} blk | IoU vs Tripo {m['iou_vs_tripo']} | match {m['drawing_match']} | thin {m['thin_recall']} | fullness x{m['fullness_ratio']}", mrow(B, Bc)))
    # lay rows two per line for the model rows
    Wt = 20 + max(sum(i.width for i in r) + 10 * len(r) for _, r in allrows)
    Wt = max(Wt, 900); Ht = 50 + sum(max(i.height for i in r) + 36 for _, r in allrows)
    img = Image.new("RGB", (Wt, Ht), "white"); dr = ImageDraw.Draw(img); dr.text((10, 10), f"{subj}: Tripo vs mesh-free v2 (front-right | back-left)", fill="black", font=font)
    y = 40
    for lab, r in allrows:
        dr.text((10, y), lab, fill=(30, 30, 120), font=font); y += 24; x = 10
        for im in r: img.paste(im, (x, y)); x += im.width + 10
        y += max(im.height for im in r) + 12
    os.makedirs(f"{lib.V2}/compare", exist_ok=True); p = f"{lib.V2}/compare/{subj}_compare.png"; img.save(p)
    out["png"] = p
    mp = f"{lib.V2}/compare/metrics.json"; allm = json.load(open(mp)) if os.path.exists(mp) else {}
    allm[subj] = out; json.dump(allm, open(mp, "w"), indent=1)
    for k, v in out.items():
        if isinstance(v, dict): print(subj, k, {kk: v.get(kk) for kk in ("size", "blocks", "iou_vs_tripo", "drawing_match", "thin_recall", "fullness_ratio", "fill", "seconds")})
if __name__ == "__main__":
    for s in sys.argv[1:]: evaluate(s)
