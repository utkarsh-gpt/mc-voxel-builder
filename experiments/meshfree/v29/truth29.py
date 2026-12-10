"""round 29 fix 3 step 1-2 (report only, $0): colour truth photo vs sheet vs build in OKLab, per photo build.
photo: v25 photo25.photo(s) inside the v25 cutout mask (cache/mask_<s>.png); sheet: the front panel inside lib.load_view's mask
(all kept elevation panels pooled for 'sheet_all'); build: every block face exposed to air (c27.ok_of side colour, glass skipped).
'materials' = k-means (k=3, OKLab, fixed seed) of the photo pixels; each photo cluster is matched to the nearest sheet / build cluster.
usage: python truth29.py <runtag> [views_dir]   -> cache/truth29_<runtag>.json"""
import os, sys, json, glob
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (f"{E}/v2", f"{E}/v25", f"{E}/v27"): sys.path.insert(0, p)
SUBS = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
def oklab(rgb):
    c = np.asarray(rgb, float) / 255; c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(c @ M1.T) @ M2.T
def from_oklab(L):
    M2i = np.linalg.inv(np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]]))
    M1i = np.linalg.inv(np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]]))
    c = ((L @ M2i.T) ** 3) @ M1i.T; c = np.clip(c, 0, 1); c = np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055); return np.clip(c * 255 + 0.5, 0, 255).astype(np.uint8)
def km(X, k=3, it=25, seed=0):
    rng = np.random.default_rng(seed); X = X[rng.choice(len(X), min(len(X), 20000), replace=False)]
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(it):
        lab = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1); C = np.array([X[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
    w = np.bincount(lab, minlength=k) / len(lab); o = np.argsort(-w); return C[o], w[o]
def summ(X):
    L, a, b = np.median(X, 0); C = float(np.hypot(X[:, 1], X[:, 2]).mean()); h = float(np.degrees(np.arctan2(np.median(X[:, 2]), np.median(X[:, 1]))))
    return dict(L=round(float(L), 3), a=round(float(a), 4), b=round(float(b), 4), C=round(C, 4), hue=round(h, 1))
def photo_px(s):
    import photo25
    im = np.asarray(photo25.photo(s)); m = photo25.load_mask(s)
    if m is None or m.shape != im.shape[:2]: return None
    return oklab(im[m].reshape(-1, 3))
def sheet_px(s, vd, panels=("front",)):
    import lib; xs = []
    for pn in panels:
        p = f"{vd}/o5_{s}/{pn}.png"
        if os.path.exists(p): V = lib.load_view(p); xs.append(oklab(V["rgb"][..., :3][V["mask"] & ~V["holes"]].reshape(-1, 3)))
    return np.concatenate(xs) if xs else None
def build_px(path):
    import c27
    d = json.load(open(path)); W, H, D = d["size"]; ids = {k: v["id"] for k, v in d["palette"].items()}
    occ = np.zeros((W + 2, H + 2, D + 2), bool); bl = {}
    for v in d["voxels"]: occ[v["x"] + 1, v["y"] + 1, v["z"] + 1] = True; bl[(v["x"], v["y"], v["z"])] = ids[v["b"]]
    ex = np.zeros_like(occ)
    for ax in range(3):
        for sh in (1, -1): ex |= occ & ~np.roll(occ, sh, ax)
    xs = []; cache = {}
    for (x, y, z), b in bl.items():
        if not ex[x + 1, y + 1, z + 1]: continue
        if b not in cache: cache[b] = c27.ok_of(b)
        if cache[b] is not None: xs.append(cache[b])
    return np.array(xs)
def match(Cp, wp, Cq):
    d = np.linalg.norm(Cp[:, None] - Cq[None], axis=-1); return [round(float(100 * d[i].min()), 1) for i in range(len(Cp))], round(float(100 * (d.min(1) * wp).sum()), 2)
def run(tag, vd=f"{E}/v19/views"):
    out = {}
    for s in SUBS:
        P = photo_px(s); S = sheet_px(s, vd); SA = sheet_px(s, vd, ("front", "right", "back")); mp = f"{HERE}/runs/{tag}/models/m18_{s}/model.json"
        Bx = build_px(mp) if os.path.exists(mp) else None
        if P is None: out[s] = dict(error="no photo mask"); continue
        Cp, wp = km(P); r = dict(photo=summ(P), photo_k=[[round(float(q), 3) for q in c] for c in Cp], photo_w=[round(float(q), 3) for q in wp])
        for nm, X in (("sheet", S), ("sheet_all", SA), ("build", Bx)):
            if X is None or not len(X): continue
            Cq, wq = km(X); dd, wd = match(Cp, wp, Cq)
            r[nm] = summ(X); r[nm + "_dE_per_mat"] = dd; r[nm + "_dE_w"] = wd
            r[nm + "_shift"] = dict(dL=round(r[nm]["L"] - r["photo"]["L"], 3), dC=round(r[nm]["C"] - r["photo"]["C"], 4), dhue=round(((r[nm]["hue"] - r["photo"]["hue"] + 180) % 360) - 180, 1))
            # per-material shift: photo cluster -> its nearest cluster
            dmat = np.linalg.norm(Cp[:, None] - Cq[None], axis=-1).argmin(1); r[nm + "_mat_shift_ab"] = [[round(float(q), 3) for q in (Cq[dmat[i]] - Cp[i])] for i in range(len(Cp))]
        out[s] = r; print(s, json.dumps({k: r[k] for k in r if k.endswith(("shift", "_dE_w", "_dE_per_mat"))}), flush=True)
    os.makedirs(f"{HERE}/cache", exist_ok=True); json.dump(out, open(f"{HERE}/cache/truth29_{tag}.json", "w"), indent=1); return out
if __name__ == "__main__": run(sys.argv[1], *(sys.argv[2:3]))
