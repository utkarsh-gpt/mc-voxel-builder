"""round 19: depth relief that is calibrated ACROSS views (replaces lib.depth_carve when installed).

The old carve fits each drawing's depth map to the hull's own first-hit depth. A hull of two near-rectangular outlines is a
box: its first hit is constant, the fit has no slope, and nothing is carved (Robarts: 0% removed, all views "negative slope").

Here each elevation's Depth-Anything map n (normalised to 0..1 inside the outline, 1 = nearest) gives a surface
    depth behind the object's front-most plane = A * (1 - n)
with ONE unknown per view, the relief amplitude A. A is the value for which the carved solid, seen from the perpendicular
drawings, best matches THEIR depth maps (Pearson correlation between its first-hit depth and their n), searched on a fixed
grid at block resolution. A is the FIRST peak of that curve (the smallest relief the other drawings confirm) and it must beat
the uncarved hull by GAIN_MIN; a curve that only rises to the end of the grid has no measurable relief and nothing is carved.
Constants are general and fixed before any build was looked at: GRID 0..0.75 of the ray length in 12 steps, GAIN_MIN 0.05,
margin 1 block, the deepest cell of a ray always stays."""
import numpy as np
from skimage.transform import resize
GRID = [k / 16 for k in range(13)]      # relief amplitude candidates, as a share of the object's extent along the ray
GAIN_MIN = 0.05                         # correlation gain over the uncarved hull that a view's carve needs
MARGIN = 1.0                            # blocks kept in front of the predicted surface
LOSS_MAX = 0.02                         # a view's carve may uncover at most this share of any other outline (side views and plan)
SYM_MIN = 0.85                          # front outline vs its mirror image (IoU): from here the object counts as left-right symmetric
PLATEAU = 0.03                          # agreement this close to the peak's counts as the peak (the smallest such relief is taken)
LEVELS = 6                              # at most this many flat depths per drawing
STEP_MIN = 0.08                         # depths closer than this share of the drawing's depth range are one step
STEPPED = True
PERP = {"front": ("right", "left"), "back": ("right", "left"), "right": ("front", "back"), "left": ("front", "back")}
def to_ray(occ, v):
    """world [x, y, z] -> (row from top, column as drawn, ray) with the viewer at the high ray index"""
    if v == "front": return occ.transpose(1, 0, 2)[::-1]
    if v == "back":  return occ.transpose(1, 0, 2)[::-1, ::-1, ::-1]
    if v == "right": return occ.transpose(1, 2, 0)[::-1, ::-1]
    return occ.transpose(1, 2, 0)[::-1, :, ::-1]
def to_world(A, v):
    if v == "front": return A[::-1].transpose(1, 0, 2)
    if v == "back":  return A[::-1, ::-1, ::-1].transpose(1, 0, 2)
    if v == "right": return A[::-1, ::-1].transpose(2, 0, 1)
    return A[::-1, :, ::-1].transpose(2, 0, 1)
def first_hit(A):
    n = A.shape[2]; return np.where(A, np.arange(n), -1).max(2), A.any(2)
def steps(nn, mk, ppb):
    """a smooth depth map -> flat steps (round 19c): its values are clustered into at most LEVELS depths, centres closer
    than STEP_MIN are one depth, every pixel takes its nearest depth, and patches thinner than a block take their
    neighbour's. Carved as it is, the smooth map gave slanted, ragged walls."""
    from scipy import ndimage
    v = nn[mk]; c = np.quantile(v, np.linspace(0.05, 0.95, LEVELS))
    for _ in range(25):
        lab = np.abs(v[:, None] - c[None, :]).argmin(1); c = np.array([v[lab == i].mean() if (lab == i).any() else c[i] for i in range(len(c))])
    c = np.sort(c); g = [[c[0]]]
    for q in c[1:]: g[-1].append(q) if q - np.mean(g[-1]) < STEP_MIN else g.append([q])
    c = np.array([np.mean(q) for q in g]); L = np.abs(nn[..., None] - c[None, None, :]).argmin(2); k = max(3, int(round(ppb)) | 1)
    vote = np.stack([ndimage.uniform_filter(((L == i) & mk).astype(float), k) for i in range(len(c))]); L = vote.argmax(0)       # majority in a block-sized window
    keep = np.zeros_like(mk)
    for i in range(len(c)): keep |= ndimage.binary_opening((L == i) & mk, np.ones((k, k), bool))
    if keep.any(): ii = ndimage.distance_transform_edt(~keep, return_distances=False, return_indices=True); L = L[ii[0], ii[1]]
    return c[L]
def carve(A, nn, amp, mg, m=None):
    """remove what stands in front of the surface. Each ROW is anchored by itself (round 19c): the nearest depth in a row
    (0.95 quantile of the drawing's depth there) stands at that row's front-most hull cell, which the perpendicular
    outline fixes, and the rest of the row lies amp * (difference in depth) behind it. The deepest cell of every ray stays."""
    n = A.shape[2]; idx = np.arange(n); first, hit = first_hit(A); last = np.where(A, idx, n).min(2); ok = hit if m is None else hit & m
    rowtop = np.where(hit, first, -1).max(1).astype(float); nrow = np.array([np.quantile(nn[r][ok[r]], 0.95) if ok[r].any() else 1.0 for r in range(A.shape[0])])
    lim = np.clip(rowtop[:, None] - amp * (nrow[:, None] - nn) + mg, last, first); return A & ~(idx[None, None, :] > lim[..., None])
def lost(before, after):
    """largest share of an outline (seen along x, y or z) that a carve uncovers"""
    return max(1 - after.any(ax).sum() / max(before.any(ax).sum(), 1) for ax in (0, 1, 2))
def depth_carve(lib):
    def fn(occ, V, W, H, D, R, flips=None, **kw):
        views = [v for v in ("front", "right", "back", "left") if v in V]; rep = {}; N = {}
        if "top" in V and V["top"]["holes"].any():                   # open to the sky in the plan = a courtyard: cut to the ground
            T = lib.rs(V["top"]["holes"], (D * R, W * R), 0.5); T = (T, T[::-1], T[:, ::-1], T[::-1, ::-1])[(flips or {}).get("top_orient", 0)]
            cut = np.broadcast_to(T.T[:, None, :], occ.shape); rep["courtyards"] = int((occ & cut).sum()); occ = occ & ~cut
        ob = occ.reshape(W, R, H, R, D, R).mean((1, 3, 5)) >= 0.5          # block resolution for the calibration
        for v in views:
            dv = lib.depth(V[v]["path"]); b = V[v]["box"]; dv = dv[b[0]:b[1], b[2]:b[3]]; mk = V[v]["mask"]
            if (flips or {}).get(f"{v}_flipped"): dv = dv[:, ::-1]; mk = mk[:, ::-1]
            lo, hi = np.percentile(dv[mk], [2, 98]); nn = np.clip((dv - lo) / max(hi - lo, 1e-9), 0, 1)
            N[v] = (steps(nn, mk, mk.shape[0] / H) if STEPPED else nn, mk)
        if "left" not in N and "right" in N and "front" in V:        # a symmetric front: the right drawing mirrored is the left one
            fm = V["front"]["mask"]; sym = float((fm & fm[:, ::-1]).sum() / max((fm | fm[:, ::-1]).sum(), 1))
            if sym >= SYM_MIN: N["left"] = (N["right"][0][:, ::-1], N["right"][1][:, ::-1]); views.append("left"); rep["left_from_right"] = round(sym, 3)
        def nmap(v, shape): return resize(N[v][0], shape, order=0 if STEPPED else 1), resize(N[v][1].astype(float), shape, order=1) >= 0.5
        def agree(solid, p):
            """how well the solid's first-hit depth, seen from view p, follows p's depth map"""
            f, hit = first_hit(to_ray(solid, p)); nn, mk = nmap(p, f.shape); m = hit & mk
            if m.sum() < 30 or f[m].std() < 1e-6 or nn[m].std() < 1e-6: return 0.0
            return float(np.corrcoef(f[m].astype(float), nn[m])[0, 1])
        out = occ.copy()
        for v in views:
            ps = [p for p in PERP[v] if p in N]
            if not ps: rep[v] = {"skipped": "no perpendicular drawing"}; continue
            Ab = to_ray(ob, v); nb, mb = nmap(v, Ab.shape[:2]); L = Ab.shape[2]; sc = []
            for g in GRID: sc.append(float(np.mean([agree(to_world(carve(Ab, nb, g * L, MARGIN, mb), v), p) for p in ps])))
            k = next((i for i in range(1, len(sc) - 1) if sc[i] >= sc[i - 1] and sc[i] > sc[i + 1] and sc[i] - sc[0] >= GAIN_MIN), 0)   # first confirmed peak
            if k: k = next(i for i in range(1, k + 1) if sc[i] >= sc[k] - PLATEAU)          # on a flat top: the least relief that agrees as well
            k0 = k
            while k and lost(ob, to_world(carve(Ab, nb, GRID[k] * L, MARGIN, mb), v)) > LOSS_MAX: k -= 1     # never deeper than the other outlines allow
            gain = sc[k] - sc[0]; rep[v] = {"relief_share": GRID[k], "relief_blocks": round(GRID[k] * L, 1), "agree": round(sc[k], 3), "agree_hull": round(sc[0], 3), "curve": [round(q, 2) for q in sc]}
            if k0 != k: rep[v]["bounded_from"] = GRID[k0]
            if k == 0: rep[v]["skipped"] = "no peak inside the grid with the gain needed"; continue
            A = to_ray(occ, v); nn, mm = nmap(v, A.shape[:2]); cut = to_world(A & ~carve(A, nn, GRID[k] * L * R, MARGIN * R, mm), v)
            rep[v]["removed"] = int((out & cut).sum()); out &= ~cut
        fn.last = rep; return np.ascontiguousarray(out), rep
    return fn
