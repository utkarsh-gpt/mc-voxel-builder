"""round 29, fix 1b (N29_MATPATCH): calmer walls by removing accent/trim BLOBS painted onto wall planes.
Switch: v2 is DEFAULT ON since round 30 (owner decision 2026-12-12 after the 13-build comparison); N29_MATPATCH=0 turns it off
(-> palette27 unchanged byte for byte, MHOOK stays None). v1 was removed in round 30 W4.
Rules written here BEFORE any N29_MATPATCH build was scored (pre-registration, round 29 / CHANGELOG.md).

Why (v29/diag29.py on the N29_SHADE cycle, report only): St James' visible steps (score27 'hard', dE > 10) are almost all MATERIAL
boundaries, not ramp steps (ramp steps are 3-10 dE by construction): sandstone|spruce_planks 0.040, sandstone|smooth_stone 0.025,
smooth_stone|spruce_planks 0.018, deepslate_bricks|spruce_planks 0.016 of all pairs. By eye these are brown 'timber porch' and grey
'stone trim' blobs on the sandstone walls: shaded / inked sheet pixels that mat19 assigns to the nearest listed colour. N29_SHADE
(geometry shading of ramp steps) cannot touch them, which is why it changed nothing measurable.

Rule M1 (on palette27's material grid `out`, after mat19's vote/patch steps, before painting; per side view front/right/back/left):
  1. The view's first-hit cells form a 2-D label image of materials (the cells the view shows).
  2. For every material m whose plan role is accent or trim, each 4-connected 2-D patch of m is a BLOB when its binary opening with a
     3x3 square is non-empty (at least 3x3 somewhere: frames, beams, bands, sills and window surrounds are thinner and are kept)
     AND its area >= 9 cells.
  3. A blob is relabelled to the material most common on its 1-cell 2-D border when that material's plan role is wall and it holds
     >= 50% of the labelled border cells (an island in a wall). Otherwise the blob is kept (e.g. a porch face bordered by roof/other).
  4. Only the first-hit cells of the blob change (what the view shows); views are processed in the order front, right, back, left.
Constants: OPEN 3x3, MIN_AREA 9, BORDER_SHARE 0.5. No subject names, no per-building constants.

Pre-registered criteria (5 photo builds; vs BASE29 = the P_calm_two default cycle of this round, score27 numbers):
  C1 St James visible-step rate below 0.148 AND <= the sheet's own rate (0.116).
  C2 visible-step rate <= the sheet's own rate on >= 4 of 5 photo builds.
  C3 BI lower than BASE29 on >= 4 of 5 photo builds.
  C4 outline, dims and block counts identical; valid19 colour not lower than BASE29 by more than 0.05 on any photo build (reported;
     the colour guard is known to disagree with the eye).
  C5 by eye (renders/overview29_matpatch.png, crop_st_james_matpatch.png): walls calmer on St James, no lost features (porch,
     window surrounds, bands) on the other 4 or on the small set.
  Default-on only if C1 or (C2 and C3), and C5 hold, and C4 shows no clear regression; else it stays opt-in.

AMENDMENT v2 (10:51 EST, AFTER v1 = cycle MATP29 was scored and inspected; v1 stays reported as tried). v1 by eye: St James walls
clearly calmer, but the tavern lost gable timber framing and the pagoda's grey stone base turned to the red wall material.
Both lost regions are NOT islands: they touch empty space (the gable edge, the base platform's overhang). v2 = N29_MATPATCH=2:
  M1.3 v2: a blob is relabelled only when it is ENCLOSED: empty (air) cells on its 1-cell 2-D border count as border cells, and the
  wall material must hold >= ENCLOSED_SHARE = 0.75 of ALL border cells inside the image. Everything else in M1 unchanged.
  Same criteria C1-C5, vs BASE29.
"""
import numpy as np
from scipy import ndimage

OPEN = np.ones((3, 3), bool); MIN_AREA = 9; BORDER_SHARE = 0.5; ENCLOSED_SHARE = 0.75
import os
V2 = os.environ.get("N29_MATPATCH", "2").strip() == "2"                 # round 30: v2 is the default (owner 2026-12-12)
if os.environ.get("N29_MATPATCH", "2").strip() not in ("0", "2"): raise SystemExit("N29_MATPATCH: only =2 exists (v1 rejected in round 29, removed in round 30 W4)")
VIEWS = (("front", 2, True), ("right", 0, True), ("back", 2, False), ("left", 0, False))
REP = {}

def _first(B, ax, rev):
    """index along ax of the first solid cell seen from that side, -1 where the ray is empty"""
    b = np.flip(B, ax) if rev else B; any_ = b.any(ax); k = b.argmax(ax)
    if rev: k = B.shape[ax] - 1 - k
    return np.where(any_, k, -1)

def mhook(B, out, K, p):
    roles = p.get("roles") or []
    cand = [m for m in range(min(K, len(roles))) if roles[m] in ("accent", "trim")]
    walls = {m for m in range(min(K, len(roles))) if roles[m] == "wall"}
    n_cells = 0; n_blobs = 0
    if not cand or not walls: REP.update(cells=0, blobs=0); return out
    out = out.copy()
    for name, ax, rev in VIEWS:
        k = _first(B, ax, rev)                                          # shape: B.shape without ax
        if ax == 2: X, Y = np.meshgrid(np.arange(B.shape[0]), np.arange(B.shape[1]), indexing="ij"); idx = lambda m: (X[m], Y[m], k[m])
        else: Y, Z = np.meshgrid(np.arange(B.shape[1]), np.arange(B.shape[2]), indexing="ij"); idx = lambda m: (k[m], Y[m], Z[m])
        hit = k >= 0; L2 = np.full(k.shape, -1, int); L2[hit] = out[idx(hit)]
        for m in cand:
            lb, n = ndimage.label(L2 == m)
            for c in range(1, n + 1):
                comp = lb == c
                if comp.sum() < MIN_AREA or not ndimage.binary_opening(comp, OPEN).any(): continue
                ring = ndimage.binary_dilation(comp) & ~comp; nb0 = L2[ring]; nb = nb0[(nb0 >= 0) & (nb0 < K) & (nb0 != m)]
                if not len(nb): continue
                v, cnt = np.unique(nb, return_counts=True); top = int(v[cnt.argmax()])
                ok = cnt.max() >= (ENCLOSED_SHARE * len(nb0[nb0 != m]) if V2 else BORDER_SHARE * len(nb))     # v2: air on the border counts against
                if top in walls and ok:
                    out[idx(comp)] = top; L2[comp] = top; n_cells += int(comp.sum()); n_blobs += 1
    REP.update(cells=n_cells, blobs=n_blobs); print(f"n29 matpatch: {n_blobs} blobs, {n_cells} shown cells relabelled", flush=True)
    return out

def install(p27):
    p27.MHOOK = mhook; print("n29 matpatch: accent/trim blob cleanup ON", flush=True)
