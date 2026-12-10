"""round 29, fix 1 (N29_SHADE): geometry-driven shading for palette27's ramp steps (calmer walls).
Switch: N29_SHADE=1 turns it on (default OFF while testing). Off -> palette27.paint is unchanged byte for byte (ZHOOK stays None).
Rules written here BEFORE any N29_SHADE build was scored (pre-registration, round 29 / CHANGELOG.md).

Why: palette27 Stage 2 (P2) picks each cell's ramp step from the percentile rank of its OWN drawn lightness within (group, facing),
so every ink line, hatch and brush mark of the sheet becomes a step change (St James visible-step rate 0.148 vs the sheet's 0.116).

Rule S1 (replaces P2's z, per group g, per cell; P3 thresholds, P4 smoothing and P5 salt are unchanged):
  z = 0.5 + facing + eave + base + upper + height + edge + W_SHEET x (zl - 0.5), clipped to [0, 1]
  facing  F = palette27._facing (0 front +z, 1 right +x, 2 back -z, 3 left -x, 4 top +y, 5 hidden):
          top +0.20; back and left -0.05 (light from the front/right); front, right, hidden 0.
  eave    side-facing cell (F 0-3) whose outward air neighbour has a solid cell 1..EAVE_H=6 rows above it: -0.40 (under an
          eave, overhang, porch roof or balcony).
  base    cell within BASE_H=2 rows of the lowest solid cell of its own (x, z) column (y - ylow < 2): -0.30 (grime at the foot).
  upper   side-facing cell with no solid cell directly above it (top course of a wall, parapet, sill top): +0.25.
  height  palette27's term, -H_TERM x (1 - y/(H-1)) (unchanged, -0.10 at the bottom).
  edge    palette27's term, clip(-EDGE_K x (n26 - 17), +-0.15) (unchanged: convex edges/corners lighter, reveals darker).
  zl      LOW-FREQUENCY sheet lightness only: the drawn L* of the group's cells (palette27's Lg, nearest-filled), blurred by a
          normalised Gaussian with SIGMA = 3 blocks inside the group's own cells, then percentile-ranked within (group, facing)
          exactly as P2 ranks the raw value. W_SHEET = 0.30 (so the sheet moves z by at most +-0.15, the eave/base terms dominate).
  Texture variety stays P5's clumped salt (unchanged).
No subject names, no per-building constants. Constants are the ones above; any change after a scored build is reported as an amendment.

Pre-registered criteria (5 photo builds; vs the P_calm_two default cycle of the same round, score27 numbers):
  C1 St James visible-step rate (score27 'hard') goes below 0.148 AND to <= the sheet's own rate (0.116).
  C2 visible-step rate <= the sheet's own rate on >= 4 of 5 photo builds.
  C3 BI lower than the default on >= 4 of 5 photo builds.
  C4 guards: outline identical (paint never changes geometry); dims and block counts identical; valid19 colour not lower than the
     default by more than 0.05 on any photo build (reported; the colour guard is known to disagree with the eye).
  C5 by eye (renders/overview29_shade.png, crop_st_james): walls calmer on St James, no new patches on the other 4 and on the small
     set (castle, tavern, pagoda, onion church, Santorini; fox/bus/panda have < 2 materials and are untouched by palette27).
  Default-on only if C1, C2, C5 hold and C3/C4 do not show a clear regression; else it stays opt-in and the CHANGELOG says why.
"""
import numpy as np
from scipy import ndimage

W_FACE = {4: 0.20, 2: -0.05, 3: -0.05}
EAVE = -0.40; EAVE_H = 6; BASE = -0.30; BASE_H = 2; UPPER = 0.25; SIGMA = 3.0; W_SHEET = 0.30
NORMAL = {0: (0, 0, 1), 1: (1, 0, 0), 2: (0, 0, -1), 3: (-1, 0, 0)}
_G = {}

def _geo(B, F):
    """group-independent geometry term per cell (cached per model grid)"""
    key = (B.shape, int(B.sum()), int(F.sum()))
    if _G.get("key") == key: return _G["geo"]
    W, H, D = B.shape; geo = np.zeros(B.shape)
    for f, v in W_FACE.items(): geo[F == f] += v
    # cover[x,y,z]: a solid cell exists 1..EAVE_H rows above (x,y,z)
    cover = np.zeros(B.shape, bool)
    for k in range(1, EAVE_H + 1): cover[:, :H - k, :] |= B[:, k:, :]
    for f, (dx, dy, dz) in NORMAL.items():
        m = F == f
        if not m.any(): continue
        sh = np.zeros(B.shape, bool)                                   # cover of the outward neighbour, moved back onto the cell
        xs = slice(max(0, -dx), W - max(0, dx)); xd = slice(max(0, dx), W - max(0, -dx))
        zs = slice(max(0, -dz), D - max(0, dz)); zd = slice(max(0, dz), D - max(0, -dz))
        sh[xs, :, zs] = cover[xd, :, zd]
        geo[m & sh] += EAVE
    ylow = np.where(B.any(1), B.argmax(1), H)                          # (W, D) lowest solid row per column
    y = np.arange(H)[None, :, None]
    geo[B & ((y - ylow[:, None, :]) < BASE_H)] += BASE
    above = np.zeros(B.shape, bool); above[:, :H - 1, :] = B[:, 1:, :]
    geo[B & (F < 4) & ~above] += UPPER
    _G.update(key=key, geo=geo); return geo

def zhook(B, G, F, Lg, extra, z):
    """S1: new z for group mask G (replaces palette27 P2's z)"""
    g = G.astype(float); v = np.where(G & np.isfinite(Lg), Lg, 0.0)
    num = ndimage.gaussian_filter(v, SIGMA, mode="constant"); den = ndimage.gaussian_filter(np.where(G & np.isfinite(Lg), 1.0, 0.0), SIGMA, mode="constant")
    Lb = np.where(den > 1e-6, num / np.maximum(den, 1e-6), np.nan)
    zl = np.full(B.shape, 0.5)
    for f in range(6):
        m = G & (F == f) & np.isfinite(Lb)
        if m.sum() > 1:
            r = np.argsort(np.argsort(Lb[m], kind="stable"), kind="stable"); zl[m] = r / (m.sum() - 1)
    out = 0.5 + _geo(B, F) + extra + W_SHEET * (zl - 0.5)
    return np.where(G, np.clip(out, 0, 1), z)

def install(p27):
    p27.ZHOOK = zhook; print("n29 shade: geometry-driven shading ON", flush=True)
