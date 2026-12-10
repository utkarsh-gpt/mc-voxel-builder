"""round 26 colour (PLAN section 2). Rules fixed 2026-12-09 21:45 EST, BEFORE any chroma26 number (except the UC hue angles
quoted in PLAN 0) and before any build.

chroma26 (measure): pixels -> linear RGB (sRGB decode) -> chromaticity r = R/(R+G+B), g = G/(R+G+B), which a shading factor
  does not change. Dropped: luminance Y < 0.03 or Y > 0.95, and photo vegetation (photo25.veg). Photo = accepted v2 mask eroded
  2 px. Sheet = the kept front/right/back object pixels eroded 2 px (colour25.sheet_px masks). k-means 12 per side (seed 0, 20k
  samples); m1 = median over photo pixels of the distance to the nearest other-side centre, m2 reverse; score = 100 (m1+m2)/2.
  Model mode: colour25.model_view (flat baked colours at the USED fit) pixels inside the photo mask vs the photo mask pixels.
  Calibration (r24 by eye): UC_S < 0.95 UC_V0; st_james_S >= 0.95 st_james_V0; |cath V0 - cath S| <= 0.15 mean. FAIL -> report only.
N26_B1: mat19.pick_blocks <- mat23.pick_blocks_wide (r23 B1 alone, NAME_AB 12, NAME_DL 25).
N26_LIT: in the mat19 colour stage, each kept material's LISTED colour (what picks the block) takes Lt = median L* of the lit
  half (L* >= median) of the drawn pixels nearest to it (ink L* < 15 dropped) when Lt > listed L*; a*, b* scale by
  min(Lt / L, 1.5). Ownership of pixels (drawn centres) unchanged.
N26_CHR: per material, a target chromaticity from the photo (cache/chr_<s>.json, computed once from base A at its USED or
  tie-broken fit): owned overlap pixels = model_view pixels whose block is the material's block or its _slab/_stairs/_wall
  form (also with a trailing 's' dropped), >= 200, veg and Y-out-of-range dropped; target = median (r, g) of the lit half
  (Y >= median). If |target - listed (r, g)| > 0.012 the listed colour moves 70% of the way in (r, g) at its own luminance Y.
  Applied to the listed colour before the block is picked (after N26_LIT if both). Materials matched by name."""
import os, sys, json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import color as skc
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); V25 = f"{E}/v25"
for p in (V25, f"{E}/v23", f"{E}/v19"):
    if p not in sys.path: sys.path.insert(0, p)
def lin(rgb):
    c = np.asarray(rgb, float) / 255.0; return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def chrom(rgb):
    """-> (N,2) chromaticity and luminance Y for an (N,3) sRGB array"""
    L = lin(rgb).reshape(-1, 3); s = L.sum(1); Y = L @ np.array([0.2126, 0.7152, 0.0722]); ok = s > 1e-6
    rg = np.zeros((len(L), 2)); rg[ok] = L[ok, :2] / s[ok, None]; return rg, Y
def keep(rgb):
    rg, Y = chrom(rgb); m = (Y >= 0.03) & (Y <= 0.95); return rg[m]
def score(P, S):
    from colour25 import km, nearest
    Cs, _ = km(S); Cp, _ = km(P); rs = np.random.RandomState(1)
    Pq = P[rs.choice(len(P), min(20000, len(P)), replace=False)]; Sq = S[rs.choice(len(S), min(20000, len(S)), replace=False)]
    d1 = nearest(Pq, Cs); d2 = nearest(Sq, Cp); return dict(score=round(float(100 * (np.median(d1) + np.median(d2)) / 2), 3), m1=round(float(100 * np.median(d1)), 3), m2=round(float(100 * np.median(d2)), 3))
def photo_rgb(s):
    import photo25
    m = ndi.binary_erosion(photo25.load_mask(s), iterations=2); im = photo25.photo(s); a = np.asarray(im); v = photo25.veg(im)
    return a[m & ~v]
def sheet_rgb(tag):
    for p in (f"{E}/v2", f"{E}/scripts"):
        if p not in sys.path: sys.path.insert(0, p)
    import lib; rep = json.load(open(f"{E}/v19/split19_report.json"))[f"o5_{tag}"]; out = []
    for v in ("front", "right", "back"):
        if v not in rep["views"]: continue
        V = lib.load_view(f"{E}/v19/views/o5_{tag}/{v}.png"); m = ndi.binary_erosion(V["mask"], iterations=2); out.append(V["rgb"][m])
    return np.concatenate(out)
CAL = {"st_james": ("st_james", "st_james_S", "st_james_ST"), "university_college": ("university_college", "university_college_S", "university_college_ST"),
       "mississauga_ss": ("mississauga_ss", "mississauga_ss_S", "mississauga_ss_ST"), "cathedral": ("cathedral", "cathedral_S"), "robarts": ("robarts",)}
def calibrate():
    out = {}
    for s, tags in CAL.items():
        P = keep(photo_rgb(s))
        for t in tags: out[t] = score(P, keep(sheet_rgb(t))); print(t, out[t], flush=True)
    sc = lambda t: out[t]["score"]; ca, cs = sc("cathedral"), sc("cathedral_S")
    chk = {"UC S < 0.95 UC V0": sc("university_college_S") < 0.95 * sc("university_college"),
           "st_james S >= 0.95 V0": sc("st_james_S") >= 0.95 * sc("st_james"),
           "cathedral |V0-S| <= 0.15 mean": abs(ca - cs) <= 0.15 * (ca + cs) / 2}
    return dict(sheets=out, checks=chk, PASS=all(chk.values()))
def model_score(model_path, fit, s):
    import cam25, colour25, photo25
    M = cam25.Model(model_path); idimg, pm = colour25.model_view(M, fit, s); ids, top, side, other, roof = colour25.voxel_tables(M)
    ov = ndi.binary_erosion((idimg >= 0) & pm, iterations=2); vi = idimg[ov]
    lab = np.where(roof[vi][:, None], top[vi], side[vi]); ok = ~other[vi]
    rgb = np.clip(skc.lab2rgb(lab[ok][None])[0] * 255, 0, 255)
    im = photo25.photo(s); v = photo25.veg(im); P = keep(np.asarray(im)[pm & ~v & ndi.binary_erosion(pm, iterations=2)])
    return score(P, keep(rgb))
if __name__ == "__main__":
    if sys.argv[1] == "calibrate":
        r = calibrate(); json.dump(r, open(f"{HERE}/chroma26_calibration.json", "w"), indent=1); print(json.dumps(r["checks"]), "PASS" if r["PASS"] else "FAIL")

# ------------------------------------------------------------------ build hooks (N26_B1, N26_LIT)
LOG = {}
def install(mat19, mass18):
    if os.environ.get("N26_LIT"):
        n0 = mat19._nearest; base_pick = mat19.pick_blocks
        def nearest_rec(PL, cent):
            r = n0(PL, cent); LOG["last"] = (PL, r); return r
        def pick_lit(mats, cent, share, ids, labs):
            PL, lp = LOG.get("last", (None, None)); cent = np.array(cent, float).copy(); rows = []
            if PL is not None and lp is not None and lp.max() < len(mats):
                for j in range(len(mats)):
                    q = PL[(lp == j) & (PL[:, 0] >= 15)]
                    if len(q) < 50: continue
                    L = q[:, 0]; Lt = float(np.median(L[L >= np.median(L)]))
                    if Lt > cent[j, 0] > 1:
                        f = min(Lt / cent[j, 0], 1.5); old = cent[j].copy(); cent[j] = [Lt, cent[j, 1] * f, cent[j, 2] * f]
                        rows.append(dict(material=mats[j].get("name"), listed=[round(float(x), 1) for x in old], lit=[round(float(x), 1) for x in cent[j]]))
            LOG.setdefault("lit", []).append(rows); return base_pick(mats, cent, share, ids, labs)
        mat19._nearest = nearest_rec; mat19.pick_blocks = pick_lit
    if os.environ.get("N26_B1"):
        import mat23; mat19.pick_blocks = mat23.pick_blocks_wide(mat19.pick_blocks)
