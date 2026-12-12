"""round 26 section 1 (switch N26_PHOTO): front/back tie-break for an ambiguous camera fit, then the r25 2b nudge.
Rules fixed 2026-12-09 21:45 EST (PLAN section 1) BEFORE any tie-break number.

Tie-break only when the cam25 fit of base A is ambiguous AND its runner-up (best grid IoU more than 15 deg from the fitted az)
lies within 30 deg of az + 180. Cues vote FRONT / BACK / abstain:
  T1 provenance: photo25.photo_path(s) is the sheet's own input (v19/inputs/<SUBJ file>) -> FRONT; any other photo -> abstain.
  T2 appearance: structure map = |grad| of L* (Gaussian sigma 1) inside the cutout (photo: v2 mask; panel: lib.load_view mask),
     bbox-cropped, resized to 96 x 48 (w x h); NCC(photo, front panel) - NCC(photo, back panel) >= +0.03 FRONT, <= -0.03 BACK.
  T3 entrance: cached list F features whose kind or name contains door / entrance / portal / porch: count front vs back panel.
Resolved FRONT if FRONT votes >= 2 and BACK = 0 (BACK likewise: az += 180); else still ambiguous. A resolved fit is USED when
IoU >= 0.70. Output cache/tie26.json (per subject: cues, decision, the fit as used by 2b).
Nudge (r25 2b, shape25.compare on the resolved fit; ELIGIBLE = comparable + front axis + near-frontal + disagreement):
  (a) aspect disagreement: a0 <- a0 / clip(photo aspect / sheet aspect, 0.85, 1.15).
  (b) matched peaks with |dx| > 0.06: x map = monotone piecewise-linear through (0,0), (1,1), (sx, sx + clip(dx, +-0.06));
      anchors breaking monotonicity dropped. Applied when front / back panels are loaded (rgb, mask, holes; back mirrored:
      x -> 1 - f(1 - x)) and to the x of list mass / feature boxes on the front and back panels. Top plan not warped.
  (c) hull cut on the object-frame front and back silhouettes: 64 bins; bin used when the photo column reaches down >= 30% of
      the bbox height (lowest minus highest mask row) and is not a veg column; cells above max(photo skyline, column top - 0.15)
      (height fractions of the silhouette bbox) are cleared. Never adds.
Output cache/nudge26.json; the build reads only that file (never the photo).
AMENDMENT v2 (2026-12-09 21:48 EST, written AFTER seeing the runner-up azimuths of base A, so flagged post-hoc; logic, not a
threshold): the r25 comparability rule is axis-based (az within 20 deg of a panel axis), so the ambiguity test is too:
  - if the runner-up is within 20 deg of the SAME panel axis as the fit (e.g. Robarts 348 vs 15: a left/right mirror of a
    near-frontal view), the ambiguity does not change which panel is compared -> USED for 2b without cues ("same axis");
  - if the fit is within 20 deg of the front (back) axis and the runner-up within 20 deg of the back (front) axis, it is a
    front/back flip and the cues decide (v1 used "within 30 deg of az + 180", which missed UC: 18 vs 160);
  - anything else stays ambiguous. Cues, vote rule and IoU >= 0.70 unchanged."""
import os, sys, json, math
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); V25 = f"{E}/v25"
for p in (V25, f"{E}/v19", f"{E}/v2", f"{E}/scripts"):
    if p not in sys.path: sys.path.insert(0, p)
DOORW = ("door", "entrance", "portal", "porch")
def fit_runner(M, tgt, fovs, sub):
    import cam25
    r = cam25.fit(M, tgt, fovs=fovs, sub=sub); best = None
    for fov in fovs:
        for el in cam25.ELS:
            for az in cam25.AZS:
                d = abs(az - r["az"]) % 360; d = min(d, 360 - d)
                if d <= 15: continue
                j, _, _ = cam25.place(cam25.silhouette(M, az, el, fov, sub=sub), tgt)
                if best is None or j > best[0]: best = (j, az, el, fov)
    r["runner"] = dict(iou=round(best[0], 3), az=best[1], el=best[2], fov=best[3]); return r
def smap(rgb, m):
    from skimage import color as skc
    L = skc.rgb2lab(np.asarray(rgb, float) / 255.0)[..., 0]; g = np.hypot(ndi.sobel(ndi.gaussian_filter(L, 1), 0), ndi.sobel(ndi.gaussian_filter(L, 1), 1)) * m
    ys, xs = np.nonzero(m); c = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return np.asarray(Image.fromarray(c.astype(np.float32)).resize((96, 48), Image.BILINEAR))
def ncc(a, b):
    a = a - a.mean(); b = b - b.mean(); return float((a * b).sum() / max(np.sqrt((a * a).sum() * (b * b).sum()), 1e-9))
def cues(s):
    import photo25, lib, new19
    v = {}
    v["T1"] = "FRONT" if os.path.abspath(photo25.photo_path(s)) == os.path.abspath(f"{E}/v19/inputs/{new19.SUBJ[s][0]}") else "abstain"
    pm = photo25.load_mask(s); ph = np.asarray(photo25.photo(s)); P = smap(ph, pm); nc = {}
    for pan in ("front", "back"):
        p = f"{E}/v19/views/o5_{s}/{pan}.png"
        if os.path.exists(p): V = lib.load_view(p); nc[pan] = ncc(P, smap(V["rgb"], V["mask"]))
    d = nc.get("front", 0) - nc.get("back", 0) if len(nc) == 2 else 0.0
    v["T2"] = "FRONT" if d >= 0.03 else ("BACK" if d <= -0.03 else "abstain"); v["T2_ncc"] = {k: round(x, 4) for k, x in nc.items()}
    lst = json.load(open(f"{E}/v18/cache/list_sonnet_{s}_s_m_p_r.json")); cnt = {"front": 0, "back": 0}
    for f in lst.get("features", []):
        if f.get("panel") in cnt and any(w in f"{f.get('kind', '')} {f.get('name', '')}".lower() for w in DOORW): cnt[f["panel"]] += 1
    v["T3"] = "FRONT" if cnt["front"] > cnt["back"] else ("BACK" if cnt["back"] > cnt["front"] else "abstain"); v["T3_doors"] = cnt
    return v
def tiebreak(run_models, subs):
    import cam25, photo25
    out = {}
    for s in subs:
        M = cam25.Model(f"{run_models}/m18_{s}/model.json"); r = fit_runner(M, cam25.canvas(photo25.load_mask(s)), cam25.photo_fovs(s), cam25.sub_points(M))
        c = cues(s); dec, flip = decide(r, c)
        f = dict(r)
        if dec == "BACK": f["az"] = (f["az"] + 180) % 360
        f["used"] = bool(f["iou"] >= 0.70 and (not r["ambiguous"] or dec in ("FRONT", "BACK", "same axis")))
        out[s] = dict(fit=r, cues=c, flip=bool(flip), decision=dec, fit_used=f); print(s, dec, json.dumps(c), "runner", r["runner"], "az", r["az"], flush=True)
    json.dump(out, open(f"{HERE}/cache/tie26.json", "w"), indent=1); return out
def axis(az):
    d = {a: min(abs(az - a) % 360, 360 - abs(az - a) % 360) for a in (0, 90, 180, 270)}; a = min(d, key=d.get); return a if d[a] <= 20 else None
def decide(r, c):
    votes = [c[k] for k in ("T1", "T2", "T3")]; nf, nb = votes.count("FRONT"), votes.count("BACK")
    if not r["ambiguous"]: return "not ambiguous", False
    a, b = axis(r["az"]), axis(r["runner"]["az"])
    if a is not None and a == b: return "same axis", False
    flip = a is not None and b is not None and {a, b} == {0, 180}
    if not flip: return "no front/back flip", False
    return ("FRONT" if nf >= 2 and nb == 0 else ("BACK" if nb >= 2 and nf == 0 else "unresolved")), True
def redecide():
    out = json.load(open(f"{HERE}/cache/tie26.json"))
    for s, v in out.items():
        r = v["fit"]; dec, flip = decide(r, v["cues"]); f = dict(r)
        if dec == "BACK": f["az"] = (f["az"] + 180) % 360
        f["used"] = bool(f["iou"] >= 0.70 and (not r["ambiguous"] or dec in ("FRONT", "BACK", "same axis")))
        v.update(decision=dec, flip=flip, fit_used=f); print(s, dec, "used", f["used"], flush=True)
    json.dump(out, open(f"{HERE}/cache/tie26.json", "w"), indent=1)
def xmap_anchors(rep):
    """matched peaks with |dx| > 0.06 from shape25's report -> anchors [(sheet x, new x)]"""
    an = [(0.0, 0.0)]; pp = rep["peaks_photo"]; sp = list(rep["peaks_sheet"])
    for x, _ in pp:
        if not sp: break
        j = min(range(len(sp)), key=lambda i: abs(sp[i][0] - x))
        if abs(sp[j][0] - x) > 0.15: continue
        sx = sp.pop(j)[0]
        if abs(x - sx) > 0.06: an.append((sx, sx + float(np.clip(x - sx, -0.06, 0.06))))
    an.append((1.0, 1.0)); an.sort(); ok = [an[0]]
    for a in an[1:]:
        if a[1] > ok[-1][1] and a[0] > ok[-1][0]: ok.append(a)
    return ok if len(ok) > 2 else None
def plan_nudge(subs):
    import shape25, photo25
    tie = json.load(open(f"{HERE}/cache/tie26.json")); out = {}
    for s in subs:
        f = tie[s]["fit_used"]; rep = shape25.compare(s, f); n = dict(eligible=rep["eligible"], role=rep["role"], why=rep["why"], disagreements=rep["disagreements"])
        if rep["eligible"]:
            pa, sa = rep["aspect"]; n["k"] = float(np.clip(pa / sa, 0.85, 1.15)) if any(d.startswith("aspect") for d in rep["disagreements"]) else 1.0
            n["xmap"] = xmap_anchors(rep)
            pm = photo25.load_mask(s); vc = set(json.load(open(f"{V25}/photo25_masks.json"))[s].get("veg_cols", []))
            ys, xs = np.nonzero(pm); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; c = pm[y0:y1, x0:x1]; h, w = c.shape
            sky, use = [], []
            for i in range(64):
                cols = range(int(i * w / 64), max(int((i + 1) * w / 64), int(i * w / 64) + 1)); top = h; bot = -1; veg = 0
                for x in cols:
                    r_ = np.nonzero(c[:, x])[0]
                    if len(r_): top = min(top, r_[0]); bot = max(bot, r_[-1])
                    veg += (x0 + x) in vc
                sky.append(round(1 - top / h, 4) if bot >= 0 else 0.0); use.append(bool(bot >= 0 and (bot - top + 1) / h >= 0.30 and veg < 0.5 * len(cols)))
            n["skyline"] = sky; n["use"] = use
        out[s] = n; print(s, json.dumps({k: v for k, v in n.items() if k not in ("skyline", "use")}), flush=True)
    json.dump(out, open(f"{HERE}/cache/nudge26.json", "w"), indent=1); return out

# ------------------------------------------------------------------ build hooks (N26_PHOTO)
CUR = {"s": None, "n": None}
def _f(an):
    xs, ys = zip(*an); return lambda x: np.interp(x, xs, ys)
def _warp_x(arr, f):
    """resample columns: output column at x takes the source column f^-1(x) (arrays cropped to the object bbox)"""
    w = arr.shape[1]; xo = (np.arange(w) + 0.5) / w; xs_, ys_ = f.__an__
    src = np.interp(xo, ys_, xs_); idx = np.clip((src * w).astype(int), 0, w - 1); return arr[:, idx]
def install(lib, mass18):
    lv0 = lib.load_view; vm0 = lib.view_masks
    def lv(path):
        V = lv0(path); n = CUR["n"]; s = CUR["s"]
        if not n or not n.get("xmap") or not s: return V
        base = os.path.basename(path); d = os.path.basename(os.path.dirname(path))
        if d != f"o5_{s}" or base not in ("front.png", "back.png"): return V
        an = n["xmap"] if base == "front.png" else [(1 - b, 1 - a) for a, b in reversed([(x, y) for x, y in n["xmap"]])]
        an = [(1 - a, 1 - b) for a, b in reversed(n["xmap"])] if base == "back.png" else an
        f = _f(an); f.__an__ = tuple(zip(*an)); V = dict(V)
        for k in ("mask", "holes", "rgb"):
            if k in V and isinstance(V[k], np.ndarray) and V[k].ndim >= 2: V[k] = _warp_x(V[k], f)
        return V
    def vm(V, W, H, D, R_):
        out, rep = vm0(V, W, H, D, R_); n = CUR["n"]
        if not n or not n.get("skyline"): return out, rep
        cut = 0
        for key in ("front", "back"):
            if key not in out: continue
            m = out[key].copy(); Hs, Ws = m.shape
            for x in range(Ws):
                col = np.nonzero(m[:, x])[0]
                if not len(col): continue
                i = min(63, int(x * 64 / Ws))
                if not n["use"][i]: continue
                ftop = 1 - col[0] / Hs; allow = max(n["skyline"][i], ftop - 0.15)
                y_lim = int(math.ceil((1 - allow) * Hs - 1e-9)); c = m[:y_lim, x].sum(); m[:y_lim, x] = False; cut += int(c)
            out[key] = m
        rep["n26_cut_cells"] = cut; print("N26 hull cut cells", cut, flush=True); return out, rep
    lib.load_view = lv; lib.view_masks = vm
def adjust(s, a0, lst):
    src = f"{E}/v30/cache/nudge30_force.json" if os.environ.get("N30_PHOTO_FORCE") == "1" else f"{HERE}/cache/nudge26.json"   # round 30 diagnostic (v30/photoforce30.py)
    n = json.load(open(src)).get(s); CUR["s"] = s; CUR["n"] = n if n and n.get("eligible") else None
    if not CUR["n"]: return a0, lst
    a1 = a0 / n["k"]
    if n.get("xmap") and lst:
        f = _f(n["xmap"]); fb = _f([(1 - a, 1 - b) for a, b in reversed(n["xmap"])]); lst = json.loads(json.dumps(lst))
        for grp in ("masses", "features"):
            for it in lst.get(grp, []):
                g = f if it.get("panel") == "front" else (fb if it.get("panel") == "back" else None)
                if g and it.get("box"): b = it["box"]; it["box"] = [float(g(b[0] / 100) * 100), b[1], float(g(b[2] / 100) * 100), b[3]]
    print("N26_PHOTO", s, "a0", round(a0, 4), "->", round(a1, 4), "xmap", n.get("xmap"), flush=True); return a1, lst
if __name__ == "__main__":
    subs = ["st_james", "university_college", "robarts", "mississauga_ss", "cathedral"]
    if sys.argv[1] == "tie": tiebreak(sys.argv[2], subs)
    elif sys.argv[1] == "redecide": redecide()
    elif sys.argv[1] == "nudge": plan_nudge(subs)
