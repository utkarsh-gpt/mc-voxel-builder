"""round 24: FREE sheet gates, computed on a split sheet before any list call (rules fixed before any new sheet exists).

    python sheet24.py <subject> ...      -> prints one json line per subject, appends to v24/sheet24.json

Gates (PLAN.md section 1); a sheet passes when every gate that applies passes:
  colour   |object L* median of the three elevations - L* median of the building in the photo| <= 8. Sheet object pixels =
           split8's panel masks (<view>_mask.png). Photo building = rembg "isnet-general-use" mask of the photo (free, local
           model). Set 18:11 after seeing u2net fail on 3 of 5 photos and BEFORE any new sheet existed: when the mask covers
           less than 5% of the photo (St James: a dusk photo, nothing found) the gate is n/a for that subject.
  stretch  plan stretch <= 1.20: max(rt/rho, rho/rt), rt = the plan's depth ratio as the v14 selection reads it, rho = the
           selection's consensus; a plan split8 dropped for its footprint aspect uses that aspect; no plan kept = fail.
  ridge    (St James, cathedral only) a ridge can be read from the plan: round-23 line map (Lab dE > 15 from a median
           filter over 2 blocks), and somewhere in the middle half of the plan across one axis a line run covering >= 40%
           of the plan's extent along that axis (a single row/column band of 1 block).
  sheet    valid19.sheet_check before building: worst disagreement share over elevation pairs (the pairs it counts) <= 0.35.
  thin     the thinnest thin part >= 1 block: in the top 30% of each elevation's object height, runs narrower than 3 blocks
           are thin parts; per row the narrowest such run; the median of those per-row minima over the rows below the top
           10% of the object (tips are allowed to taper). No thin rows = pass (n/a). px per block = the front panel's object
           width / the subject's footprint in blocks from its V0 list (mass18.foot_blocks).
  panels   split8 keeps all 4 panels.
  ink      split8 had to remove nothing that is not the object (no caption, frame or line component in any panel).
"""
import os, sys, json, math, re
import numpy as np
from PIL import Image
from skimage import color as skc
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); V19 = f"{E}/v19"
sys.path.insert(0, V19); sys.path.insert(0, HERE)
COL_MAX = 8.0; STRETCH_MAX = 1.20; RIDGE_SHARE = 0.40; LINE_DE = 15.0; SHEET_MAX = 0.35; THIN_MIN = 1.0; THIN_W = 3.0
RIDGE_SUBJ = ("st_james", "cathedral")
_SESS = None
def photo_L(s):
    global _SESS
    import new19
    from rembg import remove, new_session
    if _SESS is None: _SESS = new_session("isnet-general-use")
    im = Image.open(f"{V19}/inputs/{new19.SUBJ[s][0]}").convert("RGB"); im.thumbnail((800, 800))
    m = np.asarray(remove(im, session=_SESS, only_mask=True)) > 128; L = skc.rgb2lab(np.asarray(im) / 255.0)[..., 0]
    return (float(np.median(L[m])) if m.any() else float("nan")), float(m.mean())
def panel(s, v):
    d = f"{V19}/views/o5_{s}"
    if not os.path.exists(f"{d}/{v}.png"): return None, None
    im = np.asarray(Image.open(f"{d}/{v}.png").convert("RGB")) / 255.0; mk = np.asarray(Image.open(f"{d}/{v}_mask.png").convert("L")) > 127
    return im, mk
def line_map(im, mk, ppb):
    lab = skc.rgb2lab(im); w = max(3, int(round(2 * ppb)) | 1)
    med = np.stack([ndi.median_filter(lab[..., c], size=w) for c in range(3)], -1)
    return (np.linalg.norm(lab - med, axis=-1) > LINE_DE) & mk
def ridge(im, mk, ppb):
    ln = line_map(im, mk, ppb); ys, xs = np.nonzero(mk)
    if not len(ys): return False, 0.0
    best = 0.0; band = max(1, int(round(ppb)))
    for ax in (0, 1):                     # ax 0: rows (a line along x), ax 1: columns
        lo, hi = (ys.min(), ys.max()) if ax == 0 else (xs.min(), xs.max()); a, b = lo + (hi - lo) // 4, hi - (hi - lo) // 4
        ext = (xs.max() - xs.min() + 1) if ax == 0 else (ys.max() - ys.min() + 1)
        for k in range(a, b + 1):
            sl = ln[k:k + band, :] if ax == 0 else ln[:, k:k + band]
            cover = sl.any(axis=0 if ax == 0 else 1).sum() / ext; best = max(best, float(cover))
    return best >= RIDGE_SHARE, round(best, 3)
def thin(s, ppb):
    mins = []
    for v in ("front", "right", "back"):
        im, mk = panel(s, v)
        if mk is None: continue
        ys = np.nonzero(mk.any(1))[0]; top, bot = ys.min(), ys.max(); h = bot - top + 1
        for y in range(top + int(0.10 * h), top + int(0.30 * h)):
            row = mk[y]; lab, n = ndi.label(row); w = [int((lab == i).sum()) for i in range(1, n + 1)]; w = [q for q in w if 2 <= q < THIN_W * ppb]
            if w: mins.append(min(w) / ppb)
    return (round(float(np.median(mins)), 2) if mins else None), len(mins)
def gates(s):
    import new19, subj24
    b, var = subj24.base(s); mass18, feat17, h16, H14 = new19._build_env([s]); lib = mass18.lib
    rp = json.load(open(f"{V19}/split19_report.json"))[f"o5_{s}"]; ck = rp["checks"]; out = {"subject": s, "base": b, "variant": var}
    # colour
    Ls = []
    for v in ("front", "right", "back"):
        im, mk = panel(s, v)
        if mk is not None and mk.any(): Ls.append(skc.rgb2lab(im)[..., 0][mk])
    sL = float(np.median(np.concatenate(Ls))); pL, share = photo_L(s); app = share >= 0.05
    out["colour"] = dict(sheet_L=round(sL, 1), photo_L=round(pL, 1), gap=round(sL - pL, 1), photo_mask=round(share, 3), applies=app, ok=(not app) or abs(sL - pL) <= COL_MAX)
    # stretch
    views, a0, rho, sel = H14.select(s); why = ck["dropped"].get("top", ""); est = [e for e in sel.get("estimators", []) if e.startswith(f"o5_{s}.top=")]
    if why.startswith("footprint aspect off"):
        r = float(re.search(r"\(([\d.]+)x\)", why).group(1)); k = max(r, 1 / r)
    elif est and not why: rt = float(re.search(r"top=([\d.]+)", est[0]).group(1)); k = max(rt / float(rho), float(rho) / rt)
    else: k = None
    out["stretch"] = dict(value=None if k is None else round(k, 3), why=why or (est[0] if est else "no plan estimate"), ok=k is not None and k <= STRETCH_MAX + 1e-9)
    # px per block from the V0 list's footprint
    cp = f"{E}/v18/cache/list_sonnet_{b}_s_m_p_r.json"; foot = mass18.foot_blocks(json.load(open(cp))) if os.path.exists(cp) else None
    im, mk = panel(s, "front"); xs = np.nonzero(mk.any(0))[0]; fw = xs.max() - xs.min() + 1
    ppb = fw / foot if foot else None; out["px_per_block"] = None if ppb is None else round(ppb, 2); out["foot"] = foot
    # ridge
    tim, tmk = panel(s, "top")
    if tim is not None and ppb: f, cov = ridge(tim, tmk, ppb); out["ridge"] = dict(found=f, best_cover=cov, applies=b in RIDGE_SUBJ, ok=f or b not in RIDGE_SUBJ)
    else: out["ridge"] = dict(found=False, best_cover=None, applies=b in RIDGE_SUBJ, ok=b not in RIDGE_SUBJ)
    # sheet
    import valid19
    tp = f"{V19}/views/o5_{s}/top.png"; vw = dict(views, top=tp) if os.path.exists(tp) else views; V = {v: lib.load_view(p) for v, p in vw.items()}
    r = valid19.sheet_check(V, lib, mass18.h15, a0, rho)
    worst = r["differ"] if r["fail"] else 0.0
    out["sheet"] = dict(value=worst, pairs=r["pairs"], ok=not r["fail"])
    # thin
    if ppb: t, n = thin(s, ppb); out["thin"] = dict(value=t, rows=n, ok=t is None or t >= THIN_MIN)
    else: out["thin"] = dict(value=None, rows=0, ok=False)
    out["panels"] = dict(kept=ck["kept"], ok=len(ck["kept"]) == 4)
    removed = {v: p["clean"] for v, p in ck["panels"].items() if p["clean"]}; out["ink"] = dict(removed=removed, ok=not removed)
    names = ("colour", "stretch", "ridge", "sheet", "thin", "panels", "ink"); out["failed"] = [g for g in names if not out[g]["ok"]]; out["pass"] = not out["failed"]
    return out
if __name__ == "__main__":
    op = f"{HERE}/sheet24.json"; allr = json.load(open(op)) if os.path.exists(op) else {}
    for s in sys.argv[1:]:
        r = gates(s); allr[s] = r; json.dump(allr, open(op, "w"), indent=1, default=float)
        print(s, json.dumps({k: (v if not isinstance(v, dict) else {a: b for a, b in v.items() if a != "pairs"}) for k, v in r.items()}, default=float), flush=True)
