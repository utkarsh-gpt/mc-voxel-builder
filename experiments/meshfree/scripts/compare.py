#!/usr/bin/env python3
"""compare.py <slug>... : mesh-free model.json vs Tripo-mesh model.json (bloxy-seed/run/<slug>/output/model.json).
Writes out-compare/<slug>_compare.png and out-compare/metrics.json (merged)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, os
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
EXP = f"{MFROOT}"; BASE = f"{MFROOT}/seed/run"; OUT = f"{EXP}/out-compare"

def load(path):
    d = json.load(open(path)); W, H, D = d["size"]
    occ = np.zeros((W, H, D), bool); col = np.zeros((W, H, D, 3), np.uint8); ids = {}
    pal = {}
    for k, e in d["palette"].items():
        b = e.get("bake") or {}; s = (b.get("side") or ["#888888"])[0] or "#888888"; t = (b.get("top") or [s])[0] or s
        h = lambda c: tuple(int(c[i:i+2], 16) for i in (1, 3, 5))
        pal[k] = (h(s), h(t), e.get("id", "?"))
    for v in d["voxels"]:
        x, y, z = v["x"], v["y"], v["z"]; occ[x, y, z] = True; col[x, y, z] = pal[v["b"]][0]
        ids[pal[v["b"]][2]] = ids.get(pal[v["b"]][2], 0) + 1
    return occ, col, d, ids

def norm_iou(a, b):
    """b resampled (nearest) onto a's grid, for each of 4 yaws; both solid-filled. -> best iou, yaw"""
    A = ndimage.binary_fill_holes(a); best = (0, 0)
    for k in range(4):
        B = np.rot90(b, k, axes=(0, 2)); B = ndimage.binary_fill_holes(B)
        z = [a.shape[i] / B.shape[i] for i in range(3)]
        Bz = ndimage.zoom(B.astype(np.uint8), z, order=0).astype(bool)
        Bz = Bz[:A.shape[0], :A.shape[1], :A.shape[2]]
        pad = [(0, A.shape[i] - Bz.shape[i]) for i in range(3)]; Bz = np.pad(Bz, pad)
        iou = (A & Bz).sum() / max((A | Bz).sum(), 1)
        if iou > best[0]: best = (float(iou), k * 90)
    return best

def sil_iou(a, b):
    """per-view silhouette IoU after normalising b onto a's grid (yaw 0): front (xy) and side (zy)"""
    z = [a.shape[i] / b.shape[i] for i in range(3)]; B = ndimage.zoom(b.astype(np.uint8), z, order=0).astype(bool)
    B = np.pad(B[:a.shape[0], :a.shape[1], :a.shape[2]], [(0, max(0, a.shape[i] - B.shape[i])) for i in range(3)])
    f = lambda p, q: float((p & q).sum() / max((p | q).sum(), 1))
    return {"front": round(f(a.any(2), B.any(2)), 3), "side": round(f(a.any(0), B.any(0)), 3), "top": round(f(a.any(1), B.any(1)), 3)}

_MASKS = {}
def draw_mask(slug, v):
    """same silhouette the hull used (hull.robust_mask, rembg cache of the experiment run dir)"""
    if (slug, v) not in _MASKS:
        sys.path.insert(0, EXP); sys.path.insert(0, f"{EXP}/scripts")
        from bloxy_pipeline import JobContext, JobSettings
        import hull
        wd = next(f"{EXP}/runs/{d}" for d in sorted(os.listdir(f"{EXP}/runs")) if d.startswith(slug + "__") and os.path.isdir(f"{EXP}/runs/{d}"))
        with JobContext(job_id="cmp", work_dir=wd, settings=JobSettings.from_env()).activate():
            _MASKS[(slug, v)] = hull.robust_mask(f"{wd}/ortho/input_w1_{v}.png")[0]
    return _MASKS[(slug, v)]

def drawing_fidelity(slug, occ):
    """IoU of the model's projection with each drawing silhouette (both cropped to bbox, drawing resized to the projection),
    best of the 4 yaws (the combined stage may turn the model); mean over the 4 views"""
    from skimage.transform import resize
    best = None
    for k in range(4):
        o = np.rot90(occ, k, axes=(0, 2))
        proj = {"front": o.any(2).T[::-1], "back": o.any(2).T[::-1, ::-1], "right": o.any(0)[::-1, ::-1], "left": o.any(0)[::-1]}
        r = {}
        for v, p in proj.items():
            ys, xs = np.nonzero(p); p = p[ys.min():ys.max()+1, xs.min():xs.max()+1]
            m = resize(draw_mask(slug, v).astype(float), p.shape, order=1, anti_aliasing=True) >= 0.5
            r[v] = round(float((m & p).sum() / max((m | p).sum(), 1)), 3)
        mean = round(float(np.mean(list(r.values()))), 3)
        if best is None or mean > best[0]: best = (mean, r, k * 90)
    return {"mean": best[0], "views": best[1], "yaw": best[2]}

def render(occ, col, s=9, back=False):
    if back: occ = occ[::-1, :, ::-1]; col = col[::-1, :, ::-1]
    W, H, D = occ.shape
    P = lambda x, y, z: ((x - z) * 0.866 * s, (x + z) * 0.5 * s - y * s)
    xs = [P(x, y, z) for x in (0, W) for y in (0, H) for z in (0, D)]
    minx = min(p[0] for p in xs); miny = min(p[1] for p in xs); maxx = max(p[0] for p in xs); maxy = max(p[1] for p in xs)
    im = Image.new("RGB", (int(maxx - minx) + 10, int(maxy - miny) + 10), (245, 245, 245)); dr = ImageDraw.Draw(im)
    q = lambda x, y, z: (P(x, y, z)[0] - minx + 5, P(x, y, z)[1] - miny + 5)
    pad = np.pad(occ, 1)
    X, Y, Z = np.nonzero(occ)
    order = np.argsort(X + Y + Z, kind="stable")
    for i in order:
        x, y, z = int(X[i]), int(Y[i]), int(Z[i]); c = np.array(col[x, y, z], float)
        if not pad[x+1, y+2, z+1]:
            dr.polygon([q(x, y+1, z), q(x+1, y+1, z), q(x+1, y+1, z+1), q(x, y+1, z+1)], fill=tuple((c*1.0).astype(int)))
        if not pad[x+2, y+1, z+1]:
            dr.polygon([q(x+1, y, z), q(x+1, y+1, z), q(x+1, y+1, z+1), q(x+1, y, z+1)], fill=tuple((c*0.78).astype(int)))
        if not pad[x+1, y+1, z+2]:
            dr.polygon([q(x, y, z+1), q(x+1, y, z+1), q(x+1, y+1, z+1), q(x, y+1, z+1)], fill=tuple((c*0.62).astype(int)))
    return im

def fit(im, h):
    return im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS)

def panel(slug, key, A, Ac, B, Bc, metrics):
    rh = 420
    try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except Exception: font = ImageFont.load_default()
    drawings = [fit(Image.open(f"{BASE}/{slug}/ortho/input_w1_{v}.png").convert("RGB"), 260) for v in ("front", "right", "back", "left")]
    row0 = drawings
    row1 = [fit(render(A, Ac), rh), fit(render(A, Ac, back=True), rh)]
    row2 = [fit(render(B, Bc), rh), fit(render(B, Bc, back=True), rh)]
    rows = [row0, row1, row2]; labels = ["input drawings (front, right, back, left) - shared by both pipelines",
                                         f"TRIPO MESH (current): {metrics['base_dims']} {metrics['base_blocks']} blocks",
                                         f"MESH-FREE ({key.split('__')[1]} hull): {metrics['exp_dims']} {metrics['exp_blocks']} blocks | 3D IoU(norm) {metrics['iou_norm']} | drawing fit {metrics['drawing_fidelity_exp']['mean']} vs mesh {metrics['drawing_fidelity_base']['mean']}"]
    Wt = max(sum(i.width for i in r) + 10 * len(r) for r in rows) + 20
    Ht = sum(max(i.height for i in r) + 40 for r in rows) + 50
    out = Image.new("RGB", (Wt, Ht), "white"); dr = ImageDraw.Draw(out)
    dr.text((10, 10), f"{key}: Tripo mesh vs mesh-free (front-right | back-left)", fill="black", font=font)
    yy = 40
    for lab, r in zip(labels, rows):
        dr.text((10, yy), lab, fill=(40, 40, 120), font=font); yy += 26; xx = 10
        for i in r: out.paste(i, (xx, yy)); xx += i.width + 10
        yy += max(i.height for i in r) + 14
    p = f"{OUT}/{key}_compare.png"; out.save(p); return p

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); mp = f"{OUT}/metrics.json"
    allm = json.load(open(mp)) if os.path.exists(mp) else {}
    variant = sys.argv[1]
    for slug in sys.argv[2:]:
        key = f"{slug}__{variant}"
        A, Ac, dA, idA = load(f"{BASE}/{slug}/output/model.json")
        B, Bc, dB, idB = load(f"{EXP}/runs/{key}/output/model.json")
        iou, yaw = norm_iou(A, B)
        er = json.load(open(f"{EXP}/runs/{key}/exp_result.json"))
        bt = json.load(open(f"{BASE}/{slug}/out/timings.json")) if os.path.exists(f"{BASE}/{slug}/out/timings.json") else {}
        fillA = ndimage.binary_fill_holes(A).sum() / A.size; fillB = ndimage.binary_fill_holes(B).sum() / B.size
        m = {"base_dims": list(A.shape), "exp_dims": list(B.shape), "base_blocks": int(A.sum()), "exp_blocks": int(B.sum()),
             "iou_norm": round(iou, 3), "best_yaw": yaw, "silhouette_iou": sil_iou(A, B),
             "bbox_fill_base": round(float(fillA), 3), "bbox_fill_exp": round(float(fillB), 3),
             "hull": er["hull"], "exp_timings": er["timings"], "exp_hull_seconds": er["hull_seconds"],
             "base_timings_from_paint": {k: bt.get(k) for k in ("paint", "shape", "carve", "palette", "albedo", "combined", "export")},
             "exp_fal_usd": er["fal_usd"], "exp_llm_usd": er["llm_usd"], "error": er["error"],
             "glass_exp": sum(v for k, v in idB.items() if "glass" in k), "creaking_heart_exp": idB.get("creaking_heart", 0),
             "block_ids_base": len(idA), "block_ids_exp": len(idB),
             "exp_blocks_at_base_bbox": int(B.sum() * A.size / B.size),
             "drawing_fidelity_base": drawing_fidelity(slug, A), "drawing_fidelity_exp": drawing_fidelity(slug, B)}
        m["png"] = panel(slug, key, A, Ac, B, Bc, m); allm[key] = m
        print(slug, json.dumps({k: m[k] for k in ("base_dims", "exp_dims", "base_blocks", "exp_blocks", "iou_norm", "best_yaw", "silhouette_iou", "bbox_fill_base", "bbox_fill_exp", "drawing_fidelity_base", "drawing_fidelity_exp", "png")}))
    json.dump(allm, open(mp, "w"), indent=1)
