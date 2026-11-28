#!/usr/bin/env python3
"""Tier-1 templates on the stencil v2 canvas (template catalog, build order). General geometry rules only: every template
finds its host on the voxel grid (occ) plus the parts list's type / faces / level, never per subject.

Each template is a function T(S_, ctx, part=None) -> {"n": cells_or_items, "lod": str, ...}; ctx carries the Stamper's
face infos and the typical wall top. Soft shapes (S_.soft) are shape refits for mesh cells: write_alias applies them only
where shape_fit left a full block, and they never change ownership / material."""
import numpy as np
import stencil as STC

DIRS = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
OPP = {"east": "west", "west": "east", "north": "south", "south": "north"}

def shift(a, dx=0, dy=0, dz=0):
    """b[x, y, z] = a[x + dx, y + dy, z + dz] (False outside)"""
    out = np.zeros_like(a); W, H, D = a.shape
    xs = slice(max(0, -dx), min(W, W - dx)); ys = slice(max(0, -dy), min(H, H - dy)); zs = slice(max(0, -dz), min(D, D - dz))
    xd = slice(max(0, dx), min(W, W + dx)); yd = slice(max(0, dy), min(H, H + dy)); zd = slice(max(0, dz), min(D, D + dz))
    out[xs, ys, zs] = a[xd, yd, zd]; return out

# ------------------------------------------------------------------ 1. roof skin (refit)
def roof_skin(S_, ctx, part=None):
    """stepped (voxel-staircase) surfaces -> stairs / slabs. A top cell whose side neighbour d is air, whose (d, y-1) neighbour is
    solid and whose (-d, y+1) neighbour is solid sits on a 1:1 slope descending toward d -> stairs facing -d (half bottom).
    A 2:1 slope (next step up two cells in) -> a bottom slab on the outer cell. The same rule upside down (air below, slope
    rising outward) -> stairs half=top on overhang / flared undersides. Only above half the typical wall top (no ground
    mounds), never on owned / already-shaped cells; 1-wide fins and ridges stay full blocks."""
    occ = S_.occ; H = occ.shape[1]
    ymin = int(ctx.get("roof_ymin", 0))
    ymask = np.zeros_like(occ); ymask[:, ymin:, :] = True
    top = occ & ~shift(occ, dy=1) & ymask; bot = occ & ~shift(occ, dy=-1) & ymask
    n = {"stairs": 0, "slab": 0, "under": 0}; taken = set(S_.own) | set(S_.shapes) | set(S_.soft)
    for d, (dx, dz) in DIRS.items():
        side_air = ~shift(occ, dx, 0, dz); back = shift(occ, -dx, 0, -dz)
        st = top & side_air & back & shift(occ, dx, -1, dz) & shift(occ, -dx, 1, -dz)
        sl = top & side_air & back & shift(occ, dx, -1, dz) & ~shift(occ, -dx, 1, -dz) & shift(occ, -2 * dx, 1, -2 * dz) & shift(occ, -dx, 0, -dz)
        un = bot & side_air & back & shift(occ, dx, 1, dz) & shift(occ, -dx, -1, -dz)
        for arr, kind in ((st, "stairs"), (sl, "slab"), (un, "under")):
            for p in map(tuple, np.argwhere(arr)):
                p = tuple(int(c) for c in p)
                if p in taken: continue
                if kind == "slab": sd = {"type": "slab", "align": "bottom", "size": 0.5}
                else: sd = {"type": "stairs", "facing": OPP[d], "half": "top" if kind == "under" else "bottom", "shape": "auto"}
                S_.soft[p] = sd; taken.add(p); n[kind] += 1
    return {"n": sum(n.values()), "lod": "skin", **n}

# ------------------------------------------------------------------ 2. roof.revolve (cone / helm / dome / tapering round mass)
def _roundish(m):
    xs, zs = np.nonzero(m); A = len(xs)
    if A < 9: return None
    w = xs.max() - xs.min() + 1; d = zs.max() - zs.min() + 1
    fill = A / float(w * d)
    if max(w, d) > 1.35 * min(w, d) or not (0.55 <= fill <= 0.93): return None
    return xs.mean() + 0.5, zs.mean() + 0.5

def roof_revolve(S_, ctx, part=None):
    """round horizontal slices (fill 0.55-0.93 of their box, aspect <= 1.35) whose slice above is smaller: the exposed annulus
    (air above) gets per-ring stairs facing the axis (dominant axis of the radial vector; mc_map's corner pass turns the
    diagonals into outer corners), 1-wide annulus -> stairs, the outer cells of a wider annulus -> bottom slabs (flatter
    pitch: domes near the crown, cone eaves). Above half the typical wall top; never owned / shaped cells."""
    from scipy import ndimage
    occ = S_.occ; W, H, D = occ.shape; ymin = int(ctx.get("roof_ymin", 0))
    taken = set(S_.own) | set(S_.shapes) | set(S_.soft); n = {"stairs": 0, "slab": 0, "rings": 0}
    for y in range(max(0, ymin), H - 1):
        sl = occ[:, y, :]
        if not sl.any(): continue
        up = occ[:, y + 1, :]
        lab, k = ndimage.label(sl)
        for i in range(1, k + 1):
            m = lab == i; c = _roundish(m)
            if c is None: continue
            ann = m & ~up
            if not ann.any() or not (up & m).any(): continue          # a flat top (nothing above) is not a ring step
            if ann.sum() > 0.8 * m.sum(): continue                     # almost all exposed: a floor / terrace, not a roof ring
            n["rings"] += 1
            inner = ndimage.binary_dilation(up & m)                    # annulus cells touching the next ring up
            for x, z in zip(*np.nonzero(ann)):
                p = (int(x), y, int(z))
                if p in taken: continue
                dx, dz = x + 0.5 - c[0], z + 0.5 - c[1]
                if inner[x, z]:
                    f = ("west" if dx > 0 else "east") if abs(dx) >= abs(dz) else ("north" if dz > 0 else "south")
                    S_.soft[p] = {"type": "stairs", "facing": f, "half": "bottom", "shape": "auto"}; n["stairs"] += 1
                else:
                    S_.soft[p] = {"type": "slab", "align": "bottom", "size": 0.5}; n["slab"] += 1
                taken.add(p)
    return {"n": n["stairs"] + n["slab"], "lod": "revolve", **n}

REGISTRY = {"roof_revolve": roof_revolve, "roof_skin": roof_skin}
