"""round 26 detail (PLAN section 3), switch N26_SHADE. Rules fixed 2026-12-09 21:45 EST before any build or score.
After the colour stage (mat19, + N26_B1 / N26_LIT if on) each shown surface block (face_samples N > 0) has its drawn L*
(face_samples mean S, shading-flattened). Per assigned block id b (= one material, or a parts colour): m_b = median drawn L*
of its shown blocks; delta = drawn L* - m_b: <= -12 -> DARK tier, >= +12 -> LIGHT tier. A tier cell is kept only when at least
2 of its 6 face neighbours are shown blocks of the same tier and same base block (no single specks). Tier block for b: same
kind (mat19 KIND: wood / fabric / metal / masonry), not used as any base block of this build, a*b* within 10 of b, L* between
6 and 25 darker (lighter) than b, the one closest to b - 12 (b + 12); none -> that tier is not used for b. Only the shown
surface blocks change; shape, features (painted later) and counts are unchanged. Report: rep['shade'] per base block.

N26_WIN (added 2026-12-09 22:00 EST after N26_SHADE's first cycle showed little effect; written BEFORE any WIN build): windows
DETECTED on the drawing join the list's features, so the existing round-17/20 feature path (snap, contrast test, paint, recess
one block with a glass pane) builds them. Only for builds whose list has materials AND at least one listed window (a building
with windows; animals and old lists are skipped). Per elevation the build uses (front / right / back, lib.load_view crop):
  L* of the drawing; reference = median filter of L* (non-object pixels set to the object median), size max(9, 6% of the
  longer side); dark = object (eroded 1 px) & L* <= reference - 15; opened with a 3x3 (removes ink lines); components kept when
  bbox width in [1.2%, 12%] of the crop width, height in [2%, 35%] of the crop height, fill >= 0.45, not touching the object
  edge (2 px), and REPEATED: >= 2 other kept components with width and height within +-35% of its own. A component overlapping
  a listed feature box on that panel (intersection >= 30% of its box) is dropped. Each becomes F: kind window, relief recessed,
  name "detected window", box in % of the crop, colour = median of its pixels, around = median of a 3 px ring. At most 120 per
  panel (largest first). Report: rep['win26'] = per panel counts.
  DRY RUN of the detector only (no build, 22:00): UC 0 / cathedral 0 / Mississauga 1 / Robarts 23 / St James 2 new windows.
  UC's and the cathedral's drawn windows all overlap LISTED windows, which feat17 already has but rejects as "flat": their
  contrast in the shading-flattened drawing is below feat17.MIN_CONTRAST (15 dE; UC 35 of 64 features flat). N26_WIN is
  therefore dropped before any build (it cannot reach the builds that need it).
N26_WINC (written 22:01 EST, before any WINC build): feat17.MIN_CONTRAST 15 -> 8 dE (every listed feature whose re-measured
  drawing contrast is >= 8 is painted / recessed as the round-17/20 rules say; nothing else changes)."""
import os
import numpy as np
from scipy import ndimage as ndi
T = 12.0; AB = 10.0; DL = (6.0, 25.0)
def install(mass18, mat19):
    base = mass18._cmp; v4b = mass18.v4b
    def colour(B, bpid, parts, V, T_, W, H, D, rep):
        blk, ids = base(B, bpid, parts, V, T_, W, H, D, rep)
        S, N, _ = v4b.face_samples(B, V, T_, W, H, D); tids, labs = v4b.block_table(); tids = list(tids)
        fam = mat19.families(); kind = lambda bid: mat19.KIND.get(fam.get(bid), "masonry")
        shown = B & (N > 0) & (blk >= 0); used = set(np.unique(blk[B & (blk >= 0)]).tolist()); out = blk.copy(); info = {}
        lab_of = lambda i: labs[tids.index(ids[i])] if ids[i] in tids else None
        k6 = np.zeros((3, 3, 3)); k6[1, 1, 0] = k6[1, 1, 2] = k6[1, 0, 1] = k6[1, 2, 1] = k6[0, 1, 1] = k6[2, 1, 1] = 1
        for b in sorted(used):
            cells = shown & (blk == b)
            if cells.sum() < 50: continue
            Lb = lab_of(b)
            if Lb is None: continue
            L = S[..., 0]; m = float(np.median(L[cells])); kb = kind(ids[b]); row = {"block": ids[b], "median_L": round(m, 1)}
            for tier, sgn in (("dark", -1), ("light", 1)):
                cand = []
                for j, tid in enumerate(tids):
                    if tid not in ids: continue
                    if ids.index(tid) in used or kind(tid) != kb: continue
                    d = labs[j] - Lb; dl = sgn * d[0]
                    if np.hypot(d[1], d[2]) <= AB and DL[0] <= dl <= DL[1]: cand.append((abs(dl - T), tid))
                if not cand: row[tier] = None; continue
                tid = min(cand)[1]; ti = ids.index(tid)
                sel = cells & ((L - m) * sgn >= T)
                comp = ndi.convolve(sel.astype(np.int8), k6.astype(np.int8), mode="constant") >= 2
                sel &= comp; out[sel] = ti; row[tier] = dict(block=tid, cells=int(sel.sum()))
            info[ids[b]] = row
        rep["shade"] = info; print("N26_SHADE", {k: (v.get("dark") or {}).get("cells", 0) for k, v in info.items()}, {k: (v.get("light") or {}).get("cells", 0) for k, v in info.items()}, flush=True)
        return out, ids
    mass18._cmp = colour

def detect(path, listed, lib=None):
    if lib is None: import lib
    from skimage import color as skc
    V = lib.load_view(path); m = V["mask"]; rgb = V["rgb"]; h, w = m.shape
    L = skc.rgb2lab(rgb.astype(float) / 255.0)[..., 0]; Lf = np.where(m, L, np.median(L[m])); sz = max(9, int(0.06 * max(h, w)))
    ref = ndi.median_filter(Lf, size=sz); obj = ndi.binary_erosion(m, iterations=1); edge = ~ndi.binary_erosion(m, iterations=2)
    dark = ndi.binary_opening(obj & (L <= ref - 15), np.ones((3, 3), bool)); lab, n = ndi.label(dark); comps = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if sl is None: continue
        bh, bw = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start; c = lab[sl] == i
        if not (0.012 * w <= bw <= 0.12 * w and 0.02 * h <= bh <= 0.35 * h) or c.mean() < 0.45: continue
        if (edge[sl] & c).any(): continue
        comps.append((sl, bw, bh, i))
    keep = []
    for sl, bw, bh, i in comps:
        sim = sum(1 for s2, w2, h2, j in comps if j != i and abs(w2 - bw) <= 0.35 * bw and abs(h2 - bh) <= 0.35 * bh)
        if sim < 2: continue
        b = [100 * sl[1].start / w, 100 * sl[0].start / h, 100 * sl[1].stop / w, 100 * sl[0].stop / h]
        area = (b[2] - b[0]) * (b[3] - b[1]); hit = False
        for f in listed:
            q = f["box"]; ix = max(0, min(b[2], q[2]) - max(b[0], q[0])) * max(0, min(b[3], q[3]) - max(b[1], q[1]))
            if ix >= 0.3 * area: hit = True; break
        if hit: continue
        c = lab == i; ring = ndi.binary_dilation(c, iterations=3) & ~c & m
        hx = lambda a: "#%02x%02x%02x" % tuple(int(v) for v in np.median(a, 0))
        keep.append((bw * bh, dict(name="detected window", kind="window", relief="recessed", box=[round(x, 2) for x in b], colour=hx(rgb[c]), around=hx(rgb[ring]) if ring.any() else hx(rgb[c]))))
    keep.sort(key=lambda t: -t[0]); return [f for _, f in keep[:120]]
def install_win(mass18):
    sc0 = mass18.score
    def score(name, s, views, a0=None, rho=None, lst=None):
        if lst and (lst.get("materials") or []) and any(f.get("kind") == "window" for f in lst.get("features") or []):
            lst = dict(lst); feats = list(lst.get("features") or []); cnt = {}
            for pan in ("front", "right", "back"):
                if pan not in views: continue
                new = detect(views[pan], [f for f in feats if f.get("panel") == pan], mass18.lib)
                for f in new: f["panel"] = pan
                feats += new; cnt[pan] = len(new)
            lst["features"] = feats; print("N26_WIN", name, cnt, flush=True)
        return sc0(name, s, views, a0, rho, lst)
    mass18.score = score

def install_winc():
    import feat17; feat17.MIN_CONTRAST = 8.0
