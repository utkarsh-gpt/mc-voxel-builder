#!/usr/bin/env python3
"""Tier-1 templates on the stencil v2 canvas (template catalog, build order). General geometry rules only: every template
finds its host on the voxel grid (occ) plus the parts list's type / faces / level, never per subject.

Each template is a function T(S_, ctx, part=None) -> {"n": cells_or_items, "lod": str, ...}; ctx carries the Stamper's
face infos and the typical wall top. Soft shapes (S_.soft) are shape refits for mesh cells: write_alias applies them only
where shape_fit left a full block, and they never change ownership / material."""
import os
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
def _roundish(m, strict=False):
    """centroid of a round-ish 2-D mask (fill 0.55-0.93 of its box, aspect <= 1.35; strict = Opus 0.4: fill 0.70-0.86,
    |w - d| <= 1, w >= 5), else None"""
    xs, zs = np.nonzero(m); A = len(xs)
    if A < 9: return None
    w = xs.max() - xs.min() + 1; d = zs.max() - zs.min() + 1
    fill = A / float(w * d)
    if strict and (abs(w - d) > 1 or w < 5 or not (0.70 <= fill <= 0.86)): return None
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
        k0 = len(S_.feats); _window_grid_part(S_, p, plist, byid, claimed, n)
        g = [c for f in S_.feats[k0:] if f.get("template") == "window_grid" for c in f["glass_cells"]]
        if g:   # template windows are part-checked like stamped openings (the panes must survive to the final blocks)
            S_.checks.append({"part": p["id"], "type": "window_grid", "face": "all", "cut": [tuple(c) for c in g], "add": [],
                              "lod": S_.feats[-1].get("lod", "grid")})
    return {"n": n["glass"], "lod": "grid", **n}

def _window_grid_part(S_, p, plist, byid, claimed, n):
    """one window_grid candidate part (band / strip / flat grid); returns nothing, counts into n"""
    txt = ((p.get("notes") or "") + " " + (p.get("where") or "") + " " + p["id"]).lower()
    grid = p.get("vtype") == "window_grid" or p["type"] == "window_grid"
    if not grid and not (p["type"] in ("opening.rect", "opening.lancet") and any(w in txt for w in GRID_WORDS)): return
    if p["id"] in claimed: return
    par = byid.get(p.get("parent")) or {}
    prow = photo_rows(S_, plist, p.get("photo_box")); parrow = photo_rows(S_, plist, par.get("photo_box"))
    if ("strip" in txt or "vertical" in txt) and prow:
        n["glass"] += _strip(S_, p, plist, prow); n["strips"] += 1; return
    rows = parrow or prow
    if rows and _round_rows(S_, rows):
        g = _pod_ring(S_, p, rows, prow)
        if g: n["glass"] += g; n["bands"] += 1; return
    if grid or rows:
        n["glass"] += _flat_grid(S_, p, prow); n["grids"] += 1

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

# ------------------------------------------------------------------ caps (apex-down stacks of round slices): domes, cones, spires, masts
def caps(S_, ymin=0, min_h=3):
    """every local apex (a column-top cell no 8-neighbour column rises above) above ymin, descended while its slice component
    stays round (or tiny) and grows by <= 2.5x per row: {apex, base_y, R, cx, cz, h}. Sorted by R desc."""
    from scipy import ndimage
    occ = S_.occ; H = occ.shape[1]; has = occ.any(1); ytop = np.where(has, H - 1 - np.argmax(occ[:, ::-1, :], 1), -1)
    mx = ndimage.maximum_filter(ytop, size=3, mode="constant", cval=-1)
    out, seen, LC = [], set(), {}
    def L(yy):
        if yy not in LC:
            lab, _ = ndimage.label(occ[:, yy, :]); LC[yy] = (lab, np.bincount(lab.ravel()))
        return LC[yy]
    for x, z in zip(*np.nonzero((ytop == mx) & (ytop >= max(ymin, 1)))):
        y = int(ytop[x, z])
        if (x, z) in seen: continue
        lab, cnt = L(y); a0 = cnt[lab[x, z]]
        if a0 > 9:                                                       # a flat top / ridge is not an apex: it must narrow upward
            if y < 3: continue
            lb3, cn3 = L(y - 3)
            if not lb3[x, z] or a0 > 0.6 * cn3[lb3[x, z]]: continue
        prev = 0; base = y; c = (x + 0.5, z + 0.5); area = 0; flat = 0; ctop = None
        for yy in range(y, -1, -1):
            lab, cnt = L(yy)
            if not lab[x, z]: break
            a = int(cnt[lab[x, z]])
            if prev and a > 2.5 * prev + 12: break
            if a >= 16: rr = _roundish(lab == lab[x, z])
            else: xs_, zs_ = np.nonzero(lab == lab[x, z]); rr = (xs_.mean() + 0.5, zs_.mean() + 0.5)   # small rows: no shape test
            if rr is None: break
            flat = flat + 1 if (prev and a <= 1.05 * prev and a >= 16) else 0   # thin masts are not drums
            if flat >= 3: break                                          # a vertical drum / shaft below the cap
            if ctop is None: ctop = rr
            prev, base, c, area = a, yy, rr, a
        if flat >= 3: base += 2
        h = y - base + 1
        if h < min_h: continue
        R = float(np.sqrt(area / np.pi))
        for xx in range(int(c[0] - R) - 1, int(c[0] + R) + 2):
            for zz in range(int(c[1] - R) - 1, int(c[1] + R) + 2): seen.add((xx, zz))
        ax_, az_ = (int(ctop[0]), int(ctop[1])) if ctop is not None else (int(x), int(z))
        if not occ[ax_, y, az_]: ax_, az_ = int(x), int(z)
        out.append({"apex": (ax_, y, az_), "base_y": base, "R": R, "cx": c[0], "cz": c[1], "h": h})
    return sorted(out, key=lambda d: -d["R"])

# ------------------------------------------------------------------ 13. dome (ribs + crown slot; the ring stairs come from roof.revolve)
def dome(S_, ctx, part=None):
    """for every dome part: the largest caps with R >= 2 and h <= 1.8 R (a dome, not a spire) get meridian ribs on their
    sky-exposed surface (8 meridians, 12 when R >= 8; role trim, owned by the dome part) when R >= 4, and a finial slot at
    apex + 1 (template 12). The profile itself stays the mesh's; roof.revolve puts the ring stairs on it."""
    domes = [p for p in ctx["plist"] if p.get("vtype") == "dome" or p["type"] == "dome"]
    if not domes: return {"n": 0, "resolvable": []}
    cs = [c for c in caps(S_, ctx.get("roof_ymin", 0)) if c["R"] >= 2 and c["h"] <= 1.8 * c["R"] + 1]
    n = {"ribs": 0, "domes": 0}; ctop = column_top(S_.occ); hit = set()
    for p, c in zip(sorted(domes, key=lambda q: -q.get("count", 1)) * 4, cs[:sum(q.get("count", 1) for q in domes)]):
        S_.finial_slots.append({"at": (c["apex"][0], c["apex"][1] + 1, c["apex"][2]), "R": c["R"], "part": p["id"]})
        n["domes"] += 1; hit.add(p["id"])
        if c["R"] < 4: continue
        k = 12 if c["R"] >= 8 else 8
        st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="dome", lod=f"ribs{k}")
        R = int(np.ceil(c["R"])) + 1
        for x in range(int(c["cx"]) - R, int(c["cx"]) + R + 1):
            for z in range(int(c["cz"]) - R, int(c["cz"]) + R + 1):
                if not (0 <= x < S_.W and 0 <= z < S_.D): continue
                ys = np.nonzero(ctop[x, c["base_y"]:c["apex"][1] + 1, z])[0]
                if not len(ys): continue
                y = c["base_y"] + int(ys[0]); dx, dz = x + 0.5 - c["cx"], z + 0.5 - c["cz"]; r = np.hypot(dx, dz)
                if r < 1.0: continue
                ang = np.arctan2(dz, dx) * k / (2 * np.pi); off = abs(ang - round(ang)) * 2 * np.pi * r / k   # arc distance to a meridian
                if off < 0.5: st.cells[(x, y, z)] = STC.keep(role="trim")
        r_ = STC.apply(S_, st, guard=False); n["ribs"] += r_["written"]
    return {"n": n["ribs"] + n["domes"], "lod": "dome", "hit": sorted(hit), "resolvable": sorted(hit), **n}

# ------------------------------------------------------------------ 12. finial (rod / cross on slots and apexes; mast banding)
def finial(S_, ctx, part=None):
    """finial parts (vtype finial / pinnacle key, or a spire part): a 1x1 rod (wall shape, role accent) of h = 2 (R < 4) or
    3 on every finial slot (domes) or, when there are no slots, on the apex of the tallest caps (count of the part); a cross
    when the notes say cross (arms at 2h/3 along x). A spire part whose cap is a thin mast (R <= 2.5, h >= 12) gets bands:
    every 4th row of the mast recoloured (role trim). Rods only stand on solid cells and stay inside the grid."""
    fins = [p for p in ctx["plist"] if p.get("vtype") == "finial" or p["type"] == "pinnacle"]
    spires = [p for p in ctx["plist"] if p.get("vtype") == "spire" or p["type"] == "spire"]
    if not fins and not spires: return {"n": 0, "resolvable": []}
    n = {"rods": 0, "bands": 0}; cs = caps(S_, ctx.get("roof_ymin", 0))
    for p in spires:
        for c in [c for c in cs if c["R"] <= 2.5 and c["h"] >= 12][:max(1, p.get("count", 1))]:
            st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="finial", lod="mast_bands")
            x, y0, z = c["apex"]
            for y in range(c["base_y"], y0 + 1):
                if (y - c["base_y"]) % 4 == 3:
                    for dx in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            q = (x + dx, y, z + dz)
                            if 0 <= q[0] < S_.W and 0 <= q[2] < S_.D and S_.occ[q]: st.cells[q] = STC.keep(role="trim")
            n["bands"] += STC.apply(S_, st, guard=False)["written"]
    used = set(); hit = set(p["id"] for p in spires if n["bands"]); res_ = set(hit)
    for p in fins:   # each slot / apex goes to one finial part (a second part takes the next free ones, not the same apexes)
        k_ = max(1, p.get("count", 1))
        free = [d["at"] for d in sorted(S_.finial_slots, key=lambda d: -d["R"]) if d["at"] not in used]
        if not free: free = [(c["apex"][0], c["apex"][1] + 1, c["apex"][2]) for c in cs if c["R"] >= 1.5]
        free = [q for q in free if q not in used] or [(c["apex"][0], c["apex"][1] + 1, c["apex"][2]) for c in cs if c["R"] < 1.5]   # then small pinnacle caps
        if free: res_.add(p["id"])
        slots = [q for q in free if q not in used][:k_]; used |= set(slots)
        cross = "cross" in ((p.get("notes") or "") + p["id"]).lower()
        for (x, y, z) in slots:
            if not (0 < y < S_.occ.shape[1] - 1) or not S_.occ[x, y - 1, z]: continue
            h = min(3, S_.occ.shape[1] - 1 - y)
            st = STC.Stamp("volume", p["id"], STC.L_ADDON, type="finial", lod="cross" if cross else "rod")
            for k in range(h): st.cells[(x, y + k, z)] = STC.solid("wall", role="accent")
            if cross and h >= 3:
                for dx in (-1, 1):
                    if 0 <= x + dx < S_.W: st.cells[(x + dx, y + 2 * h // 3, z)] = STC.solid("wall", role="accent")
            w_ = STC.apply(S_, st, guard=False)["written"]
            if w_: n["rods"] += 1; hit.add(p["id"])
    return {"n": n["rods"] + n["bands"], "lod": "finial", "hit": sorted(hit), "resolvable": sorted(res_), **n}

# ------------------------------------------------------------------ face helpers for courses (plinth / cornice / string course)
def _faces_of(p):
    fl = [f for f in (p.get("faces") or []) if f in ("front", "back", "right", "left")]
    return fl or ["front", "back", "right", "left"]

def _course(S_, p, face, rows, layer, lod, skip_a=()):
    """a horizontal course on a face: rows {b: (k, Cell)}; only on columns whose surface is flat within one cell over the rows
    and where the course cells are air (no overhang there already); ref = the most proud surface of the column over the rows
    (rows one cell back are filled up to the course, so a noisy wall base gets a continuous course)"""
    F = S_.faces[face]; S = F.surf(); st = STC.Stamp("volume", p["id"], layer, type=lod.split(":")[0], lod=lod)
    bs = sorted(rows)
    for a in range(F.A):
        if a in skip_a or not all(0 <= b < F.B for b in bs): continue
        sv = [int(S[a, b]) for b in bs]
        if min(sv) < 0 or max(sv) - min(sv) > 1: continue          # flat within one cell (mesh noise at a wall base)
        r = max(sv)                                                  # the course runs at the most proud surface ...
        ok = True; cells = {}
        for b, (k, cell) in rows.items():
            n_ = r + k
            if not (0 <= n_ < F.N): ok = False; break
            if k > 0 and F.V[a, b, n_]: ok = False; break
            cells[tuple(int(c) for c in F.xyz(a, b, n_))] = cell
            if k > 0:                                                # ... and a row one cell back is filled up to it
                for m in range(int(S[a, b]) + 1, n_):
                    cells[tuple(int(c) for c in F.xyz(a, b, m))] = STC.solid(role=cell.role)
        if ok: st.cells.update(cells)
    if not st.cells: return 0
    return STC.apply(S_, st, guard=False)["written"]

def wall_top(F):
    """the face's wall top: per column the top of the contiguous run (from the lowest occupied row) at the column's base plane;
    the median over columns (the roof / setbacks above it step in)"""
    S = F.surf(); zs = []
    for a in range(F.A):
        col = S[a]; bs = np.nonzero(col >= 0)[0]
        if len(bs) < 3: continue
        b = int(bs[0]); r = col[b]
        while b + 1 < F.B and col[b + 1] == r: b += 1
        zs.append(b)
    return int(np.median(zs)) if zs else 0

def _door_cols(S_, face):
    out = set()
    for o in S_.stamped:
        if o["face"] == face and o["type"] in ("door", "portal"):
            out |= set(range(o["a0"] - 1, o["a0"] + o["w"] + 1))
    return out

# ------------------------------------------------------------------ 3. plinth (proud base course + water table)
def plinth(S_, ctx, part=None):
    """plinth parts: on every listed face, rows 0..h-1 get a proud course at n=+1 (role shadow) and row h a water table
    (stairs half=bottom facing in, role trim) at n=+1; h = clamp(round(H/12), 1, 3); proud only when the wall is >= 8 tall,
    otherwise a darker flush course (recolour n=0). Door columns are skipped."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "plinth" or p["type"] == "plinth"]
    if not ps: return {"n": 0}
    Hb = ctx.get("b_wall", 8); h = int(np.clip(round(Hb / 12.0), 1, 3)); n = 0
    from scipy import ndimage
    lab, k = ndimage.label(S_.occ[:, 0, :])
    if k:
        big = lab == 1 + int(np.argmax(np.bincount(lab.ravel())[1:])); c = _roundish(big, strict=True)
        if c is not None and Hb >= 8:                                  # round host: a ring course + a water table facing the axis
            p = ps[0]; st = STC.Stamp("volume", p["id"], STC.L_ARTIC, type="plinth", lod=f"ring:h{h}")
            ring = ndimage.binary_dilation(big) & ~big
            for x, z in zip(*np.nonzero(ring)):
                for y in range(h): st.cells[(int(x), y, int(z))] = STC.solid(role="shadow")
                dx, dz = x + 0.5 - c[0], z + 0.5 - c[1]
                f = ("west" if dx > 0 else "east") if abs(dx) >= abs(dz) else ("north" if dz > 0 else "south")
                if h < S_.occ.shape[1] and not S_.occ[x, h, z]: st.cells[(int(x), h, int(z))] = STC.solid("stairs", role="trim", facing=f, half="bottom")
            return {"n": STC.apply(S_, st, guard=False)["written"], "lod": f"ring:h{h}"}
    for p in ps[:1]:
        for face in _faces_of(p):
            rows = {b: (1, STC.solid(role="shadow")) for b in range(h)} if Hb >= 8 else {b: (0, STC.keep(role="shadow")) for b in range(h)}
            if Hb >= 8: rows[h] = (1, STC.solid("stairs", role="trim", facing="in", half="bottom"))
            rows = {b: (k, _face_cell(c, face)) for b, (k, c) in rows.items()}
            n += _course(S_, p, face, rows, STC.L_ARTIC, f"plinth:h{h}", skip_a=_door_cols(S_, face))
    return {"n": n, "lod": f"h{h}"}

def _face_cell(c, face):
    """face-relative facings resolved for a volume stamp"""
    if c.shape in ("stairs", "trapdoor") and c.state.get("facing") in ("in", "out", "left", "right"):
        st = dict(c.state, facing=STC.world_facing(face, c.state["facing"])); c2 = STC.Cell(c.op, c.shape, c.role, c.through, c.protect, **st); return c2
    return c

# ------------------------------------------------------------------ 4. cornice (+ string course)
def cornice(S_, ctx, part=None):
    """cornice parts: at the wall top z (the typical wall top) on every listed face, row z at n=+1 a full block and row z-1
    at n=+1 stairs half=top facing in (role trim), when the wall is >= 12 tall; 6..11: one top slab at row z, n=+1.
    String courses (type string_course / role string): a top slab at n=+1 on each storey line (one under each stamped
    window row above the ground floor; else at mid-height). Only on flat columns where nothing already overhangs."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "cornice" or p["type"] in ("cornice", "string_course")]
    if not ps: return {"n": 0}
    n = {"cornice": 0, "string": 0}
    for p in ps:
        string = p["type"] == "string_course" or (p.get("fields") or {}).get("role") == "string" or p.get("role") == "string"
        for face in _faces_of(p):
            z = wall_top(S_.faces[face])
            if string:
                lines = sorted({o["b0"] - 1 for o in S_.stamped if o["face"] == face and o["type"] in WINDOW_T and o["b0"] > 3}) or [z // 2]
                skip = set()
                for o in S_.stamped:
                    if o["face"] == face: skip |= set(range(o["a0"] - 1, o["a0"] + o["w"] + 1))
                for b in lines[:4]:
                    n["string"] += _course(S_, p, face, {b: (1, STC.solid("slab", role="trim", half="top"))}, STC.L_TRIM, "string", skip_a=skip)
            elif z >= 12:
                rows = {z: (1, STC.solid(role="trim")), z - 1: (1, _face_cell(STC.solid("stairs", role="trim", facing="in", half="top"), face))}
                n["cornice"] += _course(S_, p, face, rows, STC.L_TRIM, "cornice:2row")
            elif z >= 6:
                n["cornice"] += _course(S_, p, face, {z: (1, STC.solid("slab", role="trim", half="top"))}, STC.L_TRIM, "cornice:slab")
    return {"n": n["cornice"] + n["string"], "lod": "cornice", **n}

# ------------------------------------------------------------------ 11. chimney (cap on mesh stacks)
def chimney(S_, ctx, part=None):
    """chimney parts: mesh stacks = caps with R <= 2, 2 <= h, standing above the wall top (not the tallest mast); each gets a
    cap: a top-half slab ring one cell wider at the top row (laterally attached, role trim) and the top centre cell role
    shadow (the flue). No mesh stack -> journalled, nothing invented."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "chimney" or p["type"] == "chimney"]
    if not ps: return {"n": 0}
    want = sum(p.get("count", 1) for p in ps); z = int(ctx.get("b_wall", 8))
    cs = [c for c in caps(S_, z, min_h=2) if c["R"] <= 2.0 and c["h"] <= 12][:want]
    n = 0
    for i, c in enumerate(cs):
        p = ps[min(i, len(ps) - 1)]; x0, y, z0 = c["apex"]
        st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="chimney", lod="cap")
        top = [(x, z) for x in range(S_.W) for z in range(S_.D) if abs(x + 0.5 - c["cx"]) <= c["R"] + 0.5 and abs(z + 0.5 - c["cz"]) <= c["R"] + 0.5 and S_.occ[x, y, z]]
        ring = {(x + dx, z + dz) for x, z in top for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - set(top)
        for x, z in ring:
            if 0 <= x < S_.W and 0 <= z < S_.D and not S_.occ[x, y, z]: st.cells[(x, y, z)] = STC.solid("slab", role="trim", half="top")
        st.cells[(x0, y, z0)] = STC.keep(role="shadow")
        n += STC.apply(S_, st, guard=False)["written"]
    return {"n": n, "lod": "cap", "stacks": len(cs)}

# ------------------------------------------------------------------ 18. wall_pattern (banding / timber frame), recolour only
def wall_pattern(S_, ctx, part=None):
    """wall_pattern parts (style field, else the notes: timber / half-timber / log -> timber, else banding): recolour the
    surface cells (n = surf) of flat columns on the listed faces, protect, never an owned cell (openings keep theirs), net
    cell change 0. banding: every 4th row (2 when the notes say stripes / ablaq / alternating) role accent. timber: posts at
    every 3rd column + the last (log, axis y), beams on the bottom row, the wall top and each stamped window row's sill and
    lintel line (log, axis u), role accent."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "wall_pattern" or p["type"] == "wall_pattern"]
    n = 0
    for p in ps:
        txt = ((p.get("notes") or "") + " " + p["id"]).lower(); style = p.get("style") or (p.get("fields") or {}).get("style")
        if not style: style = "timber" if any(w in txt for w in ("timber", "fachwerk", "beam", "log")) else "banding"
        period = 2 if any(w in txt for w in ("stripe", "ablaq", "alternat")) else 4
        for face in _faces_of(p):
            F = S_.faces[face]; S = F.surf(); z = wall_top(F)
            st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="wall_pattern", lod=style)
            ys = np.nonzero((S >= 0).any(0))[0]
            if not len(ys): continue
            b_lo = int(ys.min()); cols = [a for a in range(F.A) if (S[a, b_lo:z + 1] >= 0).all()]
            if len(cols) < 3: continue
            lines = {b_lo, z} | {o["b0"] - 1 for o in S_.stamped if o["face"] == face} | {o["b0"] + o["h"] for o in S_.stamped if o["face"] == face}
            for a in cols:
                post = style == "timber" and ((a - cols[0]) % 3 == 0 or a == cols[-1])
                for b in range(b_lo, z + 1):
                    r = int(S[a, b]); q = tuple(int(c) for c in F.xyz(a, b, r))
                    if r < 0 or q in S_.own: continue
                    if style == "timber":
                        if b in lines: st.cells[q] = STC.keep("log", role="accent", protect=True, axis="u")
                        elif post: st.cells[q] = STC.keep("log", role="accent", protect=True, axis="y")
                    elif (b - b_lo) % period == period - 1:
                        st.cells[q] = STC.keep(role="accent", protect=True)
            if st.cells:
                for q, c in list(st.cells.items()):
                    if c.shape == "log": c.state["axis"] = STC.world_axis(face, c.state["axis"])
                n += STC.apply(S_, st, guard=False)["written"]
    return {"n": n, "lod": "pattern"}

# run order: openings-derived (layer 30/40) first, then the soft massing refits (they skip owned / shaped cells)
REGISTRY = {"window_grid": window_grid, "opening_trim": opening_trim, "plinth": plinth, "cornice": cornice, "chimney": chimney,
            "wall_pattern": wall_pattern,
            "dome": dome, "finial": finial, "roof_revolve": roof_revolve, "roof_skin": roof_skin}

# ------------------------------------------------------------------ default / flagged (acceptance criteria D, accept_checks.py)
# DEFAULT runs unless STENCIL_TEMPLATES says otherwise; FLAGGED only with STENCIL_TEMPLATES=all or by name.
import templates_v2b as TVB
REGISTRY.update(TVB.REGISTRY_B)
# Opus q4/q5 (fd-work/templates-impl/opus): finial passes D3-D8 on all four subjects -> default; plinth (mosque D6 17.0),
# roof_revolve (rapunzel D6 19.2, cathedral 11.0) and opening_trim (cathedral D6 +19 over its per-line opening baseline) and
# the whole second batch (too little evidence / D5 misses) stay flagged until they pass on every subject. cornice, chimney and
# wall_pattern never trigger on the four regression subjects (Opus q3: FLAG pending D5 / D7 numbers): flagged too.
# Opus q6: with roof_revolve flagged, roof_skin takes the mosque's round roofs and fails D6 (8.9): flagged too until it
# leaves revolve-candidate (round-footprint) roofs alone whether or not revolve runs.
FLAGGED = set(TVB.REGISTRY_B) | {"plinth", "roof_revolve", "opening_trim", "cornice", "chimney", "wall_pattern", "roof_skin"}
def enabled():
    v = os.environ.get("STENCIL_TEMPLATES", "default").strip()
    if v in ("", "default"): return [n for n in REGISTRY if n not in FLAGGED]
    if v == "all": return list(REGISTRY)
    want = set(v.split(","))
    return [n for n in REGISTRY if n in want or ("default" in want and n not in FLAGGED)]

def _vt(p, *names):
    return p.get("vtype") in names or p.get("type") in names

TRIGGERS = {   # parts a template is meant to act on (hit rate D5); geometry-driven templates (roof_skin / revolve) have none
    "window_grid": lambda p: _vt(p, "window_grid") or (p.get("type") in ("opening.rect", "opening.lancet") and any(
        w in ((p.get("notes") or "") + " " + (p.get("where") or "") + " " + p["id"]).lower() for w in GRID_WORDS)),
    "plinth": lambda p: _vt(p, "plinth"), "cornice": lambda p: _vt(p, "cornice", "string_course"),
    "chimney": lambda p: _vt(p, "chimney"), "wall_pattern": lambda p: _vt(p, "wall_pattern"), "dome": lambda p: _vt(p, "dome"),
    "finial": lambda p: _vt(p, "finial", "pinnacle", "spire"),
}
TRIGGERS.update({k: v for k, v in TVB.TRIGGERS_B.items() if v})
def tried(name, ctx, S_):
    if name == "opening_trim": return {o["part"] for o in S_.stamped if o.get("part") and o["type"] in WINDOW_T + DOOR_T and o["rows"]}
    if name == "arcade_trim": return {o["part"] for o in S_.stamped if o.get("part") and o["type"] == "arcade" and o["rows"]}
    f = TRIGGERS.get(name)
    return {p["id"] for p in ctx["plist"] if f(p)} if f else set()
