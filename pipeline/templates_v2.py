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

# ------------------------------------------------------------------ shared: photo_box -> voxel rows / columns
def _union_box(plist):
    mb = [q["photo_box"] for q in plist if isinstance(q.get("photo_box"), (list, tuple)) and len(q["photo_box"]) == 4]
    if not mb: return None
    return min(b[0] for b in mb), min(b[1] for b in mb), max(b[2] for b in mb), max(b[3] for b in mb)

def photo_rows(S_, plist, box):
    """photo_box y-range -> voxel rows (y_lo, y_hi), against the union of all parts' boxes = the subject's height"""
    U = _union_box(plist)
    if not U or not box: return None
    ys = np.nonzero(S_.occ.any(axis=(0, 2)))[0]
    if not len(ys): return None
    H0, H1 = int(ys.min()), int(ys.max()); span = max(1e-3, U[3] - U[1])
    y = lambda f: H0 + (1.0 - (f - U[1]) / span) * (H1 - H0)
    return int(round(y(box[3]))), int(round(y(box[1])))

def photo_cols(S_, plist, box):
    U = _union_box(plist)
    if not U or not box: return None
    xs = np.nonzero(S_.occ.any(axis=(1, 2)))[0]; W0, W1 = int(xs.min()), int(xs.max()); span = max(1e-3, U[2] - U[0])
    x = lambda f: W0 + (f - U[0]) / span * (W1 - W0)
    return int(round(x(box[0]))), int(round(x(box[2])))

# ------------------------------------------------------------------ 17. window_grid (+ pod ring, + vertical strip)
GRID_WORDS = ("ring", "continuous", "band", "ribbon", "grid", "curtain", "glazed", "glazing", "strip")

def _ring_cells(m):
    """boundary cells of a 2-D mask (a 4-neighbour is outside)"""
    p = np.pad(m, 1)
    inner = p[2:, 1:-1] & p[:-2, 1:-1] & p[1:-1, 2:] & p[1:-1, :-2]
    return m & ~inner

def window_grid(S_, ctx, part=None):
    """glazed hosts the detector cannot box (a continuous ring, a ribbon, a strip, a curtain wall). Triggered by vtype
    window_grid, or by an opening part (window / opening.rect) whose notes say ring / continuous / band / ribbon / grid / strip
    and that no detected opening claimed. Branches:
      pod ring (round host rows): band = k rows directly below the widest row of the parent's photo rows (k = the part's photo
        rows, 2..6); per row the outer ring becomes air and the cell behind it glass (set back 1), every 3rd ring cell (by angle)
        stays as a frame mullion.
      strip (notes say strip / vertical, narrow photo box): a 1-2 wide vertical glass strip on the listed face, set back 1.
      flat grid (vtype window_grid on a flat face): glass at n=-1 except mullion columns (every 3) and spandrel rows (every 4).
    Every glass cell is registered as a template window (one feature per facing plane); the connectivity guard applies."""
    plist = ctx["plist"]; byid = {q["id"]: q for q in plist}; claimed = {o["part"] for o in S_.stamped}
    n = {"glass": 0, "bands": 0, "strips": 0, "grids": 0}
    for p in plist:
        txt = ((p.get("notes") or "") + " " + (p.get("where") or "") + " " + p["id"]).lower()
        grid = p.get("vtype") == "window_grid" or p["type"] == "window_grid"
        if not grid and not (p["type"] in ("opening.rect", "opening.lancet") and any(w in txt for w in GRID_WORDS)): continue
        if p["id"] in claimed: continue
        par = byid.get(p.get("parent")) or {}
        prow = photo_rows(S_, plist, p.get("photo_box")); parrow = photo_rows(S_, plist, par.get("photo_box"))
        if ("strip" in txt or "vertical" in txt) and prow:
            n["glass"] += _strip(S_, p, plist, prow); n["strips"] += 1; continue
        rows = parrow or prow
        if rows and _round_rows(S_, rows):
            g = _pod_ring(S_, p, rows, prow)
            if g: n["glass"] += g; n["bands"] += 1; continue
        if grid or rows:
            n["glass"] += _flat_grid(S_, p, prow); n["grids"] += 1
    return {"n": n["glass"], "lod": "grid", **n}

def _round_rows(S_, rows):
    """the widest slice inside the rows is round (fill / aspect test of roof.revolve)"""
    from scipy import ndimage
    best = None
    for y in range(max(0, rows[0]), min(S_.occ.shape[1], rows[1] + 1)):
        lab, k = ndimage.label(S_.occ[:, y, :])
        if not k: continue
        c = np.bincount(lab.ravel()); c[0] = 0; i = int(np.argmax(c))
        if best is None or c[i] > best[0]: best = (c[i], lab == i)
    return best is not None and _roundish(best[1]) is not None

def _pod_ring(S_, p, rows, prow):
    from scipy import ndimage
    occ = S_.occ; lo, hi = max(1, rows[0]), min(occ.shape[1] - 2, rows[1])
    if hi <= lo: return 0
    areas = []
    for y in range(lo, hi + 1):
        lab, k = ndimage.label(occ[:, y, :])
        areas.append(max(np.bincount(lab.ravel())[1:]) if k else 0)
    amax = max(areas); run = [lo + i for i, a in enumerate(areas) if a >= 0.9 * amax]
    top = run[-1]; i = len(run) - 1
    while i > 0 and run[i - 1] == run[i] - 1: i -= 1
    bot = run[i]                                                       # the contiguous widest run ending at the top-most widest row
    k = int(np.clip((prow[1] - prow[0] + 1) if prow else 3, 2, 6))
    if top - bot >= 2: band = list(range(max(bot, top - k), top))       # under the rim (the run's top row stays)
    else: band = [y for y in range(bot - k, bot) if y >= 1]            # a thin rim: the k rows directly below it
    st = STC.Stamp("volume", p["id"], STC.L_OPEN, type="window_grid", lod="pod")
    for y in band:
        lab, kk = ndimage.label(occ[:, y, :])
        if not kk: continue
        big = 1 + int(np.argmax(np.bincount(lab.ravel())[1:])); m = lab == big
        xs, zs = np.nonzero(m)
        if len(xs) < 9: continue
        cx, cz = xs.mean() + 0.5, zs.mean() + 0.5
        ring = _ring_cells(m); inner = _ring_cells(m & ~ring)
        rc = list(zip(*np.nonzero(ring))); ang = sorted(rc, key=lambda q: np.arctan2(q[1] + 0.5 - cz, q[0] + 0.5 - cx))
        for i, (x, z) in enumerate(ang):
            st.cells[(int(x), y, int(z))] = STC.solid(role="frame") if (i % 3 == 0 and len(ang) >= 12) else STC.air()
        for x, z in zip(*np.nonzero(inner)): st.cells[(int(x), y, int(z))] = STC.solid(role="glass")
    if not st.cells: return 0
    r = STC.apply(S_, st)
    if r["rolled_back"]: return 0
    g = [c for c in r["glass"] if any(not S_.occ[c[0] + dx, c[1], c[2] + dz] for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                      if 0 <= c[0] + dx < S_.W and 0 <= c[2] + dz < S_.D)]
    STC.register_glass_by_face(S_, g, p["id"], (p.get("material") or {}).get("hex"), template="window_grid", lod="pod")
    return len(g)

def _strip(S_, p, plist, prow):
    cols = photo_cols(S_, plist, p.get("photo_box"))
    face = (p.get("faces") or ["front"])[0]
    if face not in S_.faces or not cols: return 0
    F = S_.faces[face]; S = F.surf()
    xs = range(cols[0], cols[1] + 1)
    a_of = (lambda x: x) if face == "front" else ((lambda x: F.A - 1 - x) if face == "back" else None)
    if a_of is None: return 0
    acols = sorted({a_of(x) for x in xs if 0 <= a_of(x) < F.A})
    if len(acols) > 2: c = acols[len(acols) // 2]; acols = [c - 1, c] if len(acols) >= 4 else [c]
    st = STC.Stamp("face", p["id"], STC.L_OPEN, face=face, a0=0, b0=0, ref=0, type="window_grid", lod="strip")
    cells = []
    for a in acols:
        for b in range(max(1, prow[0]), min(F.B - 1, prow[1]) + 1):
            r = int(S[a, b])
            if r < 2 or not F.V[a, b, r - 1]: continue
            cells.append((a, b, r))
    if not cells: return 0
    st.ref = {}   # per-cell planes: write world cells through a volume stamp instead
    vs = STC.Stamp("volume", p["id"], STC.L_OPEN, type="window_grid", lod="strip")
    for a, b, r in cells:
        vs.cells[tuple(int(c) for c in F.xyz(a, b, r))] = STC.air()
        vs.cells[tuple(int(c) for c in F.xyz(a, b, r - 1))] = STC.solid(role="glass")
    res = STC.apply(S_, vs)
    if res["rolled_back"]: return 0
    STC.register_glass_by_face(S_, res["glass"], p["id"], (p.get("material") or {}).get("hex"), template="window_grid", lod="strip")
    return len(res["glass"])

def _flat_grid(S_, p, prow, bay=3, storey=4):
    total = 0
    for face in [f for f in (p.get("faces") or ["front"]) if f in S_.faces]:
        F = S_.faces[face]; S = F.surf()
        ys = np.nonzero((S >= 0).any(0))[0]
        if not len(ys): continue
        b0, b1 = (max(1, prow[0]), prow[1]) if prow else (int(ys.min()) + 2, int(ys.max()) - 2)
        ref = int(np.median(S[S >= 0]))
        cols = [a for a in range(F.A) if (S[a, b0:b1 + 1] == ref).mean() > 0.8] if b1 > b0 else []
        if len(cols) < 4: continue
        a_lo, a_hi = cols[0] + 1, cols[-1] - 1                        # corner columns stay solid
        vs = STC.Stamp("volume", p["id"], STC.L_OPEN, type="window_grid", lod="grid")
        for a in range(a_lo, a_hi + 1):
            if a not in cols: continue
            for b in range(b0, b1 + 1):
                if S[a, b] != ref or ref < 2: continue
                q0 = tuple(int(c) for c in F.xyz(a, b, ref)); q1 = tuple(int(c) for c in F.xyz(a, b, ref - 1))
                if (a - a_lo) % bay == 0: vs.cells[q0] = STC.keep(role="frame")
                elif (b - b0) % storey == 0: vs.cells[q0] = STC.keep(role="shadow")
                else: vs.cells[q0] = STC.air(); vs.cells[q1] = STC.solid(role="glass")
        res = STC.apply(S_, vs)
        if res["rolled_back"]: continue
        STC.register_glass_by_face(S_, res["glass"], p["id"], (p.get("material") or {}).get("hex"), template="window_grid", lod="grid")
        total += len(res["glass"])
    return total

# run order: openings-derived (layer 30/40) first, then the soft massing refits (they skip owned / shaped cells)
REGISTRY = {"window_grid": window_grid, "opening_trim": opening_trim, "roof_revolve": roof_revolve, "roof_skin": roof_skin}
