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
# install (N26_SHADE) removed in round 30 W4 (dropped in round 26)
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
# install_win (N26_WIN) removed in round 30 W4 (dropped in round 26)
def install_winc():
    import feat17; feat17.MIN_CONTRAST = 8.0
