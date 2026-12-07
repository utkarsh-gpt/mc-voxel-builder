#!/usr/bin/env python3
"""Shape-fitting voxelizer (DETAIL_DISCOVERY.md §9). Replaces subblock.py's "voxelize, then guess shapes per block" with:

  1. real-world scale: 1 block = 1 m (a player is 1.8 blocks tall); size from the parts list's size estimate or the default rule (load_scale)
  2. fit primitives to the mesh surface: planes, vertical cylinders, spheres (RANSAC on points + normals)
  3. snap them like a builder would: walls on block boundaries, heights on half blocks, roof slopes to
     1:4 ... 4:1 ratios, sphere/cylinder centres and radii on half blocks; one global grid offset puts the walls on block edges
  4. rebuild a 1/R-block occupancy field: inside each primitive's band the analytic surface replaces the
     (soft, low-poly) mesh; where two primitives meet, the corner is resolved as their CSG intersection or union,
     whichever agrees with the mesh
  5. pick each block's shape against that field from block-space templates of the vanilla shapes:
     full, slab (8/16) and quarter slab (3/16 = trapdoor), the same two thicknesses vertical, stairs (straight + inner/outer
     corners, bottom/top), walls (post 8/16, arms 6/16 x 14/16) and fences (post 4/16, two 2/16 bars), with Minecraft's
     auto-connection rules applied afterwards (walls<->walls, fences<->fences, both -> full faces; wall post drops on straight runs)

run(n, mesh_path, sheet=tag) writes art/NAME_<tag>.json (voxel JSON; 's' = shape, absent = full block) and out/NAME_<tag>_report.json"""
from .context import p as _p, current
import json, math, os, time
import numpy as np, trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from . import mc_render, scorer, fal_shape

SIDES = ("north", "east", "south", "west")
DIRV = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
QUARTER = 3/16     # trapdoor thickness (template_trapdoor_bottom: 0..3)

# ---------------------------------------------------------------- shapes (measured vanilla geometry)
def boxes01(s):
    """block-space boxes (x0,y0,z0,x1,y1,z1) in 0..1 for a shape dict (None/full = whole block)"""
    t = (s or {"type": "full"})["type"]
    if t == "full": return [(0, 0, 0, 1, 1, 1)]
    if t == "slab":
        k = s["size"]; return [(0, 0, 0, 1, k, 1)] if s["align"] == "bottom" else [(0, 1-k, 0, 1, 1, 1)]
    if t == "vslab":
        k = s["size"]
        return [{"west": (0, 0, 0, k, 1, 1), "east": (1-k, 0, 0, 1, 1, 1), "north": (0, 0, 0, 1, 1, k), "south": (0, 0, 1-k, 1, 1, 1)}[s["align"]]]
    if t == "stairs": return mc_render.stair_boxes(s)
    if t == "wall": return mc_render.connect_boxes("wall", {**{d: s[d] for d in SIDES}, "up": "true" if s["up"] else "false"})
    if t == "fence": return mc_render.connect_boxes("fence", {d: "true" if s[d] else "false" for d in SIDES})
    raise ValueError(t)

def raster(bxs, R):
    """coverage of an R^3 block grid by boxes (exact, via a 16^3 sub-raster)"""
    S = 16; g = np.zeros((S, S, S), bool)
    for x0, y0, z0, x1, y1, z1 in bxs:
        g[round(x0*S):round(x1*S), round(y0*S):round(y1*S), round(z0*S):round(z1*S)] = True
    f = S // R
    return g.reshape(R, f, R, f, R, f).mean((1, 3, 5)).astype(np.float32)

def template_shapes():
    S = [{"type": "full"}]
    for size in (0.5, QUARTER):
        for al in ("bottom", "top"): S.append({"type": "slab", "size": size, "align": al})
        for al, ax in (("west", "x"), ("east", "x"), ("north", "z"), ("south", "z")): S.append({"type": "vslab", "size": size, "axis": ax, "align": al})
    for half in ("bottom", "top"):
        for f in SIDES:
            for sh in ("straight", "inner_left", "inner_right", "outer_left", "outer_right"):
                S.append({"type": "stairs", "facing": f, "half": half, "shape": sh})
    for mask in range(16):
        arms = {d: bool(mask >> i & 1) for i, d in enumerate(SIDES)}
        S.append({"type": "wall", **{d: ("low" if v else "none") for d, v in arms.items()}, "up": True})
        S.append({"type": "fence", **arms})
    S.append({"type": "wall", "north": "low", "south": "low", "east": "none", "west": "none", "up": False})
    S.append({"type": "wall", "east": "low", "west": "low", "north": "none", "south": "none", "up": False})
    return S

def penalty(s):
    """complexity cost in 1/512-block cells: a shape must beat the plain block/air by this much"""
    t = s["type"]
    if t == "full": return 0
    if t == "slab": return 3 if s["size"] == 0.5 else 6
    if t == "vslab": return 4 if s["size"] == 0.5 else 8
    if t == "stairs": return 4 if s["shape"] == "straight" else 6
    return 10 if t == "wall" else 12

# ---------------------------------------------------------------- primitives
class Prim:
    """kind: plane (n, d: n.p = d) | sphere (c, r) | vcyl (c=(cx, cz), r). sign=+1: phi<0 is inside."""
    def __init__(self, kind, **k): self.kind = kind; self.__dict__.update(k); self.sign = 1.0
    def phi(self, P):
        if self.kind == "plane": v = P @ self.n - self.d
        elif self.kind == "sphere": v = np.linalg.norm(P - self.c, axis=1) - self.r
        else: v = np.hypot(P[:, 0] - self.c[0], P[:, 2] - self.c[1]) - self.r
        return self.sign * v
    def normal(self, P):
        if self.kind == "plane": return np.broadcast_to(self.n, P.shape)
        if self.kind == "sphere": v = P - self.c
        else: v = np.stack([P[:, 0] - self.c[0], np.zeros(len(P)), P[:, 2] - self.c[1]], 1)
        return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
    def desc(self):
        f = lambda a: [round(float(x), 3) for x in np.atleast_1d(a)]
        if self.kind == "plane": return {"kind": "plane", "n": f(self.n), "d": round(float(self.d), 3), "snap": self.snap}
        return {"kind": self.kind, "c": f(self.c), "r": round(float(self.r), 3), "snap": self.snap}

def inliers(p, P, N, eps, cosang):
    return (np.abs(p.phi(P)) < eps) & (np.abs((N * p.normal(P)).sum(1)) > cosang)

def largest_component(P, mask):
    """largest 26-connected patch (1-block cells) of the masked points"""
    idx = np.flatnonzero(mask)
    if len(idx) == 0: return mask
    c = np.floor(P[idx]).astype(int); c -= c.min(0); g = np.zeros(c.max(0) + 1, bool); g[tuple(c.T)] = True
    lab, k = ndimage.label(g, np.ones((3, 3, 3)))
    pl = lab[tuple(c.T)]; best = np.bincount(pl).argmax() if k > 1 else 1
    out = np.zeros_like(mask); out[idx[pl == best]] = True; return out

def refine(p, P):
    if p.kind == "plane":
        ctr = P.mean(0); n = np.linalg.svd(P - ctr, full_matrices=False)[2][-1]
        if n @ p.n < 0: n = -n
        return Prim("plane", n=n, d=float(n @ ctr))
    if p.kind == "sphere":
        A = np.c_[2*P, np.ones(len(P))]; b = (P**2).sum(1); x = np.linalg.lstsq(A, b, rcond=None)[0]
        c = x[:3]; return Prim("sphere", c=c, r=float(math.sqrt(max(x[3] + c @ c, 1e-6))))
    Q = P[:, [0, 2]]; A = np.c_[2*Q, np.ones(len(Q))]; b = (Q**2).sum(1); x = np.linalg.lstsq(A, b, rcond=None)[0]
    c = x[:2]; return Prim("vcyl", c=c, r=float(math.sqrt(max(x[2] + c @ c, 1e-6))))

def candidates(P, N, tree, rng, k=250):
    """minimal-sample candidates using normals: plane = 1 point, sphere / vertical cylinder = 2 nearby points"""
    m = len(P); out = []
    for i in rng.integers(0, m, k): out.append(Prim("plane", n=N[i], d=float(N[i] @ P[i])))
    I = rng.integers(0, m, 2*k)
    nb = tree.query(P[I], k=min(48, m))[1]; J = nb[np.arange(len(I)), rng.integers(1, nb.shape[1], len(I))] if m > 1 else I
    for i, j in zip(I[:k], J[:k]):            # sphere: closest point of the two normal lines
        a, b, n1, n2 = P[i], P[j], N[i], N[j]; w = a - b; B = n1 @ n2; den = 1 - B*B
        if den < 1e-3: continue
        t = (B*(n2 @ w) - (n1 @ w))/den; s = ((n2 @ w) - B*(n1 @ w))/den
        c1, c2 = a + t*n1, b + s*n2
        if np.linalg.norm(c1 - c2) > 0.5: continue
        c = (c1 + c2)/2; r = (np.linalg.norm(a - c) + np.linalg.norm(b - c))/2
        if 1.5 < r < 40: out.append(Prim("sphere", c=c, r=float(r)))
    for i, j in zip(I[k:], J[k:]):            # vertical cylinder: 2D normal-line intersection in xz
        if abs(N[i, 1]) > 0.3 or abs(N[j, 1]) > 0.3: continue
        a, b = P[i, [0, 2]], P[j, [0, 2]]; n1, n2 = N[i, [0, 2]], N[j, [0, 2]]
        n1 = n1/np.linalg.norm(n1); n2 = n2/np.linalg.norm(n2); M = np.c_[n1, -n2]
        if abs(np.linalg.det(M)) < 0.05: continue
        t, s = np.linalg.solve(M, b - a); c = a + t*n1; r = (np.linalg.norm(a - c) + np.linalg.norm(b - c))/2
        if 0.75 < r < 30: out.append(Prim("vcyl", c=c, r=float(r)))
    return out

def score_candidates(cands, P, N, eps, cosang, chunk=64):
    """inlier counts of many candidates at once (same test as inliers(), vectorised over candidates)"""
    out = np.zeros(len(cands), int)
    for kind in ("plane", "sphere", "vcyl"):
        ix = [i for i, c in enumerate(cands) if c.kind == kind]
        for j in range(0, len(ix), chunk):
            cs = [cands[i] for i in ix[j:j+chunk]]
            if kind == "plane":
                Nc = np.stack([c.n for c in cs]); d = np.array([c.d for c in cs])
                ok = (np.abs(P @ Nc.T - d) < eps) & (np.abs(N @ Nc.T) > cosang)
            elif kind == "sphere":
                C = np.stack([c.c for c in cs]); r = np.array([c.r for c in cs])
                V = P[:, None, :] - C[None]; L = np.linalg.norm(V, axis=2)
                ok = (np.abs(L - r) < eps) & (np.abs((N[:, None, :]*V).sum(2))/(L + 1e-9) > cosang)
            else:
                C = np.stack([c.c for c in cs]); r = np.array([c.r for c in cs])
                vx = P[:, None, 0] - C[None, :, 0]; vz = P[:, None, 2] - C[None, :, 1]; L = np.hypot(vx, vz)
                ok = (np.abs(L - r) < eps) & (np.abs(N[:, None, 0]*vx + N[:, None, 2]*vz)/(L + 1e-9) > cosang)
            out[ix[j:j+chunk]] = ok.sum(0)
    return out

def fit_primitives(P, N, eps=0.22, ang=22, min_pts=40, max_prims=150, seed=0, log=print):
    rng = np.random.default_rng(seed); cosang = math.cos(math.radians(ang))
    remaining = np.ones(len(P), bool); prims, fails = [], 0
    while len(prims) < max_prims and remaining.sum() > max(200, 0.03*len(P)) and fails < 4:
        ridx = np.flatnonzero(remaining); Pr, Nr = P[ridx], N[ridx]
        sub = rng.choice(len(Pr), min(12000, len(Pr)), replace=False)
        cands = candidates(Pr, Nr, cKDTree(Pr), rng)
        best = {}
        for c, sc in zip(cands, score_candidates(cands, Pr[sub], Nr[sub], eps, cosang)):   # batched (was one inliers() call per candidate)
            if sc > best.get(c.kind, (0, None))[0]: best[c.kind] = (sc, c)
        if not best: fails += 1; continue
        top = max(v[0] for v in best.values())
        kind = "plane" if "plane" in best and best["plane"][0] >= 0.6*top else max(best, key=lambda k: best[k][0])
        p = best[kind][1]
        for _ in range(2):                    # inliers -> connected patch -> least-squares refit
            m = largest_component(Pr, inliers(p, Pr, Nr, eps, cosang))
            if m.sum() < min_pts: break
            q = refine(p, Pr[m])
            if q.kind != "plane" and (q.r > 45 or q.r < 0.75): break
            p = q
        m = largest_component(Pr, inliers(p, Pr, Nr, eps, cosang))
        if m.sum() < min_pts: fails += 1; continue
        fails = 0; p.idx = ridx[m]; prims.append(p); remaining[p.idx] = False
    log(f"  {len(prims)} primitives, {100*(1-remaining.mean()):.1f}% of surface explained "
        f"({', '.join(f'{k}:{sum(q.kind == k for q in prims)}' for k in ('plane', 'vcyl', 'sphere'))})")
    return prims

# ---------------------------------------------------------------- snapping (builder-friendly values)
SLOPES = [1/8, 1/6, 1/5, 1/4, 1/3, 1/2, 2/3, 1, 3/2, 2, 3, 4]
# plan directions a builder can draw cleanly: axis, 45 deg, and the 1:2, 1:3, 2:3 step lines (integer a:b)
PLAN_DIRS = sorted({(sa*a, sb*b) for a, b in ((1, 0), (0, 1), (1, 1), (1, 2), (2, 1), (1, 3), (3, 1), (2, 3), (3, 2))
                    for sa in (1, -1) for sb in (1, -1)})
def snap_half_pref_int(v):
    return float(round(v)) if abs(v - round(v)) < 0.3 else round(v*2)/2
def snap_azimuth(h):
    """nearest drawable plan direction (a, b) for unit horizontal vector h=(x, z), or None"""
    a = math.atan2(h[1], h[0]); best = None
    for d in PLAN_DIRS:
        e = abs((math.atan2(d[1], d[0]) - a + math.pi) % (2*math.pi) - math.pi)
        tol = math.radians(10 if 0 in d or abs(d[0]) == abs(d[1]) else 6)
        if e < tol and (best is None or e < best[0]): best = (e, d)
    return best and best[1]

def snap(p, P, N):
    """snapped copy of p if it still fits its own inliers (mean |phi| < 0.45 block, normals within 15 deg)"""
    q = None
    if p.kind == "plane":
        n = p.n
        if abs(n[1]) > 0.95:                                      # floor / ledge / flat roof: half-block heights
            sy = math.copysign(1, n[1]); y0 = round(2*float(P[:, 1].mean()))/2; q = Prim("plane", n=np.array([0, sy, 0.]), d=y0*sy, snap="horizontal")
        else:
            h = np.array([n[0], n[2]]); hn = np.linalg.norm(h); ab = snap_azimuth(h/hn)
            if ab is not None:
                L = math.hypot(*ab); hx, hz = ab[0]/L, ab[1]/L; axis = 0 in ab
                if abs(n[1]) < 0.2:                               # wall: on a block-corner lattice line a*x + b*z = k
                    nn = np.array([hx, 0, hz]); u = float(nn @ P.mean(0))*L
                    u = (snap_half_pref_int(u) if len(P) < 300 else float(round(u))) if axis else round(u)   # big walls: whole blocks
                    q = Prim("plane", n=nn, d=u/L, snap="wall" if axis else f"wall {abs(ab[0])}:{abs(ab[1])}")
                else:                                             # roof slope: rise/run from the stair/slab ratios
                    tan = hn/abs(n[1]); s = min(SLOPES, key=lambda v: abs(math.log(v/tan)))
                    if abs(math.log(s/tan)) < 0.3:
                        sy = math.copysign(1, n[1]); a = math.atan(s)
                        nn = np.array([hx*math.sin(a), sy*math.cos(a), hz*math.sin(a)])
                        c0 = float(nn @ P.mean(0))/nn[1]; dd = (round(2*c0)/2)*nn[1]   # plane height at x=z=0 on a half block
                        q = Prim("plane", n=nn, d=dd, snap=f"slope {s:.3g}" + ("" if axis else f" plan {abs(ab[0])}:{abs(ab[1])}"))
    elif p.kind == "sphere":
        q = Prim("sphere", c=np.round(p.c*2)/2, r=round(p.r*2)/2, snap="half-block centre/radius")
    else:
        q = Prim("vcyl", c=np.round(p.c*2)/2, r=round(p.r*2)/2, snap="half-block centre/radius")
    if q is None: p.snap = None; return p
    ok = np.abs(q.phi(P)).mean() < 0.45 and np.median(np.abs((N*q.normal(P)).sum(1))) > math.cos(math.radians(15))
    if not ok: p.snap = None; return p
    q.idx = p.idx; return q

def orient(p, P, N):
    """sign so that phi<0 is inside (mesh normals point out)"""
    p.sign = 1.0
    if np.mean((N*p.normal(P)).sum(1)) < 0: p.sign = -1.0

def grid_offset(prims, P):
    """translation (x, z) putting the axis-aligned walls (weighted by support) on block boundaries"""
    t = np.zeros(3)
    for ax in (0, 2):
        vals, w = [], []
        for p in prims:
            if p.kind == "plane" and abs(p.n[ax]) > 0.97: vals.append(p.d*np.sign(p.n[ax])); w.append(len(p.idx))
        if vals:
            ang = 2*math.pi*np.array(vals); z = (np.array(w)*np.exp(1j*ang)).sum(); t[ax] = -(np.angle(z)/(2*math.pi))
    return t

# ---------------------------------------------------------------- occupancy
def mesh_occupancy(mesh, shape, R, close=2):
    """1/R-block solid occupancy of a (leaky) mesh already in block coordinates (cell i covers [i/R, (i+1)/R))"""
    # surface cells: barycentric samples spaced <= 1 cell on every face (same criterion as trimesh's subdivide-based
    # voxelized(), whose vertices are rounded to the grid), without the slow repeated edge subdivision
    V = (mesh.vertices - 0.5/R)*R; T = V[mesh.faces]                 # in cell units, shifted like the old code
    L = np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2).max(1); K = np.maximum(1, np.ceil(2*L)).astype(int)
    o = np.zeros(shape, bool); hi = np.array(shape) - 1
    for k in np.unique(K):
        tri = T[K == k]; i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij"); keep = i + j <= k
        B = np.stack([i[keep], j[keep], k - i[keep] - j[keep]], 1)/k        # (m, 3) barycentric
        step = max(1, 2_000_000//len(B))
        for c in range(0, len(tri), step):
            idx = np.round(np.einsum("mb,fbd->fmd", B, tri[c:c + step]).reshape(-1, 3)).astype(np.int64)   # = floor(cell + 0.5)
            idx = idx[np.all((idx >= 0) & (idx <= hi), 1)]; o[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    o = o | ndimage.binary_erosion(ndimage.binary_fill_holes(ndimage.binary_dilation(o, iterations=close)), iterations=close)
    for y in range(o.shape[1]):                 # open-bottom shells: per-slice ring fill
        sl = o[:, y, :]; o[:, y, :] = sl | ndimage.binary_erosion(ndimage.binary_fill_holes(ndimage.binary_dilation(sl, iterations=close)), iterations=close)
    return o

def adaptive_R(size, R=8, budget=4e7):
    """halve the sub-voxel resolution (8 -> 4 -> 2; R must divide 16) until W*H*D*R^3 <= budget cells, so memory stays
    bounded (the full-grid passes cost ~10-20 bytes per cell) whatever the build size"""
    W, H, D = size
    while R > 2 and W * H * D * R**3 > budget: R //= 2
    return R

def drop_small_components(F, min_size, chunk=1 << 24):
    """F & (face-connected component size >= min_size), without the int64 copy np.bincount makes of a full label grid"""
    lab, k = ndimage.label(F)                                              # int32 grid
    flat = lab.reshape(-1); sz = np.zeros(k + 1, np.int64)
    for c in range(0, flat.size, chunk): sz += np.bincount(flat[c:c + chunk], minlength=k + 1)
    keep = sz >= min_size; keep[0] = False
    out = np.empty(flat.size, bool)
    for c in range(0, flat.size, chunk): out[c:c + chunk] = keep[flat[c:c + chunk]]
    return out.reshape(F.shape)

def regularise(O, prims, P, R, band=0.6, log=print):
    """replace the mesh occupancy by the snapped primitives inside their support bands; corners -> CSG op chosen by the mesh"""
    shape = np.array(O.shape); bc = int(math.ceil(band*R)); all_i, all_phi, all_p = [], [], []
    for k, p in enumerate(prims):
        c = np.floor(P[p.idx]*R).astype(int); lo = np.maximum(c.min(0) - bc - 1, 0); hi = np.minimum(c.max(0) + bc + 2, shape)
        if np.any(hi <= lo): continue
        g = np.zeros(hi - lo, bool); cc = c - lo; ok = np.all((cc >= 0) & (cc < hi - lo), 1); g[tuple(cc[ok].T)] = True
        sup = ndimage.distance_transform_edt(~g) <= bc
        ii = np.argwhere(sup) + lo; ph = p.phi((ii + 0.5)/R); keep = np.abs(ph) < band
        ii, ph = ii[keep], ph[keep]
        all_i.append(np.ravel_multi_index(ii.T, O.shape)); all_phi.append(ph.astype(np.float32)); all_p.append(np.full(len(ii), k, np.int32))
    if not all_i: return O.copy(), {}
    idt = np.int32 if O.size < 2**31 else np.int64                        # band arrays: 4-byte indices / phi
    I = np.concatenate(all_i).astype(idt); del all_i
    PH = np.concatenate(all_phi); del all_phi
    PI = np.concatenate(all_p); del all_p
    o = np.lexsort((np.abs(PH), I)); I, PH, PI = I[o], PH[o], PI[o]; del o
    first = np.r_[True, I[1:] != I[:-1]]; f_idx = np.flatnonzero(first)
    has2 = np.zeros(len(f_idx), bool); has2[:-1] = (f_idx[1:] - f_idx[:-1]) > 1
    if len(f_idx): has2[-1] = (len(I) - f_idx[-1]) > 1
    cell = I[f_idx]; ph1, p1 = PH[f_idx], PI[f_idx]
    nxt = np.minimum(f_idx + 1, len(I) - 1)
    ph2 = np.where(has2, PH[nxt], np.float32(np.nan)).astype(np.float32); p2 = np.where(has2, PI[nxt], np.int32(-1)).astype(np.int32)
    del I, PH, PI, nxt, first, f_idx
    F = O.copy().ravel(); Of = O.ravel(); near = ndimage.binary_dilation(O, iterations=3).ravel()
    single = ~has2
    F[cell[single & (ph1 >= 0)]] = False                                   # carve mesh bulges
    s_in = single & (ph1 < 0); F[cell[s_in & near[cell]]] = True           # fill dents, but never grow far past the mesh
    agree = has2 & ((ph1 < 0) == (ph2 < 0)); F[cell[agree]] = ph1[agree] < 0
    conf = has2 & ~agree; stats = {"cells_single": int(single.sum()), "cells_agree": int(agree.sum()), "cells_corner": int(conf.sum())}
    if conf.any():
        a, b = np.minimum(p1[conf], p2[conf]), np.maximum(p1[conf], p2[conf]); key = a.astype(np.int64)*100000 + b
        inter = np.maximum(ph1[conf], ph2[conf]) < 0; uni = np.minimum(ph1[conf], ph2[conf]) < 0; truth = Of[cell[conf]]
        uk, inv = np.unique(key, return_inverse=True)
        ag_i = np.bincount(inv, inter == truth, len(uk)); ag_u = np.bincount(inv, uni == truth, len(uk))
        use_inter = (ag_i >= ag_u)[inv]; F[cell[conf]] = np.where(use_inter, inter, uni)
        stats["corner_pairs"] = int(len(uk)); stats["corner_pairs_intersection"] = int((ag_i >= ag_u).sum())
    del near, cell, ph1, p1, ph2, p2, has2, single                        # free the band arrays before the full-grid label
    F = drop_small_components(F.reshape(O.shape), R**3)                    # drop floaters smaller than one block
    log(f"  regularised: {stats}")
    return F, stats

# ---------------------------------------------------------------- per-block shapes
def match_blocks(F, R, pen_scale=1.0):
    W, H, D = (np.array(F.shape)//R)
    B = F[:W*R, :H*R, :D*R].reshape(W, R, H, R, D, R).transpose(0, 2, 4, 1, 3, 5).reshape(W, H, D, R**3)
    frac = B.mean(-1); cells = {}
    full = frac >= 0.985
    for p in np.argwhere(full): cells[tuple(p)] = None
    mixed = np.argwhere((frac > 0.02) & ~full)
    S = template_shapes(); T = np.stack([raster(boxes01(s), R).ravel() for s in S])
    pen = np.array([penalty(s) for s in S], np.float32)*pen_scale*(R/8)**3
    Tn = T.sum(1)
    # stairs only where the height changes AND the plan changes; slabs only where height changes; vertical slabs only where plan changes
    ty = [s["type"] for s in S]
    need_v = np.array([t in ("stairs", "slab") for t in ty]); need_h = np.array([t in ("stairs", "vslab") for t in ty])
    for i in range(0, len(mixed), 4096):
        ch = mixed[i:i+4096]; O = B[tuple(ch.T)].astype(np.float32); On = O.sum(1)
        E = On[:, None] + Tn[None] - 2*O @ T.T + pen[None]
        Ob = O.reshape(-1, R, R, R) > 0.5                                   # [x, y, z]
        vvar = (Ob.any(2) & ~Ob.all(2)).mean((1, 2))                         # (x,z) columns mixed along y
        hvar = (Ob.any((1, 3)) & ~Ob.all((1, 3))).mean(1)                    # y layers mixed in plan
        E[np.ix_(vvar < 0.15, need_v)] = np.inf; E[np.ix_(hvar < 0.15, need_h)] = np.inf
        best = E.argmin(1); bE = E[np.arange(len(ch)), best]
        for p, b, e, on in zip(ch, best, bE, On):
            if on <= e: continue                                         # air is cheaper
            cells[tuple(p)] = None if S[b]["type"] == "full" else dict(S[b])
    return cells, (W, H, D), frac

def heightfield_pass(cells, frac, prims, P, N, log=print):
    """Upward-facing slopes and curves (roof planes, domes) the way builders lay them: one top per block column at the
    snapped primitive's height, rounded to half a block (x.5 -> bottom slab), and a stair (facing uphill) where the column
    drops a full block downhill; Minecraft's neighbour rule gives the inner/outer corners. Flat roofs and walls are already exact."""
    from .subblock import stair_shape
    W, H, D = frac.shape; claims = {}
    for k, p in enumerate(prims):
        if p.kind == "vcyl" or (p.kind == "plane" and (abs(p.n[1]) > 0.95 or abs(p.n[1]) < 0.2)): continue
        up = N[p.idx, 1] > 0.35
        if up.sum() < 20: continue
        Pi = P[p.idx][up]; col = np.floor(Pi[:, [0, 2]]).astype(int)
        uc, inv = np.unique(col, axis=0, return_inverse=True); inv = inv.ravel()
        ymean = np.bincount(inv, Pi[:, 1]) / np.bincount(inv)
        for (X, Z), ym in zip(uc, ymean):
            x, z = X + 0.5, Z + 0.5
            if p.kind == "plane":
                h = (p.d - p.n[0]*x - p.n[2]*z) / p.n[1]
            else:
                dd = (x - p.c[0])**2 + (z - p.c[2])**2
                if dd > p.r**2: continue
                h = p.c[1] + math.sqrt(p.r**2 - dd)
            if abs(h - ym) > 1.5: continue
            c = claims.get((X, Z))
            if c is None or abs(h - ym) < c[1]: claims[(X, Z)] = (h, abs(h - ym), k)
    tops, skipped = {}, 0
    for (X, Z), (h, _, _) in claims.items():                          # only where the field's own surface agrees
        col = frac[X, :, Z]; occ = np.flatnonzero(col > 0.02)
        near = occ[np.abs(occ + 0.5 - h) < 2.5] if len(occ) else occ
        if len(near) == 0: skipped += 1; continue
        ft = near.max() + col[near.max()]
        if abs(ft - h) > 0.75: skipped += 1; continue
        tops[(X, Z)] = round(2*h)/2
    for (X, Z), t in tops.items():
        yt = int(math.ceil(t)) - 1
        c = (X, yt + 1, Z)
        if c in cells and cells[c] is not None and cells[c]["type"] not in ("wall", "fence") and frac[c] < 0.5: del cells[c]   # shaped clutter above
        if 0 <= yt < H: cells[(X, yt, Z)] = {"type": "slab", "size": 0.5, "align": "bottom"} if t != int(t) else None
    stairs = {}
    for (X, Z), t in tops.items():
        if t != int(t): continue
        drop = {d: t - tops[(X+dx, Z+dz)] for d, (dx, dz) in DIRV.items() if (X+dx, Z+dz) in tops}
        down = [d for d, v in drop.items() if v >= 1]
        if not down: continue
        ups = [OPP[d] for d in down if drop.get(OPP[d], 0) <= 0]       # uphill side: opposite neighbour not lower (or absent)
        if not ups: continue
        f = max(ups, key=lambda u: drop.get(OPP[u], 0) - drop.get(u, 0)); stairs[(X, int(t) - 1, Z)] = (f, "bottom")
    for pos, st in stairs.items():
        cells[pos] = {"type": "stairs", "facing": st[0], "half": "bottom", "shape": stair_shape(pos, st, stairs)}
    log(f"  heightfield: {len(tops)} columns ({skipped} skipped: field disagrees) from {len({k for _, _, k in claims.values()})} sloped/curved primitives, {len(stairs)} stairs")
    return cells, {"columns": len(tops), "skipped": skipped, "stairs": len(stairs)}

MIRROR = {"east": "west", "west": "east"}
def mirror_shape(s, axis):
    """shape dict mirrored across an x (axis 0) or z (axis 2) plane"""
    if not s: return s
    sw = MIRROR if axis == 0 else {"north": "south", "south": "north"}; s = dict(s); t = s["type"]
    if t == "stairs":
        s["facing"] = sw.get(s["facing"], s["facing"])
        if s["shape"] != "straight": s["shape"] = s["shape"].replace("left", "R").replace("right", "left").replace("R", "right")
    elif t == "vslab": s["align"] = sw.get(s["align"], s["align"])
    elif t in ("wall", "fence"):
        a, b = list(sw); s[a], s[b] = s[b], s[a]
    return s

def _mirror_plane(occ, axis):
    """best mirror plane c2 (plane at c2/2 block units) near the middle of `axis`, by occupancy IoU"""
    n = occ.shape[axis]; best = (0.0, n)
    for c2 in range(n - 6, n + 7):
        idx = c2 - 1 - np.arange(n); ok = (idx >= 0) & (idx < n)
        if ok.sum() < 2: continue
        a = np.take(occ, np.flatnonzero(ok), axis); b = np.take(occ, idx[ok], axis)
        v = (a & b).sum() / max((a | b).sum(), 1)
        if v > best[0]: best = (float(v), c2)
    return best

def _reflect(occ, axis, c2):
    """occ reflected across the plane c2/2 on `axis`; cells whose mirror falls outside the grid read as empty"""
    n = occ.shape[axis]; idx = c2 - 1 - np.arange(n); ok = (idx >= 0) & (idx < n)
    src = np.take(occ, np.clip(idx, 0, n - 1), axis)
    mask_shape = [1, 1, 1]; mask_shape[axis] = n
    return src & ok.reshape(mask_shape)

def symmetrise(cells, frac, log=print, organic=False, haiku=None, axes=None):
    """Repair-only mirror symmetry (Opus review, step 3).

    Global IoU is the wrong test (a missing minaret barely moves it) and copying a whole half invents geometry, so:
      * organic subjects are skipped; only the x axis is considered for structures (z mirroring off unless
        settings.sym_z); a Haiku parts-list tag "symmetry": "asymmetric" vetoes x (Haiku never forces mirroring)
      * disagreement = occ XOR reflect(occ); the model counts as mirror-symmetric only if NO 26-connected
        disagreement component exceeds max(4, 0.2% of the occupied cells) and none spans more than 3 blocks on any axis
      * if it is, only those small disagreement blobs are repaired (fill the missing twin or delete the stray cell,
        decided by the regularised field `frac` of the pair); matching cells are never touched."""
    have = np.zeros(frac.shape, bool)
    for k in cells: have[k] = True
    info = {}
    if organic:
        info["skipped"] = "organic"; log(f"  symmetry: {info}"); return cells, info
    if axes is None: axes = (0, 2) if current().settings.sym_z else (0,)
    for axis in axes:
        key = "xz"[axis // 2]
        v, c2 = _mirror_plane(have, axis); rec = {"iou": round(v, 3), "plane": c2 / 2}
        info[key] = rec
        if axis == 0 and (haiku or "").lower() == "asymmetric":
            rec["vetoed"] = "parts_list symmetry=asymmetric"; continue
        R = _reflect(have, axis, c2); D = have ^ R
        thr = max(4, int(0.002 * have.sum()))
        lab, k = ndimage.label(D, np.ones((3, 3, 3)))
        sizes = np.bincount(lab.ravel())[1:] if k else np.zeros(0, int)
        spans = [max(s.stop - s.start for s in sl) for sl in ndimage.find_objects(lab)] if k else []
        rec.update({"disagree_cells": int(D.sum()), "components": int(k), "largest": int(sizes.max()) if k else 0,
                    "largest_span": int(max(spans)) if spans else 0, "thr": thr})
        if k and (sizes.max() > thr or max(spans) > 3):
            rec["applied"] = None; rec["reason"] = "asymmetric (large disagreement)"; continue
        if not k:
            rec["applied"] = "already symmetric"; continue
        n = have.shape[axis]; filled = deleted = 0; new = dict(cells)
        for p in map(tuple, np.argwhere(D & have)):              # occupied cell whose twin is empty (or outside the grid)
            m = list(p); m[axis] = c2 - 1 - p[axis]; m = tuple(m)
            inside = 0 <= m[axis] < n
            pair = (frac[p] + (frac[m] if inside else 0.0)) / 2
            if inside and pair >= 0.5:
                if m not in new: new[m] = mirror_shape(cells[p], axis); filled += 1
            else:
                new.pop(p, None); deleted += 1
        cells = new; have = np.zeros(frac.shape, bool)
        for kk in cells: have[kk] = True
        rec["applied"] = f"repaired {filled} filled / {deleted} deleted"
    log(f"  symmetry: {info}")
    return cells, info

def bridge_floating(cells, log=print):
    """post-pass connectivity: a component that does not reach the ground and floats one empty block above the main body
    (a dome cap / spire lifted by a 1-block gap) is bridged by filling that gap; reports anything still floating"""
    if not cells: return cells, {}
    keys = np.array(list(cells.keys())); g = np.zeros(keys.max(0) + 1, bool); g[tuple(keys.T)] = True
    lab, k = ndimage.label(g, np.ones((3, 3, 3)))
    if k <= 1: return cells, {"floating_components": 0, "bridged_cells": 0, "still_floating_cells": 0}
    ground = set(np.unique(lab[:, 0, :])) - {0}
    if not ground: ground = {int(np.bincount(lab.ravel())[1:].argmax()) + 1}
    main = np.isin(lab, list(ground)); bridged = 0; still = 0
    for i in range(1, k + 1):
        if i in ground: continue
        comp = lab == i; pts = np.argwhere(comp); fix = []
        for x, y, z in pts:
            if y >= 2 and not g[x, y-1, z] and main[x, y-2, z]: fix.append((int(x), int(y-1), int(z)))
        if fix:
            for c in fix: cells[c] = None
            bridged += len(fix)
        else: still += int(comp.sum())
    rec = {"floating_components": int(k - len(ground)), "bridged_cells": bridged, "still_floating_cells": still}
    if bridged or still: log(f"  connectivity: {rec}")
    return cells, rec

LINK_MAX = 4.0                                             # blocks: farthest floating piece that is joined back to the body
LINK_MIN_CELLS = 3                                         # smaller floating specks are not linked (no stalks to debris)

def _line(p, q):
    """grid cells strictly between p and q on a straight line"""
    p, q = np.asarray(p, float), np.asarray(q, float); n = int(np.abs(q - p).max())
    return [tuple(int(v) for v in np.round(p + (q - p) * t / n)) for t in range(1, n)]

def link_floating(cells, max_d=None, log=print):
    """thin parts the mesh joins to the body (a lantern's bail and its side wires, a railing post, a spire tip) can come
    apart by a block or two once voxelised. Every floating component within max_d blocks of the body is joined to it by a
    straight run of full blocks, nearest piece first (a joined piece becomes body, so a chain of pieces links up); an
    elongated piece (>= 4 tall) is joined at both ends so it is held, not dangling. Farther pieces stay as they are."""
    max_d = LINK_MAX if max_d is None else max_d
    rec = {"linked_components": 0, "link_cells": 0, "unlinked_components": 0}
    if not cells or max_d <= 0: return cells, rec
    keys = np.array(list(cells.keys())); g = np.zeros(keys.max(0) + 1, bool); g[tuple(keys.T)] = True
    lab, k = ndimage.label(g, np.ones((3, 3, 3)))
    if k <= 1: return cells, rec
    ground = set(np.unique(lab[:, 0, :])) - {0}
    if not ground: ground = {int(np.bincount(lab.ravel())[1:].argmax()) + 1}
    main = np.isin(lab, sorted(ground)); sz = np.bincount(lab.ravel())
    pending = [i for i in range(1, k + 1) if i not in ground and sz[i] >= LINK_MIN_CELLS]   # a 1-2 cell speck would grow a stalk
    for _ in range(64):
        if not pending: break
        dt, ind = ndimage.distance_transform_edt(~main, return_indices=True)
        dmin = dict(zip(pending, map(float, ndimage.minimum(dt, lab, pending))))
        best = min(pending, key=lambda i: (dmin[i], i))
        if dmin[best] > max_d: break
        comp = lab == best; pts = np.argwhere(comp); dd = dt[comp]
        anchors = [pts[int(dd.argmin())]]; ys = pts[:, 1]; span = int(ys.max() - ys.min()) + 1
        if span >= 4:
            far = np.abs(ys - anchors[0][1]) >= span / 2.0
            if far.any():
                j = int(np.argmin(np.where(far, dd, np.inf)))
                if dd[j] <= max_d: anchors.append(pts[j])
        for p in anchors:
            for c in _line(p, ind[:, p[0], p[1], p[2]]):
                if not g[c]: cells[c] = None; g[c] = True; main[c] = True; rec["link_cells"] += 1
        main |= comp; pending.remove(best); rec["linked_components"] += 1
    rec["unlinked_components"] = len(pending)
    if rec["linked_components"]: log(f"  linked floating pieces: {rec}")
    return cells, rec

def sturdy_face(s, toward):
    """does a neighbour with shape s present a full face toward direction `toward` (from the neighbour's point of view)?"""
    if s is None: return True
    t = s["type"]
    if t == "stairs": return s["facing"] == toward and s["shape"] in ("straight", "inner_left", "inner_right")
    if t == "vslab": return s["align"] == toward
    return False

def prune_slivers(cells):
    """walls/fences glued to a solid neighbour (full block, slab, stair) are mesh slivers (a bulge left outside the snapped wall), not posts:
    drop them unless they belong to a horizontal run of walls/fences (a vertical stack glued to a wall is a pilaster sliver)"""
    drop = []
    for (x, y, z), s in cells.items():
        if not s or s["type"] not in ("wall", "fence"): continue
        nbs = [(x+dx, y, z+dz) for dx, dz in DIRV.values()]
        glued = any(nb in cells and (cells[nb] is None or cells[nb]["type"] not in ("wall", "fence")) for nb in nbs)
        run = any(isinstance(cells.get(nb), dict) and cells[nb]["type"] == s["type"] for nb in nbs)
        if glued and not run: drop.append((x, y, z))
    for k in drop: del cells[k]
    return cells

def connect(cells):
    """Minecraft auto-connection for walls and fences (and the wall post / tall-arm rules)"""
    for (x, y, z), s in cells.items():
        if not s or s["type"] not in ("wall", "fence"): continue
        for d in SIDES:
            dx, dz = DIRV[d]; nb = (x+dx, y, z+dz); c = False
            if nb in cells:
                n = cells[nb]
                c = (n is not None and n["type"] == s["type"]) or sturdy_face(n, OPP[d])
            if s["type"] == "fence": s[d] = c
            else: s[d] = "low" if c else "none"
    for (x, y, z), s in cells.items():
        if not s or s["type"] != "wall": continue
        above = cells.get((x, y+1, z), "air"); conn = [d for d in SIDES if s[d] != "none"]
        straight = len(conn) == 2 and OPP[conn[0]] == conn[1]
        post_above = isinstance(above, dict) and above["type"] == "wall" and above.get("up")
        s["up"] = bool(not straight or post_above or (above is None))
        for d in conn:
            if above is None or (isinstance(above, dict) and above["type"] == "wall" and above.get(d, "none") != "none"): s[d] = "tall"
    return cells

# ---------------------------------------------------------------- metrics
def raster_model(cells, size, R):
    W, H, D = size; G = np.zeros((W*R, H*R, D*R), bool); cache = {}
    for (x, y, z), s in cells.items():
        k = json.dumps(s, sort_keys=True)
        if k not in cache: cache[k] = raster(boxes01(s), R) >= 0.5
        G[x*R:(x+1)*R, y*R:(y+1)*R, z*R:(z+1)*R] |= cache[k]
    return G

def surface_cells(G):
    return G & ~ndimage.binary_erosion(np.pad(G, 1))[1:-1, 1:-1, 1:-1]

def chamfer(A_pts, B_pts):
    """mean / p90 symmetric surface distance between two point sets (same units)"""
    da = cKDTree(B_pts).query(A_pts)[0]; db = cKDTree(A_pts).query(B_pts)[0]
    return {"mesh_to_model_mean": round(float(da.mean()), 3), "mesh_to_model_p90": round(float(np.percentile(da, 90)), 3),
            "model_to_mesh_mean": round(float(db.mean()), 3), "model_to_mesh_p90": round(float(np.percentile(db, 90)), 3)}

def iou(a, b): return float((a & b).sum() / max((a | b).sum(), 1))

# ---------------------------------------------------------------- main
def speck_filter(m):
    """drop connected components whose bbox is < 2% of the subject bbox in BOTH width and height (paint specks, stray
    marks); thin-but-long parts (minarets, spires, turret shafts) are long on one axis and survive"""
    m = ndimage.binary_fill_holes(m)
    lab, k = ndimage.label(m, np.ones((3, 3)))
    if k <= 1: return m
    ys, xs = np.nonzero(m); H = ys.max() - ys.min() + 1; W = xs.max() - xs.min() + 1
    keep = np.zeros(k + 1, bool)
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        keep[i] = not (h < 0.02*H and w < 0.02*W)
    return keep[lab]

def bbox_wh(m):
    ys, xs = np.nonzero(m)
    return (xs.max() - xs.min() + 1), (ys.max() - ys.min() + 1)

def mesh_silhouette(mesh, axes, px):
    """filled orthographic silhouette of the mesh: vertex coordinates `axes` = (u, v) -> image (col, row) with v up,
    rasterised at about `px` pixels along the longer side (same pixel scale as the drawing it is compared with)"""
    from PIL import Image, ImageDraw
    V = mesh.vertices[:, list(axes)]; lo, hi = V.min(0), V.max(0); s = (px - 1) / max((hi - lo).max(), 1e-9)
    P = (V - lo) * s; P[:, 1] = (hi[1] - lo[1]) * s - P[:, 1]
    W, H = int(np.ceil((hi[0] - lo[0]) * s)) + 1, int(np.ceil((hi[1] - lo[1]) * s)) + 1
    im = Image.new("1", (W, H), 0); dr = ImageDraw.Draw(im)
    for f in P[mesh.faces]: dr.polygon([tuple(p) for p in f], fill=1, outline=1)
    return np.asarray(im, bool)

def mesh_mask_of(sil, key):
    """the mesh silhouette through the SAME operator as the drawing: drawn as a flat grey figure on a white panel (10%
    margin) and passed to ortho_carve.mask_of (rembg + non-white closing / 9x9 opening / component rules), so whatever that
    operator trims from a drawing (thin side protrusions, ground lines) is trimmed from the mesh too"""
    import hashlib
    from . import ortho_carve
    from PIL import Image
    h, w = sil.shape; p = max(4, int(0.1 * max(h, w)))
    img = np.full((h + 2*p, w + 2*p, 3), 255, np.uint8); img[p:p+h, p:p+w][sil] = (110, 110, 110)
    os.makedirs(_p("out/cache"), exist_ok=True)
    path = _p(f"out/cache/meshsil_{key}_{hashlib.sha1(sil.tobytes()).hexdigest()[:12]}.png")
    if not os.path.exists(path): Image.fromarray(img).save(path)
    return ortho_carve.mask_of(path)[0]

def views_dropped(n):
    p = _p(f"art/final/meta/{n}_views.json")
    return set(json.load(open(p)).get("views_dropped") or []) if os.path.exists(p) else set()

def sheet_aspect_fix(mesh, n, tag, log=print):
    """measure the drawing's proportions against the mesh with ONE silhouette operator: ortho_carve.mask_of + speck_filter
    on the drawing AND on the mesh silhouette (rasterised at the drawing's pixel scale, drawn as a flat figure on white).
    No size-dependent opening (the old r=3% opening erased thin towers / minarets / turrets from the drawing only). Dropped views (meta/NAME_views.json) are never read.

    Default: diagnostic only, returns (1, 1, diag) and leaves the Hyper3D mesh alone. Opt-in settings.aspect_stretch:
    x is stretched only when front and back agree within 5% and |ln k| > 0.10 (clamped to [0.85, 1.18]); z follows the
    top plan under the same gate, or keeps the mesh's own x:z when the top was dropped. Returns (kx, kz, diag)."""
    from . import ortho_carve
    drop = views_dropped(n); diag = {"views_dropped": sorted(drop)}
    def draw(v):
        p = _p(f"ortho/{n}{tag}_{v}.png")
        if v in drop or not os.path.exists(p): return None
        return speck_filter(ortho_carve.mask_of(p)[0])
    def ratio(dm, axes):          # drawing (w/h) / mesh (w/h), mesh rasterised at the drawing's long side
        if dm is None: return None
        w, h = bbox_wh(dm); mm = speck_filter(mesh_mask_of(mesh_silhouette(mesh, axes, max(w, h)), f"{n}{tag}_{axes[0]}{axes[1]}"))
        mw, mh = bbox_wh(mm); return (w / h) / (mw / mh)
    k_front, k_back = ratio(draw("front"), (0, 1)), ratio(draw("back"), (0, 1))
    top = draw("top"); k_top_rel = ratio(top, (0, 2))            # drawing x:z over mesh x:z
    for key, val in (("k_front", k_front), ("k_back", k_back), ("k_top_xz", k_top_rel)):
        diag[key] = None if val is None else round(float(val), 3)
    kx = kz = 1.0; why = "diagnostic only (aspect_stretch off)"
    if current().settings.aspect_stretch:
        why = []
        if k_front is None or k_back is None: why.append("x: front or back missing/dropped")
        elif abs(math.log(k_front / k_back)) > math.log(1.05): why.append(f"x: front {k_front:.3f} / back {k_back:.3f} disagree >5%")
        else:
            k = math.sqrt(k_front * k_back)
            if abs(math.log(k)) > 0.10: kx = float(np.clip(k, 0.85, 1.18)); why.append(f"x stretched {kx:.3f}")
            else: why.append(f"x: |ln {k:.3f}| <= 0.10")
        if k_top_rel is None: kz = kx; why.append("z: top dropped -> keep mesh x:z")
        else:
            kzr = kx / k_top_rel                                  # z so that the plan's x:z matches the drawing
            kz = float(np.clip(kzr, 0.85, 1.18)) if abs(math.log(kzr)) > 0.10 else kx
            why.append(f"z {kz:.3f}")
        why = "; ".join(why)
    diag.update({"applied": [round(kx, 3), round(kz, 3)], "why": why})
    log(f"  drawing proportions: {diag}")
    if (kx, kz) != (1.0, 1.0): mesh.apply_scale([kx, 1.0, kz])
    return kx, kz, diag

def painted_colours(n_stem, mesh_path, ctr, rot, stretch, s, translate, path=None):
    """colour block centres from the painted model (art/<stem>_rendered_toned.json: ortho-painted + toned to the photo, the
    48-grid voxelisation of the same mesh) instead of the raw mesh texture; None if that model does not exist"""
    from . import vox
    path = path or _p(f"art/{n_stem}_rendered_toned.json")
    if not os.path.exists(path): return None
    sc = trimesh.load(mesh_path); m0 = sc.to_geometry() if isinstance(sc, trimesh.Scene) else sc
    d48, occ48, col48, _ = vox.load(path, seed=0)
    p48 = m0.extents.max()/(max(d48["size"]) - 1); o48 = m0.voxelized(p48).transform[:3, 3]
    surf48 = occ48 & ~ndimage.binary_erosion(np.pad(occ48, 1))[1:-1, 1:-1, 1:-1]
    surf48 &= col48.sum(-1) > 0                      # pure black = never painted (unseen in every view): take the nearest painted voxel
    _, si = ndimage.distance_transform_edt(~surf48, return_indices=True)
    w = (ctr - translate)/s; w[:, 0] /= stretch[0]; w[:, 2] /= stretch[1]                     # undo scale, offsets and stretch
    Rm = trimesh.transformations.rotation_matrix(-rot, [0, 1, 0])[:3, :3]; w = w @ Rm.T         # undo the y rotation
    j = np.clip(np.round((w - o48)/p48).astype(int), 0, np.array(occ48.shape) - 1)
    k = si[:, j[:, 0], j[:, 1], j[:, 2]]
    return col48[k[0], k[1], k[2]].astype(float)

MC_BASE_Y = -60.0                                     # paste height of the build's y=0 (superflat)
H_WORLD = min(320.0, 319.0 - MC_BASE_Y - 2.0)         # Minecraft Java build limit y <= 319, 2 rows margin
SCALE_MAX_FOOT = 128.0                                # longest horizontal side in blocks
SCALE_MAX_CELLS = 1.5e6                               # bounding-box cells X*Y*Z
SCALE_MAX_FILLED = 3e5                                # estimated filled cells f*X*Y*Z (~2 KB per cell downstream)
MIN_FEATURE_BLOCKS = 2.0                              # the thinnest constant-width shaft must be at least this wide
HAIKU_MIN_CONF = 0.4
SHAFT_WORDS = r"\b(minaret|turret|shaft|tower|belfry)\b"     # constant-width shafts; spires / masts / antennas taper (excluded)


def max_height_blocks():
    """height ceiling in blocks: settings.max_height_m, never above the world build height"""
    return min(float(current().settings.max_height_m), H_WORLD)


def thinnest_part(P):
    """(part_id, width fraction of the subject's front photo span) for the thinnest constant-width shaft, else None.
    Spires, masts, antennas, needles and chimneys are excluded (they taper or are specks); boxes under 0.02 of the photo are
    ignored as mislabelled; f is clamped to >= 0.04."""
    import re as _re
    from . import parts_list as PL
    parts = list(PL.iter_parts(P or {}))
    boxed = [p for p in parts if isinstance(p.get("photo_box"), (list, tuple)) and len(p["photo_box"]) == 4]
    if not boxed: return None
    masses = [p for p in boxed if p.get("kind") == "mass"] or boxed
    x0 = min(p["photo_box"][0] for p in masses); x1 = max(p["photo_box"][2] for p in masses)
    span = max(1e-3, x1 - x0)
    cand = []
    for p in boxed:
        if p["type"] in ("spire", "chimney", "pinnacle"): continue
        txt = (p["id"] + " " + (p.get("notes") or "")).lower().replace("_", " ")
        if _re.search(r"\b(spire|mast|antenna|needle|chimney|finial|column)\b", p["id"].lower().replace("_", " ")): continue
        if p["type"] == "tower" or (p.get("kind") == "mass" and _re.search(SHAFT_WORDS, txt)):
            b = p["photo_box"]; w = float(b[2]) - float(b[0]); h = float(b[3]) - float(b[1])
            if w >= 0.02 and h >= 1.5 * w: cand.append((max(0.04, w / span), p["id"]))
    if not cand: return None
    f, pid = min(cand); return pid, round(f, 4)


def fill_fraction(mesh, n=64):
    """solid fraction of the mesh's bounding box, voxelised on an anisotropic n^3 grid over the bbox (a tall thin tower keeps
    a resolved footprint; volume fraction is invariant under per-axis scaling; coarse cells over-count, which is safe)"""
    m = mesh.copy(); ext = np.maximum(m.extents, 1e-6)
    m.apply_translation(-m.bounds[0])
    m.vertices = m.vertices / ext * (n - 1)
    try: G = m.voxelized(1.0).fill().matrix
    except Exception: G = m.voxelized(1.0).matrix
    return float(G.sum()) / max(1, G.size)


def scale_ceilings(ext, bpm=1.0, fill=None):
    """blocks-per-unit ceilings {name: s}: height, footprint, bbox cells, estimated filled cells"""
    X, V, Z = (max(1e-6, float(e)) for e in ext); Hh = max(X, Z)
    c = {"height": (max_height_blocks() - 1) / V, "footprint": SCALE_MAX_FOOT / Hh, "bbox": (SCALE_MAX_CELLS / (X * V * Z)) ** (1 / 3.0)}
    # height: (max - 1) because the grid is ceil(extent) + 1 rows
    if fill: c["filled"] = (SCALE_MAX_FILLED / (max(1e-4, fill) * X * V * Z)) ** (1 / 3.0)
    return {kk: v / bpm for kk, v in c.items()}


def load_scale(n, mesh_ext, bpm=1.0, fill=None):
    """metres per mesh unit (1 block = 1 m at bpm 1). Mesh frame: facade on +z, so the front width is x (mesh_ext[0]).
       1. the parts list's size_estimate with confidence >= 0.4: height (s_h = h/V) preferred; with both, s_h unless s_h and
          s_w = w/X differ by > 1.5x, then the one nearer the default rule; width alone only for subjects wider than tall
       2. the default rule (s = min(40/H, 64/V), floor min(56/H, 24/V) when under 24 tall); low-confidence estimates fall here
       then the minimum-feature floor (thinnest constant-width shaft >= MIN_FEATURE_BLOCKS, at most 2x the scale) and the
       ceilings s = min(s_floor, s_H, s_F, s_B, s_N): height (settings.max_height_m), footprint 128 / max(x, z),
       bbox cbrt(1.5e6 / XVZ) and filled cells cbrt(3e5 / (f XVZ)), f = fill_fraction(); `binding` names the ceiling that won."""
    X, V, Z = float(mesh_ext[0]), float(mesh_ext[1]), float(mesh_ext[2]); H = max(X, Z)
    def apply_ceil(sc, s):
        cs = scale_ceilings(mesh_ext, bpm, fill); name = min(cs, key=cs.get)
        sc["ceilings_blocks"] = {kk: round(v * bpm * (V if kk == "height" else H if kk == "footprint" else 1), 3) for kk, v in cs.items()}
        sc["ceilings_s"] = {kk: round(v, 5) for kk, v in cs.items()}
        sc["binding"] = name if s > cs[name] else None
        if s > cs[name]: s = cs[name]
        return s, sc["binding"]
    rec = {"H_WORLD": H_WORLD, "max_height_blocks": max_height_blocks(), "f_coarse": None if fill is None else round(fill, 4)}
    P = {}
    pp = _p(f"art/final/meta/{n}_parts.json")
    if os.path.exists(pp):
        try: P = json.load(open(pp))
        except Exception: P = {}
    se = (P or {}).get("size_estimate") or {}
    s_def = min(40.0 / H, 64.0 / V); b_def = "default_40w" if 40.0 / H <= 64.0 / V else "cap_64h"
    if s_def * V < 24.0 and s_def * H < 56.0: s_def = min(56.0 / H, 24.0 / V); b_def = "floor_24h"
    conf = float(se.get("confidence") or 0) if se else 0.0
    s_h = float(se["height_m"]) / V if se.get("height_m") else None
    s_w = float(se["width_m"]) / X if se.get("width_m") else None
    if se and conf < HAIKU_MIN_CONF: s, branch = s_def, b_def + "+haiku_low_conf"
    elif s_h and s_w:
        if max(s_h, s_w) / min(s_h, s_w) <= 1.5: s, branch = s_h, "haiku_height"
        else:
            s, branch = min(((s_h, "haiku_height+conflict"), (s_w, "haiku_width+conflict")), key=lambda t: abs(math.log(t[0] / s_def)))
    elif s_h: s, branch = s_h, "haiku_height"
    elif s_w and V < 0.6 * X: s, branch = s_w, "haiku_width"
    else: s, branch = s_def, b_def
    sc = {"branch": branch, "scale_source": "haiku" if branch.startswith("haiku") else "default", "s_req": s,
          "size_estimate": se or None, "haiku_scales": {"s_h": s_h, "s_w": s_w, "default": round(s_def, 4)}}
    tp = thinnest_part(P) if P and not P.get("organic") else None
    if tp:
        pid, f = tp; need = MIN_FEATURE_BLOCKS / (f * X * bpm)
        sc["thinnest_part"] = {"id": pid, "width_frac": f, "blocks_before": round(f * X * s * bpm, 2)}
        if s < need:
            if need > 2 * s: s = 2 * s; branch += "+min_feature_capped"
            else: s = need; branch += "+min_feature"
    sc["s_floor"] = s
    s, bind = apply_ceil(sc, s)
    if bind: branch += "+ceiling"
    if tp: sc["thinnest_part"]["blocks_after"] = round(tp[1] * X * s * bpm, 2)
    sc.update(rec); sc["est_filled"] = None if fill is None else int(fill * X * V * Z * (s * bpm) ** 3)
    sc.update({"length_m": round(s * H, 2), "height_m": round(s * V, 2), "branch": branch,
               "ceiling": {"max_h": max_height_blocks(), "max_foot": SCALE_MAX_FOOT, "max_cells": SCALE_MAX_CELLS, "max_filled": SCALE_MAX_FILLED},
               "min_feature_blocks": MIN_FEATURE_BLOCKS,
               "source": "load_scale: size_estimate (conf >= 0.4) > default rule, then min-feature floor and the height/footprint/bbox/filled ceilings"})
    return sc, s


def run(n, mesh_path=None, bpm=1.0, R=8, fit=True, tag="shapefit", log=print, height=True, sym=True, sheet=None, facade=True, _fill=None):
    t0 = time.time(); mesh_path = mesh_path or _p(f"out/{n}_lowpoly.glb")
    if not os.path.exists(mesh_path) and os.path.exists(_p(f"art/final/meta/{n}_mesh.json")):   # re-download the recorded mesh (no new generation)
        from . import fal_io
        rec = json.load(open(_p(f"art/final/meta/{n}_mesh.json"))); fal_io.download(rec["url"], mesh_path)
        if rec.get("yaw_deg"): fal_shape.turn_glb(mesh_path, rec["yaw_deg"])   # Tripo meshes are turned into the pipeline frame
    sc = trimesh.load(mesh_path); mesh = sc.to_geometry() if isinstance(sc, trimesh.Scene) else sc
    # 1. orientation: rotate about y so the dominant wall directions are the x/z axes
    fn, fa = mesh.face_normals, mesh.area_faces; vert = np.abs(fn[:, 1]) < 0.3
    th = np.arctan2(fn[vert, 2], fn[vert, 0]); rot = float(np.angle((fa[vert]*np.exp(4j*th)).sum())/4)
    if abs(rot) < math.radians(1): rot = 0.0
    Rm = trimesh.transformations.rotation_matrix(rot, [0, 1, 0]); mesh.apply_transform(Rm)
    # front on +z: image-to-3D models differ in which way they face (Tripo arrives turned -90 by mesh_gen), and feature_detect /
    # the checks look at the front from +z. orient.fit_yaw tries 0 / 90 / 180 / 270 against the front drawing (the other drawings only
    # break a tie); the chosen turn goes into `rot`, so painted_colours / colour_albedo (transform.rotate_y_rad) stay aligned.
    ori = {"yaw": 0, "reason": "orientation step off"}
    if facade:
        from . import orient as facade_orient
        G0 = mesh.voxelized(mesh.extents.max()/95).fill().matrix                  # [x, y, z] in the rotated mesh frame
        drop = views_dropped(n) if sheet else set()
        side = {v: _p(f"ortho/{n}{sheet}_{v}.png") for v in ("right", "back", "left")} if sheet else {}
        side = {v: q for v, q in side.items() if v not in drop and os.path.exists(q)}
        front = _p(f"ortho/{n}{sheet}_front.png") if sheet else None
        ori = facade_orient.fit_yaw(G0, front if front and os.path.exists(front) else None, side, log)
        if ori["yaw"]:
            rot += math.radians(ori["yaw"]); mesh.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ori["yaw"]), [0, 1, 0]))
    aspect_diag = {}
    if sheet: kx, kz, aspect_diag = sheet_aspect_fix(mesh, n, sheet, log); stretch = (kx, kz)
    else: stretch = (1.0, 1.0)
    if current().settings.release_rembg:
        from .common import release_rembg
        release_rembg()                  # the silhouette masks above are done; free the ONNX session before the full-grid passes
    # 2. scale: metres -> blocks
    fill = _fill if _fill is not None else fill_fraction(mesh)
    scale_info, m_per_unit = load_scale(n, mesh.extents, bpm, fill); s = m_per_unit*bpm
    mesh.apply_scale(s); t1 = -mesh.bounds[0] + [1, 0, 1]; mesh.apply_translation(t1)
    log(f"{n}: rotate {math.degrees(rot):.1f} deg, scale branch {scale_info.get('branch')}: {scale_info['length_m']} m -> {s:.2f} blocks per mesh unit, extents {np.round(mesh.extents, 1)} blocks")
    sp, scol, fi = fal_shape.surface_colours(mesh, int(min(400000, 16*mesh.area)), seed=0)
    N = mesh.face_normals[fi]
    prims, rstats, shift = [], {}, np.zeros(3)
    if fit:
        prims = fit_primitives(sp, N, log=log)
        shift = grid_offset(prims, sp); mesh.apply_translation(shift); sp = sp + shift
        for p in prims:
            if p.kind == "plane": p.d = float(p.d + p.n @ shift)
            elif p.kind == "sphere": p.c = p.c + shift
            else: p.c = p.c + shift[[0, 2]]
        prims = [snap(p, sp[p.idx], N[p.idx]) for p in prims]
        for p in prims: orient(p, sp[p.idx], N[p.idx])
        log(f"  grid offset {np.round(shift, 2)}; snapped {sum(p.snap is not None for p in prims)}/{len(prims)}")
    size = tuple(int(math.ceil(v)) + 1 for v in mesh.bounds[1])
    R = adaptive_R(size, R, current().settings.subvoxel_budget)
    log(f"  sub-voxel R={R}, grid {tuple(v*R for v in size)} = {size[0]*size[1]*size[2]*R**3/1e6:.1f}M cells")
    O = mesh_occupancy(mesh, tuple(v*R for v in size), R)
    F, rstats = regularise(O, prims, sp, R, log=log) if fit else (O, {})
    cells, size, frac = match_blocks(F, R)
    scale_info["actual_filled"] = len(cells); scale_info["subvoxel_R"] = R
    est = scale_info.get("est_filled")
    if est and len(cells) > 1.25 * est: log(f"  WARN {n}: filled {len(cells)} > 1.25x the estimate {est} (calibrate fill_fraction)")
    if _fill is None and len(cells) > 1.25 * SCALE_MAX_FILLED:
        f_meas = len(cells) / float(np.prod(mesh.extents) * s ** 3)           # Opus A3 back-check: redo once with the measured fill
        log(f"  {n}: {len(cells)} filled cells over the budget: refitting with the measured fill {f_meas:.4f}")
        del O, F, cells, frac
        return run(n, mesh_path, bpm, 8, fit, tag, log, height, sym, sheet, facade, _fill=max(f_meas, fill))
    hstats = {}
    if fit:
        if height: cells, hstats = heightfield_pass(cells, frac, prims, sp, N, log=log)
        if sym:
            try:
                from . import parts_list; P = parts_list.load(n) or {}
            except Exception: P = {}
            cells, sym = symmetrise(cells, frac, log=log, organic=bool(P.get("organic")), haiku=P.get("symmetry"))
        else: sym = {}
    cells, conn_rec = bridge_floating(cells, log=log) if fit else (cells, {})
    cells = prune_slivers(cells)
    cells, link_rec = link_floating(cells, log=log) if fit else (cells, {})
    cells = connect(cells)
    # colour: nearest coloured surface sample to the block centre
    keys = np.array(list(cells.keys())); ctr = keys + 0.5
    stem = os.path.basename(mesh_path)[:-4]
    col = painted_colours(stem, mesh_path, ctr, rot, stretch, s, t1 + shift)
    colour_src = _p(f"art/{stem}_rendered_toned.json") if col is not None else "mesh texture"
    if col is None: col = scol[cKDTree(sp).query(ctr)[1]]
    pal, _ = scorer.kmeans_palette(col, k=32); lab = ((col[:, None]-pal[None])**2).sum(-1).argmin(1)
    pk = [f"c{i}" for i in range(len(pal))]
    vox = []
    for (x, y, z), l in zip(map(tuple, keys), lab):
        v = {"x": int(x), "y": int(y), "z": int(z), "c": pk[l]}; sh = cells[(x, y, z)]
        if sh: v["s"] = sh
        vox.append(v)
    d = {"name": f"{n}_{tag}", "size": list(map(int, size)), "camera": {"azim": 35, "elev": 20},
         "palette": {k: "#%02x%02x%02x" % tuple(np.clip(c, 0, 255).astype(int)) for k, c in zip(pk, pal)}, "voxels": vox,
         "scale": {"blocks_per_metre": bpm, **scale_info}, "colour_source": colour_src, "orientation": ori, "transform": {"rotate_y_rad": rot, "drawing_stretch_xz": stretch, "scale": s, "translate_after_scale": list(map(float, t1 + shift)), "note": "block = (Ry(rot) @ mesh_point)*scale + translate"},
         "format_note": "voxel 's' = shape (absent = full block): slab{size 0.5|0.1875,align} vslab{size,axis,align} stairs{facing,half,shape} "
                        "wall{north..west: none|low|tall, up} fence{north..west: bool}; geometry = vanilla models (shape_fit.boxes01)"}
    open(_p(f"art/{n}_{tag}.json"), "w").write(json.dumps(d))
    stale = _p(f"art/{n}_{tag}_uncarved.json")     # stages.stage_carve re-reads this copy; a fresh fit makes it stale
    if os.path.exists(stale): os.remove(stale)
    # metrics: everything in metres (blocks / bpm)
    G = raster_model(cells, size, R); Gs = np.argwhere(surface_cells(G))/R
    cnt = {}
    for sh in cells.values():
        k = "full" if sh is None else sh["type"] + ("" if sh["type"] not in ("slab", "vslab") else ("_half" if sh["size"] == 0.5 else "_quarter")) \
            + ("" if sh["type"] != "stairs" else ("" if sh["shape"] == "straight" else "_corner"))
        cnt[k] = cnt.get(k, 0) + 1
    rep = {"name": n, "tag": tag, "fit": fit, "size_blocks": list(map(int, size)), "blocks": len(cells), "by_shape": cnt,
           "pct_shaped": round(100*sum(v for k, v in cnt.items() if k != "full")/len(cells), 1),
           "occupancy_iou_vs_mesh": round(iou(G, O[:G.shape[0], :G.shape[1], :G.shape[2]]), 3),
           "occupancy_iou_vs_regularised": round(iou(G, F[:G.shape[0], :G.shape[1], :G.shape[2]]), 3),
           "surface_distance_m_vs_mesh": {k: round(v/bpm, 3) for k, v in chamfer(sp[np.random.default_rng(0).choice(len(sp), min(60000, len(sp)), replace=False)], Gs).items()},
           "regularise": rstats, "heightfield": hstats, "symmetry": sym, "connectivity": conn_rec, "links": link_rec, "scale_branch": scale_info.get("branch"), "subvoxel_R": R, "aspect": aspect_diag, "primitives": [p.desc() | {"support_pts": int(len(p.idx))} for p in prims], "seconds": round(time.time() - t0, 1)}
    json.dump(rep, open(_p(f"out/{n}_{tag}_report.json"), "w"), indent=1)
    log(f"  {len(cells)} blocks, size {size}, shaped {rep['pct_shaped']}%: {cnt}")
    log(f"  IoU vs mesh {rep['occupancy_iou_vs_mesh']}, surface distance (m) {rep['surface_distance_m_vs_mesh']}  [{rep['seconds']}s]")
    return d, rep
