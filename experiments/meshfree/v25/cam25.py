"""round 25, 2c: camera from the photo. A small perspective projector over the voxel grid and a silhouette fitter.
Rules fixed 2026-12-09 ~21:05 BEFORE the synthetic validation or any real fit was run (PLAN.md 2c).

Frame: model.json voxels, x right, y up, z toward the FRONT (the front panel is seen from +z). Camera azimuth az: 0 = front
(+z), 90 = the object's +x side (the sheet's RIGHT panel), 180 = back, 270 = left; elevation el above the horizon; it looks at
the centre of the voxels' bounding box. vfov: 'ortho' (parallel) or a vertical field of view in degrees; the camera
distance is the bounding sphere radius / sin(vfov / 2) x 1.05, so the whole object is in view.
Silhouette: surface voxels (a free face) projected at their centres, each splatted as a square of the projected voxel size
(+1 px), then one 3x3 closing; rendered with the model about 150 px tall, cropped to its box.
Placement on a photo mask (photo mask resized to 160 px on its long side): the model silhouette is scaled to the photo mask's
box HEIGHT (uniform), bottoms aligned, and x aligned 4 ways (box centres, left edges, right edges, centroids); the best is
kept. Score = IoU (and recall = share of the photo mask the model covers, reported).
Search: az 0..355 step 5, el 0..45 step 5, vfov {ortho, 25, 40, 60} (EXIF: when the photo file has a 35 mm focal length the
set is that one vfov; st_james' upright copy lost its EXIF on rotation, so the downloaded original's EXIF is read,
N25_STJ_EXIF), then refine az, el +-4 deg in 1 deg steps at the best vfov.
Report: az, el, vfov, IoU, recall, and the margin = best IoU - best IoU of any candidate whose az is more than 15 deg away.
ambiguous: margin < 0.02. A real fit is USED only if IoU >= 0.70 and not ambiguous (PLAN 7).
Synthetic validation (before any photo): each of the 5 A models, 5 trials (numpy seed 25): az U[0,360), el U[0,40],
vfov drawn from the set; the silhouette rendered at 320 px and downsampled to 160, 10% edge noise (each pixel of the 2 px
band on both sides of the edge flipped with probability 0.10), random margin; fitted with the same search. A trial passes if
|az error| <= 5 and |el error| <= 5. PASS: >= 20 of 25 trials AND >= 4 of 5 models with >= 4 passing trials. Else 2c-2e stop."""
import os, sys, json, math
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
STJ_EXIF = os.environ.get("N25_STJ_EXIF", os.path.join(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")), "external", "photos_r25", "st_james", "st_james_daylight_A_exif_source.jpg"))
FOVS = ("ortho", 25, 40, 60); AZS = range(0, 360, 5); ELS = range(0, 46, 5); CANVAS = 160; MARGIN_AMB = 0.02; IOU_USE = 0.70

class Model:
    def __init__(self, path):
        d = json.load(open(path)); self.d = d; W, H, D = d["size"]; occ = np.zeros((W, H, D), bool); bid = np.full((W, H, D), -1, int)
        keys = list(d["palette"]); ki = {k: i for i, k in enumerate(keys)}; self.keys = keys
        for v in d["voxels"]: occ[v["x"], v["y"], v["z"]] = True; bid[v["x"], v["y"], v["z"]] = ki[v["b"]]
        p = np.pad(occ, 1); free = np.zeros((6,) + occ.shape, bool)
        for k, (ax, sg) in enumerate([(0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)]):
            free[k] = ~np.roll(p, -sg, axis=ax)[1:-1, 1:-1, 1:-1] & occ
        surf = free.any(0); self.occ, self.bid, self.free = occ, bid, free
        idx = np.argwhere(surf); self.idx = idx; self.pts = idx + 0.5; self.faces = free[:, surf].T      # (n, 6): +x -x +y -y +z -z
        lo, hi = np.argwhere(occ).min(0), np.argwhere(occ).max(0) + 1; self.c = (lo + hi) / 2.0; self.R = float(np.linalg.norm(hi - lo) / 2); self.H = int(hi[1])
def basis(az, el):
    a, e = math.radians(az), math.radians(el); dirv = np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
    f = -dirv; up = np.array([0.0, 1.0, 0.0]); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); return dirv, f, r, u
def project(M, az, el, fov, pts=None):
    """-> (px, py) projection coords (y up), depth, voxel size in those units per point"""
    P = M.pts if pts is None else pts; dirv, f, r, u = basis(az, el); q = P - M.c
    if fov == "ortho": return q @ r, q @ u, -(q @ dirv), np.ones(len(P))
    dist = M.R / math.sin(math.radians(fov) / 2) * 1.05; v = q - dirv * dist; z = v @ f
    return (v @ r) / z, (v @ u) / z, z, 1.0 / z
def silhouette(M, az, el, fov, size=150, sub=None):
    x, y, z, s = project(M, az, el, fov, None if sub is None else M.pts[sub])
    h = y.max() - y.min() + 1e-9; k = (size - 4) / h; X = (x - x.min()) * k + 2; Y = (y.max() - y) * k + 2
    W = int(X.max() + 4); Hh = size + 2; img = np.zeros((Hh, W), bool); sp = np.maximum(1, np.ceil(s * k)).astype(int) + 1
    for w in np.unique(sp):
        m = sp == w; xi = np.floor(X[m] - w / 2).astype(int); yi = np.floor(Y[m] - w / 2).astype(int)
        for dx in range(w):
            for dy in range(w): img[np.clip(yi + dy, 0, Hh - 1), np.clip(xi + dx, 0, W - 1)] = True
    img = ndi.binary_closing(img, np.ones((3, 3)), border_value=0) | img
    ys, xs = np.nonzero(img); return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def _rs(m, h, w): return np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((max(1, w), max(1, h)), Image.BILINEAR)) > 127
def canvas(mask):
    H, W = mask.shape; k = CANVAS / max(H, W); return _rs(mask, round(H * k), round(W * k))
def place(sil, tgt, info=None):
    """sil (cropped model silhouette) on tgt (photo mask canvas): -> iou, recall, (k, x0, y0)"""
    ys, xs = np.nonzero(tgt); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; hb = y1 - y0
    k = hb / sil.shape[0]; wb = max(1, round(sil.shape[1] * k)); s = _rs(sil, hb, wb); best = (-1, 0, None)
    cx_t = xs.mean(); cx_s = np.nonzero(s)[1].mean() if s.any() else wb / 2
    for ox in {int(round((x0 + x1) / 2 - wb / 2)), int(x0), int(x1 - wb), int(round(cx_t - cx_s))}:
        Hc, Wc = tgt.shape; c = np.zeros((Hc, Wc), bool); a0, a1 = max(0, ox), min(Wc, ox + wb)
        if a1 <= a0: continue
        c[y0:y1, a0:a1] = s[:, a0 - ox:a1 - ox]; inter = (c & tgt).sum(); j = inter / max((c | tgt).sum(), 1)
        if j > best[0]: best = (float(j), float(inter / max(tgt.sum(), 1)), (k, ox, int(y0)))
    return best
def fit(M, tgt, fovs=FOVS, sub=None):
    """-> dict(az, el, fov, iou, recall, margin, ambiguous, place)"""
    res = []
    for fov in fovs:
        for el in ELS:
            for az in AZS:
                j, rc, pl = place(silhouette(M, az, el, fov, sub=sub), tgt); res.append((j, az, el, fov))
    res.sort(key=lambda t: -t[0]); j0, az0, el0, fov0 = res[0]; best = (j0, az0, el0, fov0)
    for el in range(max(0, el0 - 4), min(45, el0 + 4) + 1):
        for az in range(az0 - 4, az0 + 5):
            j, rc, pl = place(silhouette(M, az % 360, el, fov0, sub=sub), tgt)
            if j > best[0]: best = (j, az % 360, el, fov0)
    j, az, el, fov = best; far = [t[0] for t in res if min(abs(t[1] - az) % 360, 360 - abs(t[1] - az) % 360) > 15]
    margin = j - (max(far) if far else 0.0); _, rc, pl = place(silhouette(M, az, el, fov, sub=sub), tgt)
    return dict(az=int(az), el=int(el), fov=fov, iou=round(j, 3), recall=round(rc, 3), margin=round(margin, 3), ambiguous=bool(margin < MARGIN_AMB), place=pl)
def exif_fov(path):
    try:
        im = Image.open(path); ex = im.getexif(); f35 = ex.get_ifd(0x8769).get(0xA405); o = ex.get(274, 1)
        if not f35: return None
        W, H = im.size; portrait = (H > W) != (o in (5, 6, 7, 8)); side = 36.0 if portrait else 24.0
        return round(math.degrees(2 * math.atan(side / 2 / f35)), 1)
    except Exception: return None
def photo_fovs(s):
    import photo25; p = STJ_EXIF if s == "st_james" else photo25.photo_path(s); v = exif_fov(p); return (v,) if v else FOVS
def sub_points(M, n=25000):
    if len(M.pts) <= n: return None
    return np.random.RandomState(0).choice(len(M.pts), n, replace=False)
def noisy(m, rng):
    band = ndi.binary_dilation(m, iterations=2) & ~ndi.binary_erosion(m, iterations=2); flip = band & (rng.random_sample(m.shape) < 0.10)
    return m ^ flip
def validate(models):
    rng = np.random.RandomState(25); rows = []
    for s, path in models.items():
        M = Model(path); sub = sub_points(M)
        for t in range(5):
            az, el, fov = float(rng.uniform(0, 360)), float(rng.uniform(0, 40)), FOVS[rng.randint(len(FOVS))]
            sil = silhouette(M, az, el, fov, size=320, sub=sub); sil = _rs(sil, sil.shape[0] // 2, max(1, sil.shape[1] // 2))
            mg = rng.randint(4, 20, size=4); c = np.zeros((sil.shape[0] + mg[0] + mg[1], sil.shape[1] + mg[2] + mg[3]), bool)
            c[mg[0]:mg[0] + sil.shape[0], mg[2]:mg[2] + sil.shape[1]] = sil; tgt = canvas(noisy(c, rng))
            r = fit(M, tgt, sub=sub); daz = abs(r["az"] - az) % 360; daz = min(daz, 360 - daz); ok = daz <= 5 and abs(r["el"] - el) <= 5
            rows.append(dict(s=s, trial=t, true=[round(az, 1), round(el, 1), fov], fit=[r["az"], r["el"], r["fov"]], iou=r["iou"], margin=r["margin"], ambiguous=r["ambiguous"], daz=round(daz, 1), ok=bool(ok)))
            print(json.dumps(rows[-1]), flush=True)
    n_ok = sum(r["ok"] for r in rows); per = {s: sum(r["ok"] for r in rows if r["s"] == s) for s in models}; good = sum(1 for v in per.values() if v >= 4)
    out = dict(trials=rows, passed_trials=n_ok, per_model=per, models_ok=good, PASS=bool(n_ok >= 20 and good >= 4)); return out
def A_models(run=None):
    run = run or f"{E}/v24/runs/W/models"; return {s: f"{run}/m18_{s}/model.json" for s in ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")}
if __name__ == "__main__":
    if sys.argv[1] == "validate":
        out = validate(A_models()); json.dump(out, open(f"{HERE}/cam25_validate.json", "w"), indent=1)
        print("passed", out["passed_trials"], "/ 25 per model", out["per_model"], "PASS" if out["PASS"] else "FAIL")
    elif sys.argv[1] == "fit":           # fit <run models dir> <out json> [subjects]
        sys.path.insert(0, HERE); import photo25; mdir, outp = sys.argv[2], sys.argv[3]; subs = sys.argv[4:] or list(photo25.SUBJECTS); allr = json.load(open(outp)) if os.path.exists(outp) else {}
        for s in subs:
            m = photo25.load_mask(s)
            if m is None: allr[s] = {"stage": "n/a"}; continue
            M = Model(f"{mdir}/m18_{s}/model.json"); r = fit(M, canvas(m), fovs=photo_fovs(s), sub=sub_points(M)); r["used"] = bool(r["iou"] >= IOU_USE and not r["ambiguous"]); allr[s] = r
            print(s, json.dumps(r), flush=True)
        json.dump(allr, open(outp, "w"), indent=1)
