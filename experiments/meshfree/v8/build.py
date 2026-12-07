#!/usr/bin/env python3
"""v8 = v6 + look-neutral v7 changes (hollow shell, colour islands, missing-view handling) + cleanliness-gated thin fill / fragment rescue.
v6 combined: router (organic vs building) -> animals: SmL (Sonnet parts + shape matching + LLM colours);
buildings: checks -> pass: B path (no LLM) | flagged: v5 gated shapes; both paths get r4 thin add-back + fragment cleanup.
Every stage is captured (block grids + region masks) into results/<subj>__V8/stages.npz for the pass renders."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, importlib.util
import numpy as np
from scipy import ndimage
from skimage import color as skc, measure
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, f"{MFROOT}/v4")
import lib, parts4
sys.path.insert(0, f"{MFROOT}/v8"); import extras  # noqa: registers free extra subjects
def _load(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
v5 = _load("v5b", f"{MFROOT}/v5/build.py"); v4b = v5.v4b
R = 3; V8 = f"{MFROOT}/v8"
THR = {"route_rect_building": 0.37, "route_rect_animal": 0.27, "pair_iou": 0.80, "pair_area": 0.04, "ghost_frac": 0.03,
       "thin_cov": 0.60, "thin_min_px_blocks2": 4, "hole_min_blocks2": 4, "frag_frac": 0.005, "frag_min": 4,
       "parts_empty_min_blocks": 8, "clean_tol": 0.03, "rescue_fragments": False, "mirror_sym": 0.90, "shell": 2}
projZ, projX = v5.projZ, v5.projX

# ------------------------------------------------------------------ router
def rectilinearity(V):
    """share of the silhouette outline (polygon-simplified) running axis-aligned: buildings ~0.4-0.8, animals ~0.1-0.25"""
    out = {}
    for v in ("front", "right", "back", "left"):
        if v not in V: continue
        m = V[v]["mask"]; h, w = m.shape
        c = max(measure.find_contours(np.pad(m, 1).astype(float), 0.5), key=len)
        poly = measure.approximate_polygon(c, tolerance=0.01 * max(h, w)); seg = np.diff(poly, axis=0)
        L = np.hypot(*seg.T); ang = np.degrees(np.arctan2(seg[:, 0], seg[:, 1])) % 90
        out[v] = float(L[np.minimum(ang, 90 - ang) < 6].sum() / max(L.sum(), 1e-6))
    return out

def route(subj, V):
    rl = rectilinearity(V); score = float(np.mean(list(rl.values())))
    info = {"rectilinearity": round(score, 3), "per_view": {k: round(v, 3) for k, v in rl.items()}}
    if score >= THR["route_rect_building"]: info.update(route="building", why=f"outline rectilinearity {score:.2f} >= {THR['route_rect_building']}")
    elif score <= THR["route_rect_animal"]: info.update(route="animal", why=f"outline rectilinearity {score:.2f} <= {THR['route_rect_animal']}")
    elif lib.SUBJECTS[subj].get("offline") and cached_ask(subj) is None:   # no cached parts and no new LLM spend allowed
        mid = (THR["route_rect_building"] + THR["route_rect_animal"]) / 2
        info.update(route="building" if score >= mid else "animal", why=f"ambiguous rectilinearity {score:.2f}; NO cached parts -> midpoint {mid:.2f} fallback (LLM would be asked)", llm_for_route="skipped (offline)")
    else:   # ambiguous: fold into the parts call (needed anyway on most such subjects): roof/window/door roles => building
        W, H, D = lib.block_dims(V, False); sj = PARTS_ALIAS.get(subj, subj); a = parts4.ask(sj, W, H, D, "sonnet2") or parts4.ask(sj, W, H, D, "sonnet")
        P = a["spec"]["parts"]; arch = sum(p.get("role") in ("roof", "window", "door") for p in P) / max(len(P), 1)
        info.update(route="building" if arch >= 0.15 else "animal", why=f"ambiguous rectilinearity {score:.2f}; LLM parts roof/window/door share {arch:.2f}", llm_for_route=True)
    return info

# ------------------------------------------------------------------ helpers
def blocks(occ, W, H, D, thr=0.5):
    return occ.reshape(W, R, H, R, D, R).mean((1, 3, 5)) >= thr
def bmask(m, W, H, D): return blocks(m, W, H, D, 0.34)

def thin_addback(occ, Bv, sub, M, T, W, H, D):
    """r4 broader add-back. b1: silhouette pixels missed in BOTH axis views -> carve+depth voxels there;
    b2: remaining missed pixels touching the model -> extend the nearest covered pixel's depth column; all clipped to the
    trusted silhouettes and kept out of LLM subtract regions. Returns (b1 mask, b2 mask)."""
    Hs = H * R; r = Hs - 1 - np.arange(Hs)
    Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left"))
    exact = Zs[r].T[:, :, None] & Xs[r][None]
    def miss(s, p):
        m = s & ~p; lab, k = ndimage.label(m); sz = np.bincount(lab.ravel()); sz[0] = 0
        return np.isin(lab, np.nonzero(sz >= R * R)[0])
    mz, mx = miss(Zs, projZ(occ)), miss(Xs, projX(occ))
    b1 = Bv & exact & (mz[r].T[:, :, None] & mx[r][None]) & ~occ & ~sub
    lab, k = ndimage.label(b1); sz = np.bincount(lab.ravel()); sz[0] = 0; b1 = np.isin(lab, np.nonzero(sz >= 2 * R ** 3)[0])
    cur = occ | b1; b2 = np.zeros_like(occ)
    for axis, s_ in (("z", Zs), ("x", Xs)):
        p = projZ(cur | b2) if axis == "z" else projX(cur | b2); m = s_ & ~p
        lab2, k2 = ndimage.label(m); touch = np.unique(lab2[ndimage.binary_dilation(p, iterations=2) & m]); touch = touch[touch > 0]
        sz2 = np.bincount(lab2.ravel()); m = np.isin(lab2, touch) & np.isin(lab2, np.nonzero(sz2 >= R * R)[0])
        if m.any(): b2 |= v5.extend_nearest(cur | b2, m, axis, exact)
    b2 &= ~sub & ~cur
    return b1, b2

def drop_fragments(B):
    lab, k = ndimage.label(B); sz = np.bincount(lab.ravel()); sz[0] = 0
    if k == 0: return B, np.zeros_like(B)
    keep = sz >= max(THR["frag_min"], THR["frag_frac"] * sz.max()); keep[0] = False
    K = keep[lab]; return K, B & ~K

def llm_lab(p):
    h = p.get("colour", "#888888")
    try: rgb = [int(h[q:q + 2], 16) for q in (1, 3, 5)]
    except Exception: rgb = [136, 136, 136]
    return skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0]

def part_ids(pid, W, H, D):
    _, ind = ndimage.distance_transform_edt(pid < 0, return_indices=True); pf = pid[tuple(ind)]
    Pb = pf.reshape(W, R, H, R, D, R).transpose(0, 2, 4, 1, 3, 5).reshape(W, H, D, -1)
    return np.apply_along_axis(lambda v: np.bincount(v).argmax(), 3, Pb)

PARTS_ALIAS = {}   # sheet-test subjects reuse the cached Sonnet parts of the same object (no new LLM call)
def cached_ask(subj):
    """cache-only parts lookup (never calls the LLM)"""
    sj = PARTS_ALIAS.get(subj, subj)
    for p in (f"{lib.V2}/cache/parts_sonnet_{sj}.json", f"{MFROOT}/v4/cache/parts_sonnet_{sj}.json"):
        if os.path.exists(p): return p
    return None

def load_parts(subj, W, H, D, M, T):
    subj = PARTS_ALIAS.get(subj, subj)
    a = parts4.ask(subj, W, H, D, "sonnet2") or parts4.ask(subj, W, H, D, "sonnet")
    parts = a["spec"]["parts"]; W0, H0, D0 = a["dims"]; po, pid, sub, _ = v4b.raster_all(parts, W0, H0, D0)
    if [W0, H0, D0] != [W, H, D]:
        sh = (W * R, H * R, D * R); po, pid, sub = v4b.stretch(po, sh), v4b.stretch(pid, sh), v4b.stretch(sub, sh)
    return a, parts, po, pid, sub

# ------------------------------------------------------------------ checks (retuned pair check)
def check_pairs(M, W, H, D):
    out = {}; reg = np.zeros((W * R, H * R, D * R), bool); per = {}
    for a, b, ax in (("front", "back", "z"), ("right", "left", "x")):
        if b not in M: out[f"{a}/{b}"] = {"iou": None, "area": None, "fired": False, "note": f"no {b} view"}; continue
        j = lib.iou(M[a], M[b]); x = ndimage.binary_opening(M[a] ^ M[b], np.ones((R, R)))
        area = float(x.sum() / max((M[a] | M[b]).sum(), 1))
        fired = j < THR["pair_iou"] and area >= THR["pair_area"]
        out[f"{a}/{b}"] = {"iou": round(j, 3), "area": round(area, 3), "fired": bool(fired)}
        if fired:
            x = ndimage.binary_dilation(x, iterations=R); rv = v5.ray_vol(x if ax == "z" else None, x if ax == "x" else None, H, W, D)
            reg |= rv; per[f"{a}/{b}"] = rv
    return out, reg, per

def building_checks(M, V, W, H, D, base, checks, st):
    T = []
    for a_, b_ in (("front", "back"), ("right", "left")):
        if b_ not in M: T.append(a_); continue
        if lib.iou(M[a_], M[b_]) >= 0.85: T += [a_, b_]
        else:
            p = projZ(base) if a_ == "front" else projX(base); T.append(a_ if lib.iou(M[a_], p) >= lib.iou(M[b_], p) else b_)
    cb, reg_b, per_b = check_pairs(M, W, H, D)
    for k, rv in per_b.items(): st["reg_b_" + k.replace("/", "_")] = bmask(rv, W, H, D)
    ca, reg_a = v5.check_ghosts(M, T, W, H, D, base)
    cc, reg_c, miss_c = v5.check_thin(M, T, W, H, D, base)
    cd, reg_d = v5.check_holes(V, M, W, H, D)
    checks["a_ghost_grid"] = {"value": ca["voxels_pct"] / 100, "thr": THR["ghost_frac"], "fired": ca["fired"], "rows_pct": ca["ambiguous_rows_pct"]}
    for k, c in cb.items(): checks[f"b_{k}"] = {"value": c["iou"], "area": c["area"], "thr": f"IoU<{THR['pair_iou']} & area>={THR['pair_area']}", "fired": c["fired"], **({"note": c["note"]} if "note" in c else {})}
    checks["c_thin"] = {"value": round(cc["missed_px"] / R**2, 1), "of": round(cc["thin_px"] / R**2, 1), "thr": f">= {THR['thin_min_px_blocks2']} blocks^2 of thin features <{int(THR['thin_cov']*100)}% supported", "fired": cc["fired"]}
    checks["d_one_view_holes"] = {"value": round(cd["one_view_hole_px"] / R**2, 1), "thr": f">= {THR['hole_min_blocks2']} blocks^2", "fired": cd["fired"]}
    st["reg_a"], st["reg_b"], st["reg_c"], st["reg_d"] = (bmask(x, W, H, D) for x in (reg_a, reg_b, reg_c, reg_d))
    return T, {"a": reg_a, "b": reg_b, "d": reg_d}, None


# ================================================================== v7 additions
def to_blocks_nodebris(occ, M, W, H, D, R, thr=0.5, fallback=None):
    """lib.to_blocks without its silent debris drop (fragments are handled by keep_or_bridge with a silhouette test)"""
    F = occ.reshape(W, R, H, R, D, R).mean((1, 3, 5)); B = F >= thr; added = 0
    if fallback is not None:
        Fh = fallback.reshape(W, R, H, R, D, R).mean((1, 3, 5)); F = np.where(F > 0, F + 1.0, Fh * 0.5)
    r = H - 1 - np.arange(H)
    for v, shape, ax in [("front", (H, W), 2), ("back", (H, W), 2), ("right", (H, D), 0), ("left", (H, D), 0)]:
        if v not in M: continue
        S = lib.rs(M[v], shape, 0.35)[r]; S = S.T if ax == 2 else S
        if ax == 2:
            need = S & ~B.any(2); fx = F.argmax(2); ok = need & (F.max(2) > 0); xs, ys = np.nonzero(ok); B[xs, ys, fx[xs, ys]] = True; added += len(xs)
        else:
            need = S & ~B.any(0); fz = F.argmax(0); ok = need & (F.max(0) > 0); ys, zs = np.nonzero(ok); B[fz[ys, zs], ys, zs] = True; added += len(ys)
    return B, added

def block_sils(M, T, W, H, D):
    """drawing silhouettes at block resolution in object frame: Zb[x,y] (front/back union of trusted), Xb[y,z]"""
    Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left")); r = H - 1 - np.arange(H)
    Zb = lib.rs(Zs, (H, W), 0.35)[r].T; Xb = lib.rs(Xs, (H, D), 0.35)[r]
    return Zb, Xb

def keep_or_bridge(B, M, T, W, H, D):
    """fragments: a small piece is TRUE NOISE only if it adds nothing to the drawn silhouettes (its block projection is already
    covered by the rest, or lies outside the drawing). Pieces that fill drawn silhouette pixels are kept and bridged to the
    nearest body voxel with a straight block line."""
    lab, k = ndimage.label(B); sz = np.bincount(lab.ravel()); sz[0] = 0
    if k <= 1: return B, np.zeros_like(B), np.zeros_like(B), 0
    small = np.nonzero((sz < max(THR["frag_min"], THR["frag_frac"] * sz.max())) & (np.arange(len(sz)) > 0))[0]
    if not len(small): return B, np.zeros_like(B), np.zeros_like(B), 0
    Zb, Xb = block_sils(M, T, W, H, D); main = lab == sz.argmax()
    out = B.copy(); dropped = np.zeros_like(B); bridge = np.zeros_like(B); kept = 0
    for i in small:
        pc = lab == i; rest = out & ~pc
        uz = pc.any(2) & ~rest.any(2) & Zb; ux = pc.any(0) & ~rest.any(0) & Xb
        uniq = int(uz.sum() + ux.sum()); proj = int(pc.any(2).sum() + pc.any(0).sum())
        if uniq >= max(1, 0.3 * proj):
            kept += 1
            dist, ind = ndimage.distance_transform_edt(~main, return_indices=True)
            pv = np.argwhere(pc); j = dist[tuple(pv.T)].argmin(); a = pv[j]; b = np.array([ind[q][tuple(a)] for q in range(3)])
            n = int(np.abs(b - a).max()) + 1
            for t in np.linspace(0, 1, n): bridge[tuple(np.round(a + t * (b - a)).astype(int))] = True
            main |= pc
        else:
            out &= ~pc; dropped |= pc
    bridge &= ~out; out |= bridge
    return out, dropped, bridge, kept

def thin_fill_from_carve(occ, base, M, T, W, H, D, block_rays=None):
    """per view: drawn structures thinner than 3 blocks that the current model's projection misses get the carve+depth voxels
    on their rays (carve = intersection of all silhouettes, so it is the right depth for a thin part); hole rays excluded"""
    Hs = H * R; add = np.zeros_like(occ); pz, px = projZ(occ), projX(occ)
    for v in T:
        m = M[v]; thin = m & ~ndimage.binary_opening(m, np.ones((3 * R, 3 * R))); thin = ndimage.binary_opening(thin, np.ones((2, 2)))
        z = v in ("front", "back"); p = pz if z else px
        miss = thin & ~p
        if miss.sum() < R * R: continue
        add |= v5.ray_vol(miss if z else None, None if z else miss, H, W, D) & base
    if block_rays is not None: add &= ~block_rays
    return add & ~occ

def proj_match(occ, M, T):
    """IoU of the model projection vs each trusted drawing silhouette (subvoxel frame)"""
    pz, px = projZ(occ), projX(occ); out = {}
    for v in T:
        m = M[v]; p = pz if v in ("front", "back") else px
        out[v] = float((m & p).sum() / max((m | p).sum(), 1))
    return out

def cut_holes(occ, V, M, T, W, H, D):
    """(d) one-view see-through holes: cut the full ray behind every hole pixel of a trusted view, restore voxels whose removal
    would empty a drawn pixel of the perpendicular axis; accept only if mean trusted-view drawing match does not drop."""
    Hs, Ws, Ds = H * R, W * R, D * R; cut = np.zeros_like(occ)
    for v, shp, z in (("front", (Hs, Ws), True), ("back", (Hs, Ws), True), ("right", (Hs, Ds), False), ("left", (Hs, Ds), False)):
        if v not in T or v not in V: continue
        h = lib.rs(V[v]["holes"], shp, 0.5)
        if v in ("back", "right"): h = h[:, ::-1]
        h = ndimage.binary_opening(h, np.ones((R, R)))
        if h.any(): cut |= v5.ray_vol(h if z else None, None if z else h, H, W, D)
    cut &= occ
    if not cut.any(): return occ, cut, None
    Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left"))
    for _ in range(2):
        rest = occ & ~cut
        lz = projZ(occ) & ~projZ(rest) & Zs; lx = projX(occ) & ~projX(rest) & Xs
        # restore what empties a drawn pixel, except pixels that are themselves drawn holes (those are the point)
        cut &= ~v5.ray_vol(lz & ~_holes_img(V, M, T, "z", H, W, D), lx & ~_holes_img(V, M, T, "x", H, W, D), H, W, D)
    before = np.mean(list(proj_match(occ, M, T).values())); after = np.mean(list(proj_match(occ & ~cut, M, T).values()))
    if after + 1e-4 < before: return occ, np.zeros_like(occ), (round(before, 4), round(after, 4), "rejected")
    return occ & ~cut, cut, (round(before, 4), round(after, 4), "accepted")

def _holes_img(V, M, T, axis, H, W, D):
    Hs = H * R; out = np.zeros((Hs, W * R if axis == "z" else D * R), bool)
    for v in (("front", "back") if axis == "z" else ("right", "left")):
        if v not in T or v not in V: continue
        h = lib.rs(V[v]["holes"], out.shape, 0.5)
        if v in ("back", "right"): h = h[:, ::-1]
        out |= h
    return out

def subtract_ok(occ, c, M, T, tol=0.003):
    """v7 subtract guard: an LLM subtract op is applied when removing it is CONSISTENT with every trusted silhouette: the outline
    pixels it would empty are (almost all) pixels the drawings show as empty (crenels, openings) - at most tol of the drawn
    silhouette area may be lost - or it empties no outline pixel at all (interior hollow)."""
    Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left")); rest = occ & ~c
    lz = projZ(occ) & ~projZ(rest); lx = projX(occ) & ~projX(rest)
    bad = (lz & Zs).sum() / max(Zs.sum(), 1) + (lx & Xs).sum() / max(Xs.sum(), 1)
    return bad <= tol, round(float(bad), 4)

def snap_core(po, pid, sub, Zs, Xs, r):
    """v7 extent snap: compare CORE extents (3-block opening of parts and silhouettes, so a bamboo stalk or tail does not stretch
    the body), scale clamped to [0.9, 1.1]; skip within 3%"""
    n3 = 3 * R
    Zc = ndimage.binary_opening(Zs, np.ones((n3, n3))); Xc = ndimage.binary_opening(Xs, np.ones((n3, n3)))
    if not Zc.any() or not Xc.any(): Zc, Xc = Zs, Xs
    tgt = [np.nonzero(Zc.any(0))[0], np.nonzero(Zc.any(1)[r])[0], np.nonzero(Xc.any(0))[0]]
    core = ndimage.binary_opening(po, iterations=R)
    if not core.any(): core = po
    ext = [np.nonzero(core.any(axis=tuple(j for j in range(3) if j != k)))[0] for k in range(3)]
    idx, info = [], []
    for k in range(3):
        n = po.shape[k]; a0, a1 = ext[k][0], ext[k][-1]; t0, t1 = tgt[k][0], tgt[k][-1]
        sc = (t1 - t0) / max(a1 - a0, 1); sc_c = float(np.clip(sc, 0.9, 1.1))
        if abs(sc - 1) <= 0.03 and abs((a0 + a1) - (t0 + t1)) / 2 <= 0.03 * n: idx.append(np.arange(n)); info.append(1.0); continue
        cm, ct = (a0 + a1) / 2, (t0 + t1) / 2
        src = np.clip(np.round(cm + (np.arange(n) - ct) / sc_c), -1, n).astype(int); src[(src < 0) | (src >= n)] = n
        idx.append(src); info.append(round(sc_c, 3))
    def ap(a, fill):
        a2 = np.pad(a, [(0, 1)] * 3, constant_values=fill); return a2[idx[0]][:, idx[1]][:, :, idx[2]]
    return ap(po, False), ap(pid, -1), ap(sub, False), info

def smooth_islands(B, blk, ids, bpid, parts, max_island=2):
    """colour noise: 6-connected same-block islands of <= max_island blocks inside one part (or the whole model without parts)
    take the majority block of their same-part 26-neighbours; window/door parts and glass are left alone"""
    changed = 0; out = blk.copy(); glass = np.array(["glass" in i for i in ids])
    prot = set(i for i, p in enumerate(parts or []) if p.get("role") in ("window", "door"))
    pad_b = np.pad(B, 1); pad_k = np.pad(out, 1, constant_values=-1); pad_p = np.pad(bpid, 1, constant_values=-2)
    for b in np.unique(out[B]):
        if b < 0 or glass[b]: continue
        lab, k = ndimage.label(B & (out == b)); sz = np.bincount(lab.ravel())
        for i in np.nonzero((sz <= max_island) & (np.arange(len(sz)) > 0))[0]:
            vox = np.argwhere(lab == i)
            if bpid[tuple(vox[0])] in prot: continue
            votes = []
            for x, y, z in vox:
                nb_k = pad_k[x:x + 3, y:y + 3, z:z + 3]; nb_p = pad_p[x:x + 3, y:y + 3, z:z + 3]
                sel = (nb_k >= 0) & (nb_k != b) & (nb_p == bpid[x, y, z]); votes += list(nb_k[sel])
            if len(votes) >= 4:
                w = np.bincount(votes).argmax()
                if not glass[w]:
                    for x, y, z in vox: out[x, y, z] = w
                    changed += len(vox)
    return out, changed

def hollow_shell(B, shell=2):
    """invisible interior: blocks more than `shell` blocks inside the surface (6-conn erosion, array border counts as outside)"""
    inner = ndimage.binary_erosion(B, structure=np.ones((3, 3, 3), bool), iterations=shell, border_value=0)  # 26-conn: no diagonal see-through
    return B & ~inner, inner

def mirror_ok(M):
    """symmetry evidence for a missing side view: the front (and back) silhouette is left-right symmetric"""
    js = [lib.iou(M[v], M[v][:, ::-1]) for v in ("front", "back") if v in M]
    return float(min(js)) if js else 0.0


# ================================================================== v8: cleanliness metric + gates
def cleanliness(B):
    """lower = cleaner. protrusions = blocks with <= 1 face neighbour (spike tips, dangling 1-wide bits);
    jag = exposed faces vs a 1-block closing of the shape - 1 (ragged edges/holes); small = 6-conn pieces < 8 blocks.
    score = 100*protrusion share + 100*jag + small"""
    n = int(B.sum())
    if n == 0: return {"score": 0, "protrusion_pct": 0, "jag": 0, "small": 0}
    k = np.zeros((3, 3, 3), int); k[1, 1, 0] = k[1, 1, 2] = k[1, 0, 1] = k[1, 2, 1] = k[0, 1, 1] = k[2, 1, 1] = 1
    nb = ndimage.convolve(B.astype(int), k, mode="constant"); prot = int((B & (nb <= 1)).sum())
    def faces(X): return int(6 * X.sum() - (ndimage.convolve(X.astype(int), k, mode="constant") * X).sum())
    Cl = ndimage.binary_closing(np.pad(B, 2), iterations=1)[2:-2, 2:-2, 2:-2] | B
    jag = faces(B) / max(faces(Cl), 1) - 1
    lab, kk = ndimage.label(B); sz = np.bincount(lab.ravel())[1:]; small = int((sz < 8).sum())
    kh = np.zeros((3, 3, 3), int); kh[0, 1, 1] = kh[2, 1, 1] = kh[1, 1, 0] = kh[1, 1, 2] = 1      # x/z neighbours only
    wire = int((B & (ndimage.convolve(B.astype(int), kh, mode="constant") <= 1)).sum())       # 1-wide spikes / fins / ragged rims
    pp = 100 * prot / n; wp = 100 * wire / n
    return {"score": round(pp + 100 * jag + small + 0.5 * wp, 2), "protrusion_pct": round(pp, 2), "wire_pct": round(wp, 2), "jag": round(jag, 4), "small": small}

def _local(B, comp, pad=3):
    sl = tuple(slice(max(0, a.min() - pad), b.max() + pad + 1) for a, b in zip(np.nonzero(comp), np.nonzero(comp)))
    return sl

def gated_add(Bb, cand_sub, W, H, D, M, T):
    """add candidate subvoxels component by component (block level, 25% fill like add-back); a component is kept only if it
    (i) touches the body by a face, (ii) adds drawn silhouette pixels, and (iii) does not worsen the LOCAL cleanliness score by
    more than clean_tol (relative) - spikes, 1-wide fins and ragged slabs are rejected."""
    rep = {"offered": 0, "kept": 0, "rejected_spiky": 0, "rejected_detached": 0, "blocks_added": 0}
    if not cand_sub.any(): return Bb, rep
    Cb = cand_sub.reshape(W, R, H, R, D, R).mean((1, 3, 5)) >= 0.25; Cb &= ~Bb
    lab, k = ndimage.label(Cb); out = Bb.copy(); Zb, Xb = block_sils(M, T, W, H, D)
    for i in range(1, k + 1):
        c = lab == i; rep["offered"] += 1
        if not (ndimage.binary_dilation(c) & out).any(): rep["rejected_detached"] += 1; continue
        gain = int((c.any(2) & ~out.any(2) & Zb).sum() + (c.any(0) & ~out.any(0) & Xb).sum())
        if gain == 0: rep["rejected_detached"] += 1; continue
        sl = _local(out, c); before = cleanliness(out[sl])["score"]; after = cleanliness((out | c)[sl])["score"]
        if after > before * (1 + THR["clean_tol"]) + 0.5: rep["rejected_spiky"] += 1; continue
        out |= c; rep["kept"] += 1; rep["blocks_added"] += int(c.sum())
    return out, rep

def rescue_fragments(Bb, M, T, W, H, D):
    """v6 fragment drop, then a piece that adds >= 30% unique drawn silhouette is offered back WITH its bridge; the pair is
    kept only if it passes the cleanliness gate (no 1-wide bridges sticking out); otherwise it is dropped as in v6."""
    B0, dropped0 = drop_fragments(Bb)
    if not THR.get("rescue_fragments", False) or not dropped0.any(): return B0, dropped0, np.zeros_like(B0), 0
    Zb, Xb = block_sils(M, T, W, H, D); lab, k = ndimage.label(dropped0); out = B0.copy(); bridge = np.zeros_like(B0); kept = 0
    for i in range(1, k + 1):
        pc = lab == i
        uniq = int((pc.any(2) & ~out.any(2) & Zb).sum() + (pc.any(0) & ~out.any(0) & Xb).sum()); proj = int(pc.any(2).sum() + pc.any(0).sum())
        if uniq < max(1, 0.3 * proj): continue
        dist, ind = ndimage.distance_transform_edt(~out, return_indices=True)
        pv = np.argwhere(pc); j = dist[tuple(pv.T)].argmin(); a = pv[j]; b = np.array([ind[q][tuple(a)] for q in range(3)])
        br = np.zeros_like(out); p_ = a.copy()                      # 6-connected bridge: walk one axis at a time
        for ax in range(3):
            while p_[ax] != b[ax]: p_[ax] += np.sign(b[ax] - p_[ax]); br[tuple(p_)] = True
        br &= ~out; cand = pc | br
        if br.sum() > 1: continue                                     # only near-touching pieces (gap <= 1 block): long bridges read as debris
        sl = _local(out, cand); before = cleanliness(out[sl])["score"]; after = cleanliness((out | cand)[sl])["score"]
        if after > before * (1 + THR["clean_tol"]) + 0.5: continue
        lab2, k2 = ndimage.label(out | cand)
        if k2 > ndimage.label(out)[1]: continue                      # must actually attach (no new floating piece)
        out |= cand; bridge |= br; kept += 1
    return out, Bb & ~out, bridge, kept

# ------------------------------------------------------------------ build
def build(subj):
    S = lib.SUBJECTS[subj]; t0 = time.time(); rep = {"subject": subj}; st = {}
    V = {v: lib.load_view(p) for v, p in S["views"].items()}
    rt = route(subj, V); rep["route"] = rt; organic = rt["route"] == "animal"
    if organic and S.get("offline") and cached_ask(subj) is None:   # animal route needs parts; never spend -> base-only fallback
        organic = False; rt["offline_fallback"] = "animal route needs LLM parts; built as gated base instead"
    W, H, D = lib.block_dims(V, organic); rep["dims"] = [W, H, D]
    M, flips = lib.view_masks(V, W, H, D, R)
    v5._TOP.clear()
    if "top_orient" in flips: v5._TOP["orient"] = flips["top_orient"]
    base, hull_occ, _ = v5.base_volume(V, M, flips, W, H, D, organic)       # carve+depth (also the add-back source)
    llm_called = False; parts = None; sub = np.zeros_like(base); shape_cov = np.zeros_like(base); pid = None
    checks = {}
    if organic:
        # ---------------- animal: SmL
        llm_called = True
        _ = building_checks(M, V, W, H, D, base, checks, st)       # diagnostic only on this route
        for k in list(checks): checks[k]["diagnostic"] = True
        for k in [k for k in st if k.startswith("reg_")]: st["diag_" + k] = st.pop(k)
        a, parts, po, pid, sub = load_parts(subj, W, H, D, M, [v for v in M if v != "top"])
        T, rep["view_vs_parts_iou"] = v4b.trusted_views(M, po)
        st["base"] = blocks(po, W, H, D); st["base_kind"] = "raw LLM parts (Sonnet)"
        Hs = H * R; r = Hs - 1 - np.arange(Hs)
        Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left"))
        po, pid, sub, snap = v4b.snap_extent(po, pid, sub, [Zs.any(0), Zs.any(1)[r], Xs.any(0)])   # v6 snap (v7 core snap reverted)
        tol = 2; allow = (ndimage.binary_dilation(Zs, iterations=tol)[r].T[:, :, None] & ndimage.binary_dilation(Xs, iterations=tol)[r][None])
        trim = po & ~allow
        exact = Zs[r].T[:, :, None] & Xs[r][None]
        missZ = Zs & ~projZ(po & allow); missX = Xs & ~projX(po & allow)
        checks["s_outside_silhouette"] = {"value": round(float(trim.sum() / max(po.sum(), 1)), 3), "thr": 0.0, "fired": bool(trim.any()),
                                          "action": "trim parts voxels outside the trusted silhouettes / visual hull"}
        checks["s_missing_material"] = {"value": round(float((missZ.sum() + missX.sum()) / max(Zs.sum() + Xs.sum(), 1)), 3), "thr": 0.0,
                                        "fired": bool(missZ.any() or missX.any()), "action": "add back from carve / extend nearest part (thin add-back)"}
        checks["snap"] = {"value": snap, "thr": "3% extent mismatch", "fired": any(s_ != 1.0 for s_ in snap), "action": "stretch parts core extent onto silhouette core bbox"}
        st["reg_trim"] = bmask(trim, W, H, D); st["reg_miss"] = bmask(v5.ray_vol(missZ, missX, H, W, D) & exact & ~po, W, H, D)
        hullcap = ndimage.binary_dilation(hull_occ, iterations=1)   # parts may not exceed the visual hull (+1 subvoxel)
        trim |= po & allow & ~hullcap; st["reg_trim"] = bmask(trim, W, H, D)
        checks["s_outside_silhouette"]["value"] = round(float(trim.sum() / max(po.sum(), 1)), 3)
        occ = po & allow & hullcap; pid = np.where(occ, pid, -1)
        shape_cov = occ.copy()
        # v7: one-view holes (measured above) used on this route too, gated by drawing match
        pid = np.where(occ, pid, -1)   # (v7 animal hole cut reverted: white fur reads as holes)
        st["shapes"] = blocks(occ, W, H, D); st["shapes_kind"] = "trim + core snap + hole cut"
    else:
        # ---------------- building
        st["base"] = blocks(base, W, H, D); st["base_kind"] = "carve + depth (B)"
        T, regs, miss_c = building_checks(M, V, W, H, D, base, checks, st)
        reg_a, reg_b, reg_d = regs["a"], regs["b"], regs["d"]; cd = {"fired": checks["d_one_view_holes"]["fired"]}
        need = checks["a_ghost_grid"]["fired"] or checks["d_one_view_holes"]["fired"] or any(c["fired"] for k, c in checks.items() if k.startswith("b_"))
        occ = base.copy(); act = {}
        offline_skip = need and lib.SUBJECTS[subj].get("offline") and cached_ask(subj) is None
        if offline_skip: rep["llm_gate_would_fire"] = True; need = False   # no cached parts: keep the gated base (reported)
        if need:
            llm_called = True
            a, parts, po, pid, sub = load_parts(subj, W, H, D, M, T)
            Hs = H * R; r = Hs - 1 - np.arange(Hs)
            Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left"))
            po, pid, sub, _ = v4b.snap_extent(po, pid, sub, [Zs.any(0), Zs.any(1)[r], Xs.any(0)])
            allow = Zs[r].T[:, :, None] & Xs[r][None]; pd = ndimage.binary_dilation(po, iterations=R)
            RB = reg_a | reg_b; b0 = occ.copy()
            if RB.any():
                new = (base & pd) | (po & allow); occ = np.where(RB, new, occ); shape_cov |= RB & po
            st["sh_intersect_removed"] = bmask(b0 & ~occ, W, H, D); st["sh_fill_added"] = bmask(occ & ~b0, W, H, D); st["sh1"] = blocks(occ, W, H, D)
            far = base & ~ndimage.binary_dilation(po, iterations=int(1.5 * R)) & occ
            lab, k = ndimage.label(far); sz = np.bincount(lab.ravel()); sz[0] = 0
            big = np.isin(lab, np.nonzero(sz >= THR["parts_empty_min_blocks"] * R ** 3)[0]); ghost = v5.redundant(occ, big) if big.any() else big
            occ &= ~ghost; st["sh_ghost_removed"] = bmask(ghost, W, H, D); st["sh2"] = blocks(occ, W, H, D)
            checks["a2_ghost_vs_shapes"] = {"value": round(float(ghost.sum() / max(base.sum(), 1)), 3), "thr": f"> 1 block from every shape & silhouette-redundant, >= {THR['parts_empty_min_blocks']} blocks",
                                            "fired": bool(ghost.any())}
            applied = 0; subr = np.zeros_like(occ); bads = []
            if sub.any():
                labs_, ks = ndimage.label(sub)
                for i in range(1, ks + 1):
                    c = (labs_ == i) & occ
                    if not c.any(): bads.append("empty"); continue
                    ok, bad = subtract_ok(occ, c, M, T); bads.append(bad)
                    if ok: occ &= ~c; subr |= c; applied += 1
            checks["d2_llm_subtract_ops"] = {"value": f"{applied}/{int(ndimage.label(sub)[1]) if sub.any() else 0} applied", "lost_drawn": bads,
                                             "thr": "drawn-outline loss <= 0.3% (consistent with all silhouettes)", "fired": applied > 0}
            st["sh_subtract"] = bmask(subr, W, H, D); st["sh3"] = blocks(occ, W, H, D)
            if cd["fired"]:
                cut = reg_d & ~po & v5.redundant(occ, reg_d & occ); occ &= ~cut; st["sh_hole_cut"] = bmask(cut, W, H, D)
                checks["d_one_view_holes"]["action_vox"] = int(cut.sum())
            st["shapes"] = blocks(occ, W, H, D); st["shapes_kind"] = "gated shapes: intersect / fill / ghost-remove / subtract"
        else:
            st["shapes"] = st["base"].copy(); st["shapes_kind"] = "skipped (all checks passed, no LLM)"
    rep["trusted_views"] = T; rep["llm_called"] = llm_called; rep["checks"] = checks
    # ---------------- v7 thin fill from carve (per view, both paths), then r4 thin add-back
    hole_rays = v5.ray_vol(_holes_img(V, M, T, "z", H, W, D), _holes_img(V, M, T, "x", H, W, D), H, W, D)
    # animals: the superellipse prior rounds thin parts away, so thin parts come from the plain (box-prior) visual hull
    removed_by_shapes = (base & ~occ) if (parts is not None and not organic) else np.zeros_like(occ)   # never undo a shape decision
    tf_cand = thin_fill_from_carve(occ, base, M, T, W, H, D, block_rays=hole_rays | sub | removed_by_shapes)
    b1, b2 = thin_addback(occ, base, sub, M, T, W, H, D)          # v6 add-back unchanged
    occ2 = occ | b1 | b2; rep["thin_addback_vox"] = {"b1_both_views": int(b1.sum()), "b2_extend_nearest": int(b2.sum())}
    if pid is not None:
        add = (b1 | b2) & (pid < 0)
        if add.any() and (pid >= 0).any():
            _, ind = ndimage.distance_transform_edt(pid < 0, return_indices=True); pid = np.where(add, pid[tuple(ind)], pid)
    Mt = {v: M[v] for v in T}
    Bb, rep["completion_added"] = lib.to_blocks(occ2, Mt, W, H, D, R, fallback=None if organic else hull_occ)
    tb = (b1 | b2)
    if tb.any():
        Ft = (tb | (occ2 & ndimage.binary_dilation(tb, iterations=R))).reshape(W, R, H, R, D, R).mean((1, 3, 5)); Bb |= Ft >= 0.25
    # v8: the per-view thin fill (v7) is offered component by component and kept only if it passes the cleanliness gate
    Bb, tf_rep = gated_add(Bb, tf_cand, W, H, D, M, T); rep["thin_fill_gate"] = tf_rep; rep["thin_fill_carve_vox"] = tf_rep["blocks_added"]
    st["thin"] = Bb.copy(); st["thin_added"] = Bb & ~blocks(occ, W, H, D)
    checks["c2_thin_addback"] = {"value": int(st["thin_added"].sum()), "thr": "missed silhouette px", "fired": bool(st["thin_added"].any()), "unit": "blocks added"}
    # ---------------- fragments
    B, dropped, bridge, kept = rescue_fragments(Bb, M, T, W, H, D); st["clean"] = B; st["dropped"] = dropped; st["bridge"] = bridge
    rep["cleanliness"] = cleanliness(B)
    checks["f_fragments"] = {"value": int(dropped.sum()), "kept_pieces": kept, "bridge_blocks": int(bridge.sum()),
                             "thr": f"small piece (< max({THR['frag_min']}, {THR['frag_frac']*100:.1f}% of largest)) adding < 30% unique drawn silhouette", "fired": bool(dropped.any()), "unit": "blocks dropped"}
    # ---------------- v7 missing views: colour-only mirror when the drawings say the object is symmetric
    Vc, Tc = dict(V), list(T); miss_v = [b_ for a_, b_ in (("front", "back"), ("right", "left")) if a_ in V and b_ not in V]
    rep["missing_views"] = {}
    for mv in miss_v:
        src = {"back": "front", "left": "right"}[mv]; js = mirror_ok(M) if mv == "left" else lib.iou(M["right"], M["right"][:, ::-1])
        use = js >= THR["mirror_sym"]
        rep["missing_views"][mv] = {"symmetry_iou": round(float(js), 3), "thr": THR["mirror_sym"],
                                    "action": f"colour from mirrored {src}" if use else f"no mirror; geometry from {src} silhouette (opposite silhouettes are mirror-identical), colour from neighbours"}
        if use:
            Vc[mv] = dict(V[src], rgb=V[src]["rgb"][:, ::-1].copy(), mask=V[src]["mask"][:, ::-1].copy(), holes=V[src]["holes"][:, ::-1].copy()); Tc.append(mv)
    # ---------------- colour
    if parts is not None:
        bpid = part_ids(pid, W, H, D); ids, labs = v4b.block_table()
        if organic:   # SmL: LLM part colours
            blk = np.full(B.shape, -1, int)
            for i in np.unique(bpid[B]): blk[B & (bpid == i)] = int(np.linalg.norm(labs - llm_lab(parts[i]), axis=1).argmin())
            rep["colour"] = "LLM part colours"
        else:         # v5 colouring: drawing clusters + LLM colour where shape-covered or agreeing
            v4b.REGION_MIN = 0.1; blk, ids = v4b.colour_match_px(B, bpid, parts, Vc, Tc, W, H, D, rep)
            cov = blocks(shape_cov, W, H, D)
            for i in np.unique(bpid[B]):
                l3 = llm_lab(parts[i]); bi = int(np.linalg.norm(labs - l3, axis=1).argmin())
                m = B & (bpid == i); dl = np.zeros(B.shape, bool)
                dl[m] = np.linalg.norm((labs[blk[m]] - l3) * np.array([0.5, 1, 1]), axis=1) < 20
                blk[(m & cov) | dl] = bi
    else:
        v4b.REGION_MIN = 0.01; bp = np.zeros(B.shape, int); bpid = bp; parts_s = None
        blk, ids = v4b.colour_match_px(B, bp, [{"name": "body", "role": "wall", "colour": "#888888"}], Vc, Tc, W, H, D, rep)
    if parts is not None: parts_s = parts
    blk, rep["colour_islands_smoothed"] = smooth_islands(B, blk, ids, bpid, parts_s)
    checks["e_colour_islands"] = {"value": rep["colour_islands_smoothed"], "thr": "same-block islands <= 2 blocks within a part", "fired": rep["colour_islands_smoothed"] > 0, "unit": "blocks recoloured"}
    st["solid"] = B.copy()
    Bh, inner = hollow_shell(B, THR["shell"]); rep["solid_blocks"] = int(B.sum()); rep["hollow_removed"] = int(inner.sum())
    checks["h_interior_hollow"] = {"value": int(inner.sum()), "thr": f"> {THR['shell']} blocks from every surface (never visible)", "fired": bool(inner.any()), "unit": "blocks removed"}
    B = Bh
    d = lib.to_model_json(B, blk, ids, f"{subj}_v8")
    rep["audit"] = lib.audit(d); rep["size"] = d["size"]; rep["seconds"] = round(time.time() - t0, 2)
    rep["stage_blocks"] = {k: int(v.sum()) for k, v in st.items() if isinstance(v, np.ndarray) and k in ("base", "shapes", "thin", "clean")}
    od = f"{V8}/results/{subj}__V8"; os.makedirs(od, exist_ok=True)
    json.dump(d, open(f"{od}/model.json", "w")); json.dump(rep, open(f"{od}/report.json", "w"), indent=1, default=str)
    np.savez_compressed(f"{od}/stages.npz", **{k: v for k, v in st.items() if isinstance(v, np.ndarray)})
    json.dump({k: v for k, v in st.items() if isinstance(v, str)}, open(f"{od}/stage_kinds.json", "w"))
    fired = [k for k, c in checks.items() if c.get("fired")]
    print(json.dumps({"subject": subj, "route": rt["route"], "rect": rt["rectilinearity"], "llm": llm_called, "fired": fired,
                      "stages": rep["stage_blocks"], "audit": rep["audit"], "s": rep["seconds"]}, default=str), flush=True)

if __name__ == "__main__":
    for s in sys.argv[1:]:
        try: build(s)
        except Exception as e:
            import traceback; traceback.print_exc(); print(json.dumps({"subject": s, "error": str(e)}), flush=True)
