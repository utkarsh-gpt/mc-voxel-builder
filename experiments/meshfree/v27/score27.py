"""round 27 score27: palette / blotch evaluation of finished models (free, deterministic; changes no build).
Rules fixed BEFORE any score27 number (PLAN 3). Honesty note: blotch27.py front-elevation numbers for A2/B1/EYE were seen while writing
PALETTE_PROPOSAL.md (before this file); the composite below was written without re-looking at them and is not tuned afterwards.

Views: front, right, back, left as valid19 sees them (valid19.model_view: the first block along each ray; valid19.drawing: the drawing at
block resolution, median colour of the cell). Block colour = the Stage 0 table's OKLab side mean of the block's full base block
(c27.base_of: stairs/slab/wall forms -> their full block); glass is left out of every colour measure. dE = 100 x OKLab distance.
Per view, over 4-neighbour pairs of cells both showing a non-glass block:
  ids        distinct base blocks shown (non-glass)
  edge       share of pairs with different base blocks
  hard       share of pairs with dE > 10 (a visible step)              needless  share of pairs with different blocks but dE < 3
  small      same-block 4-connected components of < 4 cells; small_per100 = per 100 cells
  sheet_hard the drawing's own 'hard' rate on the same grid (cells the drawing covers)
Per building (cell / pair weighted over the 4 views):
  BI = hard + needless + 0.02 x small_per100        (blotch index, lower = calmer; THE calibrated composite)
  ids_view_max, ids_building (distinct non-glass base blocks over the 4 views), hard, needless, small_per100, sheet_hard
  leaks      share of shown non-glass cells whose base block is not in the building's Stage 1 plan (v27/cache/pal_<s>.json), when present
  contrast   |L| difference (OKLab, x100) between the most shown base block and the share-weighted mean of the other blocks with >= 5% share
  noise_sd   share-weighted std of the Stage 0 'noise' over shown blocks with >= 2% share
  hue_span   smallest arc (deg) covering the OKLCh hues of shown blocks with >= 5% share and chroma >= 0.03
  squint     front + right: both colour fields blurred (Gaussian sigma 2 cells, masked); ab = 100 x median ab distance on the drawing's lit half
             (cells with drawn L >= the view's median); rho = Spearman of L over cells both show (lightness ORDER, not level)
  guards     valid19 outline / colour / detail of the same run (its valid19.json), dims and block count of model.json
CALIBRATION (run first, `python score27.py calibrate`), on models already built, by-eye verdicts (NOTES r26 + Utkarsh via the parent):
  P1 cathedral: v26 B1 (tan) better than v26 A2 (brown blotches)      -> BI(B1) < BI(A2)
  P2 st_james: v26 A2 better than v26 B1 (cream/brown patchwork)      -> BI(A2) < BI(B1)
  P3 university_college 'sandstone beats grey' was judged on the r24 SHEETS; the S sheet was never built and the verdict is about hue,
     which score27 does not judge (nothing is compared with the photo) -> N/A, reported.
  PASS = P1 and P2 ranked as by eye AND the old valid19 colour guard ranks at least one of them the other way.
  FAIL -> BI is reported only (dropped as a gate), and variants are judged by the crops + the other columns.
usage: python score27.py calibrate | python score27.py <tag ...>   (tag dirs: v27/runs/<tag> or v26/runs/<tag>)"""
import json, os, sys
import numpy as np
from scipy import ndimage as ndi
from scipy.stats import spearmanr
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
sys.path[:0] = [HERE, f"{E}/v19", f"{E}/v18", f"{E}/v17", f"{E}/v4", f"{E}/v2", f"{E}/scripts"]
import c27
LARGE = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral"); VIEWS = ("front", "right", "back", "left")
_ENV = {}
def env(s, size):
    if "m" not in _ENV:
        import new19; _ENV["m"] = new19._build_env(list(LARGE))
    mass18, feat17, h16, H14 = _ENV["m"]; lib = mass18.lib
    key = (s, tuple(size))
    if key not in _ENV:
        views, a0, rho, sel = H14.select(s); V = {v: lib.load_view(p) for v, p in views.items()}; M, flips = lib.view_masks(V, *size, 3); _ENV[key] = (V, flips)
    return _ENV[key]
def okgrid(lab):
    from skimage import color as skc
    rgb = np.clip(skc.lab2rgb(lab), 0, 1) * 255; return c27.rgb_to_ok(rgb.reshape(-1, 3)).reshape(lab.shape)
def pairs(Eid, col):
    ne, d = [], []
    for a, b in ((Eid[:, :-1], Eid[:, 1:]), (Eid[:-1], Eid[1:])):
        ok = (a >= 0) & (b >= 0); a, b = a[ok], b[ok]; dd = 100 * np.linalg.norm(col[a] - col[b], axis=1); g = ~np.isnan(dd); ne.append(a[g] != b[g]); d.append(dd[g])
    return np.concatenate(ne), np.concatenate(d)
def blur(F, m, s=2.0):
    w = ndi.gaussian_filter(m.astype(float), s); return np.stack([ndi.gaussian_filter(np.where(m, F[..., c], 0), s) for c in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
def score_model(s, path, plan=None, guards=None):
    import valid19
    A, col, ids, d = c27.load_model(path); bases = [c27.base_of(i) for i in ids]; ub = sorted(set(bases)); bix = np.array([ub.index(b) for b in bases])
    bcol = np.array([c27.ok_of(b) if c27.ok_of(b) is not None else [np.nan] * 3 for b in ub], float)
    for k, i in enumerate(ids):                                   # unknown to the table: the model's own bake colour
        if np.isnan(bcol[bix[k]]).any() and not np.isnan(col[k]).any(): bcol[bix[k]] = col[k]
    glass = np.array([c27.is_glass(b) for b in ub])
    V, flips = env(s, A.shape); out = {"views": {}}; agg = dict(pairs=0, ne=0, hard=0, needless=0, small=0, cells=0, sh_pairs=0, sh_hard=0); cnt = {}
    for v in VIEWS:
        if v not in V: continue
        hit, bi, dep, f = valid19.model_view(A, v); Eid = np.where(hit, bix[np.clip(bi, 0, None)], -1); Eid = np.where((Eid >= 0) & ~glass[np.clip(Eid, 0, None)], Eid, -1)
        ne, dd = pairs(Eid, bcol); u, c = np.unique(Eid[Eid >= 0], return_counts=True)
        for a, b in zip(u, c): cnt[ub[a]] = cnt.get(ub[a], 0) + int(b)
        small = 0
        for i in u:
            lab_, n = ndi.label(Eid == i); sz = np.bincount(lab_.ravel())[1:]; small += int((sz < 4).sum())
        dm, dl, _ = valid19.drawing(v, V, flips, hit.shape); dok = okgrid(dl); shm = dm.copy()
        sd = [100 * np.linalg.norm(dok[:, :-1][shm[:, :-1] & shm[:, 1:]] - dok[:, 1:][shm[:, :-1] & shm[:, 1:]], axis=1), 100 * np.linalg.norm(dok[:-1][shm[:-1] & shm[1:]] - dok[1:][shm[:-1] & shm[1:]], axis=1)]
        sd = np.concatenate(sd); cells = int((Eid >= 0).sum())
        r = dict(ids=int(len(u)), edge=round(float(ne.mean()), 3) if len(ne) else 0, hard=round(float((dd > 10).mean()), 3) if len(dd) else 0, needless=round(float((ne & (dd < 3)).mean()), 3) if len(dd) else 0,
                 small_per100=round(100 * small / max(cells, 1), 2), cells=cells, sheet_hard=round(float((sd > 10).mean()), 3) if len(sd) else None)
        if v in ("front", "right"):
            M = (Eid >= 0) & dm; mc = np.where((Eid >= 0)[..., None], bcol[np.clip(Eid, 0, None)], 0)
            if M.sum() > 30:
                bm, bs = blur(mc, Eid >= 0), blur(dok, dm); lit = M & (dok[..., 0] >= np.median(dok[..., 0][dm]))
                r["squint_ab"] = round(float(100 * np.median(np.linalg.norm(bm[lit][:, 1:] - bs[lit][:, 1:], axis=1))), 2); r["squint_rho"] = round(float(spearmanr(bm[M][:, 0], bs[M][:, 0])[0]), 3)
        out["views"][v] = r
        agg["pairs"] += len(dd); agg["ne"] += int(ne.sum()); agg["hard"] += int((dd > 10).sum()); agg["needless"] += int((ne & (dd < 3)).sum()); agg["small"] += small; agg["cells"] += cells
        agg["sh_pairs"] += len(sd); agg["sh_hard"] += int((sd > 10).sum())
    P = max(agg["pairs"], 1); hard = agg["hard"] / P; needless = agg["needless"] / P; spc = 100 * agg["small"] / max(agg["cells"], 1)
    tot = sum(cnt.values()); sh = {k: v / tot for k, v in cnt.items()}; order = sorted(sh, key=lambda k: -sh[k])
    L = {k: float(c27.ok_of(k)[0]) if c27.ok_of(k) is not None else np.nan for k in sh}
    sec = [k for k in order[1:] if sh[k] >= 0.05 and not np.isnan(L[k])]
    contrast = 100 * abs(L[order[0]] - np.average([L[k] for k in sec], weights=[sh[k] for k in sec])) if sec and not np.isnan(L[order[0]]) else None
    nz = [(c27.t27()[k]["noise"], sh[k]) for k in sh if sh[k] >= 0.02 and k in c27.t27()]
    noise_sd = float(np.sqrt(np.average((np.array([a for a, _ in nz]) - np.average([a for a, _ in nz], weights=[w for _, w in nz])) ** 2, weights=[w for _, w in nz]))) if nz else None
    hues = []
    for k in sh:
        o = c27.ok_of(k)
        if o is not None and sh[k] >= 0.05 and np.hypot(o[1], o[2]) >= 0.03: hues.append(np.degrees(np.arctan2(o[2], o[1])) % 360)
    span = 0.0
    if len(hues) > 1:
        h = np.sort(hues); gaps = np.diff(np.r_[h, h[0] + 360]); span = float(360 - gaps.max())
    agg_out = dict(BI=round(hard + needless + 0.02 * spc, 4), hard=round(hard, 3), needless=round(needless, 3), small_per100=round(spc, 2), edge=round(agg["ne"] / P, 3),
                   ids_view_max=max(q["ids"] for q in out["views"].values()), ids_building=len(cnt), sheet_hard=round(agg["sh_hard"] / max(agg["sh_pairs"], 1), 3),
                   contrast=round(contrast, 1) if contrast is not None else None, noise_sd=round(noise_sd, 2) if noise_sd is not None else None, hue_span=round(span, 1),
                   squint_ab=round(float(np.mean([q["squint_ab"] for q in out["views"].values() if "squint_ab" in q])), 2) if any("squint_ab" in q for q in out["views"].values()) else None,
                   squint_rho=round(float(np.mean([q["squint_rho"] for q in out["views"].values() if "squint_rho" in q])), 3) if any("squint_rho" in q for q in out["views"].values()) else None,
                   dims=d["size"], blocks=len(d["voxels"]), top=[(k, round(sh[k], 3)) for k in order[:6]])
    if plan:
        pal = set(plan.get("palette_all") or [])
        if pal: agg_out["leaks"] = round(sum(v for k, v in sh.items() if k not in pal), 3); agg_out["leak_blocks"] = [k for k in order if k not in pal][:6]
    if guards: agg_out.update({g: guards.get(g) for g in ("outline", "colour", "detail")})
    out.update(agg_out); return out
def run_dir(tag):
    for p in (f"{HERE}/runs/{tag}", f"{E}/v26/runs/{tag}"):
        if os.path.isdir(p + "/models"): return p
    raise SystemExit(f"no run {tag}")
def guards_of(rd, s):
    p = f"{rd}/valid19.json"
    if not os.path.exists(p): return None
    c = json.load(open(p)).get(s, {}).get("checks", {}); return {k: (c.get(k) or {}).get("value") for k in ("outline", "colour", "detail")}
def plan_of(s, rd=None):
    """the run's own plan (runs/<tag>/plans/pal_<s>.json); a run without plans (A2, v26 runs) uses the N27_PLAN report run's plan
    (runs/PLAN/plans: palette_all = mat19's material blocks, i.e. what A2 paints). Amendment 00:07, plumbing only, no rule change."""
    for p in ([f"{rd}/plans/pal_{s}.json"] if rd else []) + [f"{HERE}/runs/PLAN/plans/pal_{s}.json", f"{HERE}/cache/pal_{s}.json"]:
        if os.path.exists(p): return json.load(open(p))
    return None
def score_tag(tag, subs=LARGE):
    rd = run_dir(tag); res = {}
    for s in subs:
        mp = f"{rd}/models/m18_{s}/model.json"
        if os.path.exists(mp): res[s] = score_model(s, mp, plan_of(s, rd), guards_of(rd, s)); print(tag, s, json.dumps({k: v for k, v in res[s].items() if k != "views"}), flush=True)
    os.makedirs(f"{HERE}/runs/{tag}", exist_ok=True); json.dump(res, open(f"{HERE}/runs/{tag}/score27.json", "w"), indent=1); return res
def calibrate():
    a2, b1 = run_dir("A2"), run_dir("B1"); r = {}
    for s in ("cathedral", "st_james"):
        r[s] = {t: score_model(s, f"{d}/models/m18_{s}/model.json", None, guards_of(d, s)) for t, d in (("A2", a2), ("B1", b1))}
    p1 = r["cathedral"]["B1"]["BI"] < r["cathedral"]["A2"]["BI"]; p2 = r["st_james"]["A2"]["BI"] < r["st_james"]["B1"]["BI"]
    g1 = r["cathedral"]["B1"]["colour"] > r["cathedral"]["A2"]["colour"]; g2 = r["st_james"]["A2"]["colour"] > r["st_james"]["B1"]["colour"]
    res = dict(P1=dict(ok=bool(p1), BI_B1=r["cathedral"]["B1"]["BI"], BI_A2=r["cathedral"]["A2"]["BI"], guard_ok=bool(g1), colour_B1=r["cathedral"]["B1"]["colour"], colour_A2=r["cathedral"]["A2"]["colour"]),
               P2=dict(ok=bool(p2), BI_A2=r["st_james"]["A2"]["BI"], BI_B1=r["st_james"]["B1"]["BI"], guard_ok=bool(g2), colour_A2=r["st_james"]["A2"]["colour"], colour_B1=r["st_james"]["B1"]["colour"]),
               P3="N/A: the UC verdict was on the r24 sheets (S never built) and is about hue, which score27 does not judge",
               PASS=bool(p1 and p2 and not (g1 and g2)), detail={s: {t: {k: v for k, v in q.items() if k != "views"} for t, q in x.items()} for s, x in r.items()})
    json.dump(res, open(f"{HERE}/calibration27.json", "w"), indent=1); print(json.dumps({k: v for k, v in res.items() if k != "detail"}, indent=1)); return res
if __name__ == "__main__":
    if sys.argv[1:2] == ["calibrate"]: calibrate()
    else:
        for t in sys.argv[1:]: score_tag(t)
