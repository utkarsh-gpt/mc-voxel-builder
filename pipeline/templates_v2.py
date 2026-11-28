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

def column_top(occ):
    """True on the highest solid cell of every (x, z) column"""
    H = occ.shape[1]; has = occ.any(1); ytop = H - 1 - np.argmax(occ[:, ::-1, :], 1)
    out = np.zeros_like(occ); xs, zs = np.nonzero(has); out[xs, ytop[xs, zs], zs] = True; return out
def column_bottom(occ):
    """True on the lowest solid cell of every (x, z) column above y = 0 (an overhang's underside)"""
    has = occ.any(1); yb = np.argmax(occ, 1)
    out = np.zeros_like(occ); xs, zs = np.nonzero(has & (yb > 0)); out[xs, yb[xs, zs], zs] = True; return out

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
    top = occ & column_top(occ) & ymask; bot = occ & column_bottom(occ) & ymask   # open to the sky / to the ground only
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
    taken = set(S_.own) | set(S_.shapes) | set(S_.soft); n = {"stairs": 0, "slab": 0, "rings": 0}; ctop = column_top(occ)
    for y in range(max(0, ymin), H - 1):
        sl = occ[:, y, :]
        if not sl.any(): continue
        up = occ[:, y + 1, :]
        lab, k = ndimage.label(sl)
        for i in range(1, k + 1):
            m = lab == i; c = _roundish(m)
            if c is None: continue
            ann = m & ~up & ctop[:, y, :]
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

# ------------------------------------------------------------------ 6/7/8. window.rect / window.arch / door (refits of the stamped openings)
WINDOW_T = ("opening.rect", "opening.lancet", "belfry_opening", "niche")
DOOR_T = ("door", "portal")

def opening_trim(S_, ctx, part=None):
    """trim around every opening the legacy stencils stamped (S_.stamped), on the stencil v2 canvas:
    window.rect / window.arch: a sill (top slab at b0-1, n=+1, role trim; one wider each side when w >= 3, only where the wall
    below is solid and the cell is air) and a lintel row (b0+h, n=0, role trim) over flat heads; arched heads (rows narrower
    than the widest row) get head stairs half=top on the jamb cells at n=0, facing away from the opening axis.
    door / portal: a lintel row over flat heads. Niches and belfries get no sill (no glass)."""
    n = {"sill": 0, "lintel": 0, "head": 0, "openings": 0}
    for o in S_.stamped:
        t = o["type"]
        if t not in WINDOW_T + DOOR_T or not o["rows"]: continue
        F = S_.faces[o["face"]]; ref = o["ref"]; rc = o.get("refcol")
        rf = (lambda a: rc.get(a, ref)) if rc else (lambda a: ref)
        rows = o["rows"]; js = sorted(rows); wmax = max(len(rows[j]) for j in js); jtop = js[-1]
        st = STC.Stamp("face", o["part"], STC.L_TRIM, face=o["face"], a0=o["a0"], b0=o["b0"], ref=rf, type="trim:" + t)
        if t in WINDOW_T and t not in ("niche", "belfry_opening") and o["w"] >= 2 and js[0] == 0:
            lo, hi = (-1, o["w"]) if o["w"] >= 3 else (0, o["w"] - 1)
            for i in range(lo, hi + 1):
                a, b = o["a0"] + i, o["b0"] - 1
                if not (0 <= a < F.A and 0 <= b < F.B): continue
                r = rf(a); 
                if r is None or not (0 <= r + 1 < F.N) or not F.V[a, b, r] or F.V[a, b, r + 1]: continue
                st.put(i, -1, 1, STC.solid("slab", role="trim", half="top")); n["sill"] += 1
        flat = len(rows[jtop]) == wmax
        if flat:
            for i in range(o["w"]):
                a, b = o["a0"] + i, o["b0"] + jtop + 1
                if 0 <= a < F.A and 0 <= b < F.B and rf(a) is not None and F.V[a, b, rf(a)]:
                    st.put(i, jtop + 1, 0, STC.keep(role="trim")); n["lintel"] += 1
        else:
            for j in js:
                cols = rows[j]
                if len(cols) >= wmax: continue
                for i, rel in ((cols[0] - 1, "left"), (cols[-1] + 1, "right")):
                    a, b = o["a0"] + i, o["b0"] + j
                    if not (0 <= a < F.A and 0 <= b < F.B) or rf(a) is None or not F.V[a, b, rf(a)]: continue
                    if b + 1 < F.B and not F.V[a, b + 1, rf(a)]: continue   # needs the wall above it
                    st.put(i, j, 0, STC.solid("stairs", role="frame", facing=rel, half="top", sshape="straight")); n["head"] += 1
        if st.cells:
            r = STC.apply(S_, st, guard=False)
            if r["written"]: n["openings"] += 1
    return {"n": n["sill"] + n["lintel"] + n["head"], "lod": "trim", **n}

REGISTRY = {"roof_revolve": roof_revolve, "roof_skin": roof_skin, "opening_trim": opening_trim}
