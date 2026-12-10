"""round 25, 2d/2e: colour against the photo with the light handled (replaces the r24 sheet24 colour gate), and the photo
colours for mat19. Rules fixed 2026-12-09 ~21:12 BEFORE any colour25 number was computed (PLAN.md 2d, 2e).

Common: Lab (skimage, D65). Photo building pixels = the accepted photo25 mask (800 px frame) eroded by 2 px.
dE = sqrt((Lp - g*Lm)^2 + (ap - am)^2 + (bp - bm)^2): a*, b* at full weight, L* after a gain g.
Gain on the LIT half: lit = the pixels whose photo L* >= the median photo L* of the set; g = median photo L*(lit) /
median model L*(lit) (sheet mode: median sheet L* of the sheet's own lit half). g is reported (far from 1 = a photo-wide cast).

SHEET mode (calibration on the r24 sheets; no pixel correspondence exists, so palettes are compared both ways):
  sheet pixels = the object pixels of the elevations split8 kept (front/right/back, lib.load_view masks eroded 2 px), ink
  excluded (L* < 15). One gain over all pixels. k-means 12 (Lab, seed 0, 20,000 samples) on each side.
  m1 = median over photo pixels of dE to the nearest sheet centre; m2 = median over sheet pixels of dE to the nearest photo
  centre; score = (m1 + m2) / 2 (lower = better); share = photo pixels within dE 20 of a sheet centre (reported).
  Calibration PASS needs all three (the r24 by-eye notes): UC S < UC V0 - 1.0 (true sandstone better than dark grey);
  st_james S >= st_james V0 - 1.0 (S not better); |cathedral V0 - cathedral S| <= 2.0 (about as good). Else colour25 is
  dropped (and round 25 stops, Utkarsh's instruction).

MODEL mode (2d, after the build, at the cam25 fit; only for a fit that is USED):
  the model drawn FLAT with a z-buffer (surface voxel centres splatted as in cam25), each pixel the nearest voxel: its block's
  baked colour (roof pixels: the 'top' bake, others the 'side' bake), no shading. Face class: OTHER = a block with no bake
  colour or whose id contains glass, pane, bars, door, trapdoor, fence, lantern, leaves, chain, torch, flower, sign,
  banner, carpet (excluded from the score); ROOF = a voxel whose +y face is free and that stands at >= 25% of the model
  height; WALL = the rest. Placement: the render scaled to the photo mask's box height, bottoms aligned, x the best of the
  4 cam25 alignments. Overlap = model silhouette AND photo mask, eroded 2 px. Per class (>= 200 pixels) its own gain; score
  = median dE over roof+wall overlap pixels (each with its class gain), share within dE 20, per-class medians and gains.
PHOTOCOL (2e): material j of the build (run19 colour info: name, block, listed colour) owns the overlap pixels whose block is
  its block or that block's _slab/_stairs/_wall form (also with a trailing 's' dropped). >= 200 pixels needed. Target =
  the lit-half median photo Lab of those pixels with L* divided by the gain of their majority class. If dE(target, listed)
  > 12, the listed colour moves 70% of the way to the target, else it stays. Written to v25/cache/photocol_<tag>_<s>.json;
  a build with N25_PHOTOCOL=<tag> passes the moved colour to mat19.pick_blocks in place of the listed one (rule 2: same
  kind, nearest block, never two materials on one block). Which pixels a material owns (rule 1, drawn centres) is unchanged."""
import os, sys, json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import color as skc
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); V19 = f"{E}/v19"
sys.path.insert(0, HERE)
import photo25, cam25
OTHER = ("glass", "pane", "bars", "door", "trapdoor", "fence", "lantern", "leaves", "chain", "torch", "flower", "sign", "banner", "carpet")
def lab(rgb): return skc.rgb2lab(np.asarray(rgb, float) / 255.0)
def hexlab(h): return lab(np.array([[[int(h[k:k + 2], 16) for k in (1, 3, 5)]]]))[0, 0]
def photo_px(s):
    m = photo25.load_mask(s); im = photo25.photo(s); m = ndi.binary_erosion(m, iterations=2); return lab(np.asarray(im))[m], m
def gain(Lp, Lm):
    lit = Lp >= np.median(Lp); return float(np.median(Lp[lit]) / max(np.median(Lm[lit]), 1e-3))
def gain2(Lp, Ls): return float(np.median(Lp[Lp >= np.median(Lp)]) / max(np.median(Ls[Ls >= np.median(Ls)]), 1e-3))     # sheet mode: each side's own lit half
def km(P, k=12):
    from scipy.cluster.vq import kmeans2
    rs = np.random.RandomState(0); Q = P[rs.choice(len(P), min(20000, len(P)), replace=False)]; C, _ = kmeans2(Q, k, minit="++", seed=0); return C, Q
def nearest(P, C): return np.min(np.linalg.norm(P[:, None] - C[None], axis=2), axis=1)
def sheet_px(tag):
    for p in (f"{E}/v2", f"{E}/scripts"):
        if p not in sys.path: sys.path.insert(0, p)
    import lib; rep = json.load(open(f"{V19}/split19_report.json"))[f"o5_{tag}"]; out = []
    for v in ("front", "right", "back"):
        if v not in rep["views"]: continue
        V = lib.load_view(f"{V19}/views/o5_{tag}/{v}.png"); m = ndi.binary_erosion(V["mask"], iterations=2); L = lab(V["rgb"])[m]; out.append(L[L[:, 0] >= 15])
    return np.concatenate(out)
def sheet_score(tag, s):
    P, _ = photo_px(s); S = sheet_px(tag); g = gain2(P[:, 0], S[:, 0]); Sg = S * np.array([g, 1, 1])
    Cs, _ = km(Sg); Cp, Qp = km(P); rs = np.random.RandomState(1)
    Pq = P[rs.choice(len(P), min(20000, len(P)), replace=False)]; Sq = Sg[rs.choice(len(Sg), min(20000, len(Sg)), replace=False)]
    d1 = nearest(Pq, Cs); d2 = nearest(Sq, Cp); return dict(score=round(float((np.median(d1) + np.median(d2)) / 2), 2), m1=round(float(np.median(d1)), 2), m2=round(float(np.median(d2)), 2), share20=round(float((d1 <= 20).mean()), 3), gain=round(g, 3))
CAL = {"st_james": ("st_james", "st_james_S", "st_james_ST"), "university_college": ("university_college", "university_college_S", "university_college_ST"),
       "mississauga_ss": ("mississauga_ss", "mississauga_ss_S", "mississauga_ss_ST"), "cathedral": ("cathedral", "cathedral_S"), "robarts": ("robarts",)}
def calibrate():
    out = {}
    for s, tags in CAL.items():
        for t in tags: out[t] = sheet_score(t, s); print(t, out[t], flush=True)
    sc = lambda t: out[t]["score"]
    chk = {"UC S better than UC V0 (by > 1.0)": sc("university_college_S") < sc("university_college") - 1.0,
           "st_james S not better than V0": sc("st_james_S") >= sc("st_james") - 1.0,
           "cathedral V0 about as good as S (<= 2.0)": abs(sc("cathedral") - sc("cathedral_S")) <= 2.0}
    return dict(sheets=out, checks=chk, PASS=all(chk.values()))

# ---------------------------------------------------------------- model mode
def render_ids(M, az, el, fov, size):
    """-> (voxel index image (-1 = empty), cropped) with a z-buffer: nearest surface voxel per pixel"""
    x, y, z, s = cam25.project(M, az, el, fov); h = y.max() - y.min() + 1e-9; k = (size - 4) / h; X = (x - x.min()) * k + 2; Y = (y.max() - y) * k + 2
    W = int(X.max() + 4); Hh = size + 2; img = np.full((Hh, W), -1, int); dep = np.full((Hh, W), np.inf); sp = np.maximum(1, np.ceil(s * k)).astype(int) + 1
    order = np.argsort(-z)                                            # far first, near last: near overwrites
    for w in np.unique(sp):
        m = order[sp[order] == w]; xi = np.floor(X[m] - w / 2).astype(int); yi = np.floor(Y[m] - w / 2).astype(int)
        for dx in range(w):
            for dy in range(w):
                yy, xx = np.clip(yi + dy, 0, Hh - 1), np.clip(xx0 := xi + dx, 0, W - 1); near = z[m] < dep[yy, xx]
                img[yy[near], xx[near]] = m[near]; dep[yy[near], xx[near]] = z[m][near]
    ys, xs = np.nonzero(img >= 0); return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def voxel_tables(M):
    pal = M.d["palette"]; n = len(M.pts); bid = M.bid[tuple(M.idx.T)]; keys = M.keys
    ids = np.array([pal[keys[b]]["id"] for b in bid]); top = np.zeros((n, 3)); side = np.zeros((n, 3)); other = np.zeros(n, bool)
    cache = {}
    for b in np.unique(bid):
        p = pal[keys[b]]; bk = p.get("bake") or {}; t = (bk.get("top") or [None])[0]; sd = (bk.get("side") or [None])[0]
        oth = t is None or sd is None or any(w in p["id"] for w in OTHER); cache[b] = (hexlab(t) if t else np.zeros(3), hexlab(sd) if sd else np.zeros(3), oth)
    for b, (t, sd, o) in cache.items(): m = bid == b; top[m] = t; side[m] = sd; other[m] = o
    roof = M.faces[:, 2] & (M.idx[:, 1] >= 0.25 * M.H); return ids, top, side, other, roof
def model_view(M, fit, s):
    """the flat render placed on the photo frame -> (index image in the photo frame (-1 empty), photo mask)"""
    pm = photo25.load_mask(s); ys, xs = np.nonzero(pm); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    ids = render_ids(M, fit["az"], fit["el"], fit["fov"], size=int(y1 - y0) + 4); hb = y1 - y0; wb = max(1, round(ids.shape[1] * hb / ids.shape[0]))
    ids = np.asarray(Image.fromarray(ids.astype(np.int32)).resize((wb, hb), Image.NEAREST)); sil = ids >= 0; best = (-1, None)
    cx = xs.mean(); cs = np.nonzero(sil)[1].mean()
    for ox in {int(round((x0 + x1) / 2 - wb / 2)), int(x0), int(x1 - wb), int(round(cx - cs))}:
        c = np.full(pm.shape, -1, int); a0, a1 = max(0, ox), min(pm.shape[1], ox + wb)
        if a1 <= a0: continue
        c[y0:y1, a0:a1] = ids[:, a0 - ox:a1 - ox]; j = ((c >= 0) & pm).sum() / max(((c >= 0) | pm).sum(), 1)
        if j > best[0]: best = (j, c)
    return best[1], pm
def model_score(M, fit, s, mats=None):
    idimg, pm = model_view(M, fit, s); P = lab(np.asarray(photo25.photo(s))); ids, top, side, other, roof = voxel_tables(M)
    ov = ndi.binary_erosion((idimg >= 0) & pm, iterations=2); vi = idimg[ov]; Pp = P[ov]; out = {"overlap_px": int(ov.sum())}
    cls = np.where(other[vi], 2, np.where(roof[vi], 0, 1)); Lm = np.where((cls == 0)[:, None], top[vi], side[vi]); allde = []; gains = {}
    for c, nm in ((0, "roof"), (1, "wall")):
        m = cls == c
        if m.sum() < 200: out[nm] = None; continue
        g = gain(Pp[m, 0], Lm[m, 0]); gains[c] = g; d = np.sqrt((Pp[m, 0] - g * Lm[m, 0]) ** 2 + ((Pp[m, 1:] - Lm[m, 1:]) ** 2).sum(1)); allde.append(d)
        out[nm] = dict(px=int(m.sum()), gain=round(g, 3), median_dE=round(float(np.median(d)), 2))
    out["other_px"] = int((cls == 2).sum())
    if allde: d = np.concatenate(allde); out["median_dE"] = round(float(np.median(d)), 2); out["share20"] = round(float((d <= 20).mean()), 3)
    if mats is not None:                                              # 2e: photo colour per material
        pc = {}
        for mt in mats:
            b = mt["block"]; forms = {b, b.rstrip("s")}; own = np.array([any(i == f or i in (f + "_slab", f + "_stairs", f + "_wall") for f in forms) for i in ids[vi]]) if len(vi) else np.zeros(0, bool)
            r = dict(block=b, listed=mt["listed"], px=int(own.sum()))
            if own.sum() >= 200:
                q = Pp[own]; lit = q[:, 0] >= np.median(q[:, 0]); maj = int(np.bincount(cls[own], minlength=3)[:2].argmax()); g = gains.get(maj, 1.0)
                tgt = np.median(q[lit], 0); tgt[0] = tgt[0] / g; L0 = hexlab(mt["listed"]); gap = float(np.linalg.norm(tgt - L0))
                new = L0 + 0.7 * (tgt - L0) if gap > 12 else L0
                r.update(target=[round(float(v), 1) for v in tgt], gap=round(gap, 1), moved=bool(gap > 12), lab=[round(float(v), 2) for v in new], gain=round(g, 3))
            pc[mt["name"]] = r
        out["photocol"] = pc
    return out, idimg

if __name__ == "__main__":
    if sys.argv[1] == "calibrate":
        r = calibrate(); json.dump(r, open(f"{HERE}/colour25_calibration.json", "w"), indent=1); print(json.dumps(r["checks"]), "PASS" if r["PASS"] else "FAIL")
