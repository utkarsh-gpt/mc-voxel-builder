#!/usr/bin/env python3
"""v4 'C-first': LLM parts skeleton -> shape matching against the drawings -> per-part/region flat colour matching.
build.py <src> <mode> <subjects...>   src: haiku | sonnet (new composite call, falls back to r2 Sonnet cache) | opus (r2 cache)
mode: raw (parts only, colour matched) | m (shape matched + colour matched)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time
import numpy as np
from scipy import ndimage
from scipy.cluster.vq import kmeans2
from skimage import color as skc
from skimage.transform import resize
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, parts as P2, parts4
R = 3; V4 = parts4.V4
REGION_MIN = float(os.environ.get("V4_REGION_MIN", "0.1"))

def stretch(a, shape):
    ix = [np.minimum((np.arange(n) * a.shape[k] / n).astype(int), a.shape[k] - 1) for k, n in enumerate(shape)]
    return a[ix[0]][:, ix[1]][:, :, ix[2]]

def raster_all(parts, W0, H0, D0):
    occ, pid, sk = P2.raster(parts, W0, H0, D0, R)
    subs = [p for p in parts if p.get("op") == "subtract"]
    sub = P2.raster([dict(p, op=None) for p in subs], W0, H0, D0, R)[0] if subs else np.zeros_like(occ)
    return occ, pid, sub, sk

def projZ(o): return o.any(2).T[::-1]          # (Hs, Ws) image rows top-first, cols x
def projX(o): return o.any(0)[::-1]            # (Hs, Ds) cols z (z=0 back)

def snap_extent(occ, pid, sub, keep_sil):
    """(c) global snap: stretch the parts' occupied extent on each axis onto the silhouette bbox (LLMs mis-measure overall extents)"""
    ext = [np.nonzero(occ.any(axis=tuple(j for j in range(3) if j != k)))[0] for k in range(3)]
    tgt = [np.nonzero(keep_sil[k])[0] for k in range(3)]
    idx = []; info = []
    for k in range(3):
        n = occ.shape[k]; a0, a1 = ext[k][0], ext[k][-1]; t0, t1 = tgt[k][0], tgt[k][-1]
        if abs((a1 - a0) - (t1 - t0)) <= 0.03 * n and abs(a0 - t0) <= 0.03 * n: idx.append(np.arange(n)); info.append(1.0); continue
        src = a0 + (np.arange(n) - t0) * (a1 - a0) / max(t1 - t0, 1); src = np.clip(np.round(src), 0, n - 1).astype(int)
        valid = (np.arange(n) >= t0) & (np.arange(n) <= t1); src[~valid] = n  # out of range -> empty
        idx.append(src); info.append(round((t1 - t0) / max(a1 - a0, 1), 3))
    def ap(a, fill):
        a2 = np.concatenate([a, np.full((1,) + a.shape[1:], fill, a.dtype)], 0)
        a2 = np.concatenate([a2, np.full((a2.shape[0], 1, a2.shape[2]), fill, a.dtype)], 1)
        a2 = np.concatenate([a2, np.full(a2.shape[:2] + (1,), fill, a.dtype)], 2)
        return a2[idx[0]][:, idx[1]][:, :, idx[2]]
    return ap(occ, False), ap(pid, -1), ap(sub, False), info

def trusted_views(M, occ):
    """pair consistent (IoU >= .85): both views trusted; else trust the one that better agrees with the parts skeleton"""
    pz, px = projZ(occ), projX(occ); sc = {}
    for v in M:
        if v == "top": continue
        sc[v] = lib.iou(M[v], pz if v in ("front", "back") else px)
    T = []
    for a, b in (("front", "back"), ("right", "left")):
        if b not in M: T.append(a); continue
        if lib.iou(M[a], M[b]) >= 0.85: T += [a, b]
        else: T.append(a if sc[a] >= sc[b] else b)
    return T, {k: round(v, 3) for k, v in sc.items()}

def sil(M, T, group):
    vs = [v for v in T if v in group]; s = M[vs[0]].copy()
    for v in vs[1:]: s &= M[v]
    return s

def shape_match(occ, pid, sub, M, T, V, W, H, D, rep):
    Hs = H * R; r = Hs - 1 - np.arange(Hs)
    Zs, Xs = sil(M, T, ("front", "back")), sil(M, T, ("right", "left"))
    def vol(z, x): return z[r].T[:, :, None] & x[r][None]          # [x,y,z] from image-space masks
    # (a) trim: outside the trusted silhouettes (half-block tolerance)
    tol = 2
    allow = vol(ndimage.binary_dilation(Zs, iterations=tol), ndimage.binary_dilation(Xs, iterations=tol))
    if "top" in M: allow &= ndimage.binary_dilation(M["top"], iterations=tol).T[:, None, :]
    before = int(occ.sum()); occ = occ & allow; pid = np.where(occ, pid, -1); rep["trimmed_pct"] = round(100 * (1 - occ.sum() / max(before, 1)), 1)
    # (b) add back: silhouette pixels the parts miss -> material from the B carve+depth volume on those rays,
    #     never inside LLM subtract regions (courtyards/arches) unless a drawing shows material there in BOTH views of the axis pair
    Bv, _ = lib.hull(M, W, H, D, R); Bv, _ = lib.carve_holes(Bv, V, W, H, D, R)
    Bv, _ = lib.depth_carve(Bv, V, W, H, D, R, flips={})
    Bv &= vol(Zs, Xs)
    def miss(s, p):
        m = s & ~p; lab, k = ndimage.label(m); sz = np.bincount(lab.ravel()); sz[0] = 0
        return np.isin(lab, np.nonzero(sz >= R * R)[0])           # ignore specks < 1 block
    mz, mx = miss(Zs, projZ(occ)), miss(Xs, projX(occ))
    exact = vol(Zs, Xs)
    # b1: material missing in BOTH axis views -> carve+depth voxels there (a real missed part, e.g. a tail or a held object)
    add = Bv & (mz[r].T[:, :, None] & mx[r][None]) & ~occ & ~sub
    lab, k = ndimage.label(add); sz = np.bincount(lab.ravel()); sz[0] = 0
    add = np.isin(lab, np.nonzero(sz >= 2 * R ** 3)[0])             # drop pieces < 2 blocks
    cur = occ | add
    # b2: still-missing silhouette pixels next to the model -> extend the nearest part: copy the depth column of the nearest
    #     covered pixel (spires grow up from the roof below, a tail extends from the body), clipped to the silhouettes
    ext = np.zeros_like(occ)
    for axis, s_ in (("z", Zs), ("x", Xs)):
        p = projZ(cur) if axis == "z" else projX(cur); m = s_ & ~p
        lab2, k2 = ndimage.label(m); touch = np.unique(lab2[ndimage.binary_dilation(p, iterations=2) & m]); touch = touch[touch > 0]
        m = np.isin(lab2, touch); sz2 = np.bincount(lab2.ravel()); small = np.isin(lab2, np.nonzero(sz2 >= R * R)[0]); m &= small
        if not m.any() or not p.any(): continue
        _, ind = ndimage.distance_transform_edt(~p, return_indices=True)
        ii, jj = np.nonzero(m)
        for a_, b_ in zip(ii, jj):
            sa, sb = ind[0][a_, b_], ind[1][a_, b_]; y, ys_ = Hs - 1 - a_, Hs - 1 - sa
            if axis == "z": ext[b_, y, :] |= cur[sb, ys_, :] & exact[b_, y, :]
            else: ext[:, y, b_] |= cur[:, ys_, sb] & exact[:, y, b_]
    ext &= ~sub & ~cur; rep["extended_pct"] = round(100 * ext.sum() / max(before, 1), 1)
    add = add | ext
    # extend the nearest part: added voxels inherit the closest part's id (role + colour), so they read as part of it
    if add.any() and occ.any():
        _, ind = ndimage.distance_transform_edt(~occ, return_indices=True)
        pid[add] = pid[tuple(i[add] for i in ind)]
    occ = occ | add; rep["added_pct"] = round(100 * add.sum() / max(before, 1), 1)
    return occ, pid

def shading_flatten(rgb, mask):
    """remove a broad lighting gradient: robust plane fit of L* over the object, subtract the slope (keep the mean)"""
    lab = skc.rgb2lab(np.clip(rgb / 255, 0, 1)); ys, xs = np.nonzero(mask)
    if len(ys) < 50: return lab
    A = np.c_[np.ones(len(xs)), xs / mask.shape[1], ys / mask.shape[0]]; L = lab[ys, xs, 0]; w = np.ones(len(L))
    for _ in range(8):
        c = np.linalg.lstsq(A * w[:, None], L * w, rcond=None)[0]; res = L - A @ c; w = 1 / np.maximum(np.abs(res), 2.0)
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
    lab[..., 0] -= c[1] * (xx / mask.shape[1] - xs.mean() / mask.shape[1]) + c[2] * (yy / mask.shape[0] - ys.mean() / mask.shape[0])
    return lab

KPX = 4   # drawing pixels per block edge used for colour votes
def face_samples(B, V, T, W, H, D):
    """per visible block face: the KPX x KPX drawing pixels behind it (trusted views, object pixels only, shading-flattened).
    Returns S (per-block mean Lab), N (pixel count) and the raw pixel list (block flat index, Lab) for per-pixel voting."""
    r = H - 1 - np.arange(H); S = np.zeros(B.shape + (3,)); N = np.zeros(B.shape); k = KPX
    def first(ax, rev):   # a face is sampled only from the view that actually SEES it (first block along that ray)
        b = np.flip(B, ax) if rev else B; c = np.cumsum(b, ax); f = b & (c == 1); return np.flip(f, ax) if rev else f
    ex = {"front": first(2, True), "back": first(2, False), "right": first(0, True), "left": first(0, False)}
    idx_all, lab_all = [], []
    for v in T:
        lab = shading_flatten(V[v]["rgb"].astype(float), V[v]["mask"])
        cols = W if v in ("front", "back") else D
        g = resize(lab, (H * k, cols * k, 3), order=1, anti_aliasing=False); m = resize(V[v]["mask"].astype(float), (H * k, cols * k), order=0) > 0.5
        g = g.reshape(H, k, cols, k, 3).transpose(0, 2, 1, 3, 4).reshape(H, cols, k * k, 3)[r]     # rows -> y (bottom first)
        m = m.reshape(H, k, cols, k).transpose(0, 2, 1, 3).reshape(H, cols, k * k)[r]
        if v in ("back", "right"): g, m = g[:, ::-1], m[:, ::-1]                               # image col -> object coordinate
        e = ex[v]; X, Y, Z = np.nonzero(e)
        c = X if v in ("front", "back") else Z
        px, pm = g[Y, c], m[Y, c]                                                               # (n, k*k, 3), (n, k*k)
        flat = np.ravel_multi_index((X, Y, Z), B.shape)
        ii = np.repeat(flat, k * k)[pm.ravel()]; ll = px.reshape(-1, 3)[pm.ravel()]
        idx_all.append(ii); lab_all.append(ll)
    if idx_all:
        ii = np.concatenate(idx_all); ll = np.concatenate(lab_all)
        cnt = np.bincount(ii, minlength=B.size); N = cnt.reshape(B.shape).astype(float)
        for ch in range(3): S[..., ch] = (np.bincount(ii, ll[:, ch], minlength=B.size) / np.maximum(cnt, 1)).reshape(B.shape)
    else: ii, ll = np.zeros(0, int), np.zeros((0, 3))
    N[N < k * k / 4] = 0          # faces with only a sliver of object pixels do not count as sampled
    return S, N, (ii, ll)

def colour_match(B, bpid, parts, V, T, W, H, D, rep):
    """Colour matching against a material palette.
    1. palette = the LLM's 'as drawn' part colours, merged when close (dE < 10): the object's intended materials.
    2. every surface block with drawing samples (shading-flattened, occlusion-aware) votes for its nearest palette entry
       (L* down-weighted x0.5 so shading does not flip white<->grey); blocks without samples take their part's LLM entry.
    3. per part: majority smoothing (3D mode filter) and tiny regions (< 8% of the part) merged -> clean flat regions;
       parts with too few samples (slits, windows, trims) keep their LLM entry.
    4. each palette entry's final colour = 50/50 blend of the LLM colour and the robust drawing colour of the blocks that chose
       it (L* = 70th percentile, a*/b* = median): the drawing corrects hue/value, the LLM colour cancels render shading bias.
    5. nearest building-material block per entry."""
    S, N, (PI, PL) = face_samples(B, V, T, W, H, D); ok = (N > 0) & B
    llm = []
    for p in parts:
        h = p.get("colour", "#888888")
        try: rgb = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
        except Exception: rgb = [136, 136, 136]
        llm.append(skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0])
    llm = np.array(llm) if llm else np.zeros((1, 3))
    used = sorted(set(int(i) for i in np.unique(bpid[B]) if i >= 0)) or [0]
    pal = []; of = {}
    for i in used:
        for j, c in enumerate(pal):
            if np.linalg.norm(c - llm[i]) < 10: of[i] = j; break
        else: of[i] = len(pal); pal.append(llm[i].copy())
    pal = np.array(pal); wv = np.array([0.5, 1, 1])
    # lighting/exposure calibration: rendered drawings are darker and duller than the materials they depict (studio shading,
    # mortar lines, block-level averaging). Fit drawing->material per channel (L' = aL+b, a*' = k a*, b*' = k b* + c) on
    # (part's median drawing colour, part's LLM colour) pairs, robustly (IRLS), weighted by sample count; then vote/blend there.
    pairs = []
    for i in used:
        sm_ = B & (bpid == i) & ok
        # only substantial parts (>= 3% of the volume and >= 40 sampled blocks): thin trims/beams pick up their neighbours' pixels
        if sm_.sum() >= 40 and (B & (bpid == i)).sum() >= 0.03 * B.sum(): pairs.append((np.median(S[sm_], 0), llm[i], float(sm_.sum())))
    cal = {"n": len(pairs)}
    if len(pairs) >= 2:
        X = np.array([p_[0] for p_ in pairs]); Y = np.array([p_[1] for p_ in pairs]); w0 = np.sqrt([p_[2] for p_ in pairs])
        def irls(A, y, w0):
            w = w0.copy()
            for _ in range(10):
                c = np.linalg.lstsq(A * w[:, None], y * w, rcond=None)[0]; res = y - A @ c; w = w0 / np.maximum(np.abs(res), 3.0)
            return c
        aL, bL = irls(np.c_[X[:, 0], np.ones(len(X))], Y[:, 0], w0)
        if not (0.7 <= aL <= 1.6): aL, bL = 1.0, float(np.median(Y[:, 0] - X[:, 0]))
        Ac = np.r_[X[:, 1], X[:, 2]]; Yc = np.r_[Y[:, 1], Y[:, 2]]
        (k,) = irls(Ac[:, None], Yc, np.r_[w0, w0]); ca = cb = 0.0     # chroma gain only (through grey): no colour casts
        k = float(np.clip(k, 0.7, 2.5))
        S = S.copy(); S[..., 0] = aL * S[..., 0] + bL; S[..., 1] = k * S[..., 1] + ca; S[..., 2] = k * S[..., 2] + cb
        PL = PL.copy(); PL[:, 0] = aL * PL[:, 0] + bL; PL[:, 1] *= k; PL[:, 2] *= k
        cal.update({"L": [round(float(aL), 2), round(float(bL), 1)], "chroma_k": round(k, 2), "ab_off": [round(float(ca), 1), round(float(cb), 1)]})
    info_cal = cal
    lab_ = np.full(B.shape, -1, int)
    for i in used: lab_[B & (bpid == i)] = of[i]
    lab_[B & (bpid < 0)] = 0
    # vote candidates: materials of substantial parts (>= 2% of the volume) - slits, window and shadow-dark detail colours
    # must not swallow walls - plus, per part, its own entry (added below)
    vol_ = {j: 0 for j in range(len(pal))}
    for i in used: vol_[of[i]] += int((B & (bpid == i)).sum())
    big = np.array([vol_[j] >= 0.02 * B.sum() for j in range(len(pal))])
    pdist = np.linalg.norm((PL[:, None] - pal[None]) * wv, axis=2)                          # per drawing pixel (n, P)

    info = {"palette_llm": len(pal), "parts_voted": 0, "parts_llm_kept": 0, "calibration": info_cal}
    cand = lab_.copy()
    for i in used:
        sm_ = B & (bpid == i) & ok
        if not sm_.any(): continue
        allowed = big.copy(); allowed[of[i]] = True
        flat = np.nonzero(sm_.ravel())[0]; sel = np.isin(PI, flat)
        dd = pdist[sel].copy(); dd[:, ~allowed] = np.inf; v_ = dd.argmin(1)                    # each pixel votes
        key = PI[sel] * len(pal) + v_; u, c = np.unique(key, return_counts=True)
        bb, pp = u // len(pal), u % len(pal); order = np.lexsort((c, bb)); bb, pp = bb[order], pp[order]
        last = np.r_[bb[1:] != bb[:-1], True]                                                   # per block: the most-voted entry
        cand.ravel()[bb[last]] = pp[last]
    for i in used:
        pm = B & (bpid == i); sm = pm & ok
        small = sm.sum() < (30 if parts[i].get("role") in ("window", "door") else 12)
        if small: info["parts_llm_kept"] += 1; continue
        info["parts_voted"] += 1
        reg = np.where(pm, cand, -1)
        # unsampled blocks of the part: nearest sampled block's choice
        tmp = np.where(sm, reg, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); reg = np.where(pm, tmp[tuple(ind)], -1)
        for _ in range(3):
            X3, Y3, Z3 = np.nonzero(pm); pad = np.pad(reg, 1, constant_values=-1); new = reg.copy()
            offs = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
            nb = np.stack([pad[X3 + 1 + a, Y3 + 1 + b, Z3 + 1 + c] for a, b, c in offs], 1)
            for q in range(len(X3)):
                v = nb[q][nb[q] >= 0]
                if len(v):
                    vals, cnt = np.unique(np.r_[v, reg[X3[q], Y3[q], Z3[q]]], return_counts=True); new[X3[q], Y3[q], Z3[q]] = vals[cnt.argmax()]
            reg = new
        vals, cnt = np.unique(reg[pm], return_counts=True); major = vals[cnt.argmax()]
        own = of[i]; own_share = float((cand[sm] == own).mean())
        if own_share >= 0.25: major = own   # the drawing confirms the LLM's material for this part: it stays the base colour
        info.setdefault("own_kept", 0); info["own_kept"] += int(own_share >= 0.25)
        if os.environ.get("V4_DEBUG"): print("DBGS", i, np.median(S[sm], 0).round(1), "llm", llm[i].round(1))
        if os.environ.get("V4_DEBUG"): print("DBG", i, parts[i].get("name"), parts[i].get("role"), "own", own, "share", round(own_share, 2), "n", int(sm.sum()), np.bincount(cand[sm], minlength=len(pal)).tolist(), "pal", pal.round(0).tolist() if i == used[0] else "")
        for v_, c_ in zip(vals, cnt):
            if c_ < REGION_MIN * pm.sum(): reg[pm & (reg == v_)] = major
        lab_[pm] = reg[pm]
    fin = pal.copy()
    for j in range(len(pal)):
        m = ok & (lab_ == j)
        if m.sum() >= 8:
            X = S[m]; fin[j] = 0.5 * pal[j] + 0.5 * np.median(X, 0)   # calibrated drawing colour, half-way to the LLM's material
    ids, labs = block_table()
    bi = np.linalg.norm(fin[:, None] - labs[None], axis=2).argmin(1)
    blk = np.full(B.shape, -1, int); blk[B] = bi[lab_[B]]
    info["palette_blocks"] = len(set(bi[np.unique(lab_[B])].tolist())); rep["colour"] = info
    return blk, ids

def colour_match_px(B, bpid, parts, V, T, W, H, D, rep):
    """Colour mode 'px' (default): the palette comes from the DRAWINGS.
    1. k-means (k=8, L* weighted 0.5 so shading does not split a material) on the drawing pixels behind visible faces;
       clusters closer than dE 12 are merged -> the object's materials as drawn.
    2. each visible block takes the cluster most of its pixels belong to; hidden blocks take their part's majority.
    3. per part: 3D mode filter (x3) and regions < 10% of the part merged -> flat regions that follow the parts.
    4. cluster colour = (75th pct L*, median a*, median b*) of its pixels (lit side, not the shadowed side) -> nearest
       building-material block. Parts with too few drawing samples (slits, windows, trims) keep the LLM 'as drawn' colour."""
    S, N, (PI, PL) = face_samples(B, V, T, W, H, D); ok = (N > 0) & B
    wv = np.array([0.5, 1, 1]); rng = np.random.default_rng(0)
    samp = PL[rng.choice(len(PL), min(len(PL), 40000), replace=False)] * wv
    cent, _ = kmeans2(samp, min(8, len(samp)), seed=0, minit="++")
    # merge clusters that are the same material under different shading: L* differences count only x0.25 here
    order = np.argsort(-np.bincount(np.linalg.norm(samp[:, None] - cent[None], axis=2).argmin(1), minlength=len(cent)))
    keep = []; wm = np.array([0.5, 1, 1])     # cent is already in L*0.5 space -> x0.5 more = L*0.25
    for c in cent[order]:
        # chromatic pairs (both chroma > 10: roofs, bricks, fur) merge across shading; neutral greys/whites/blacks do not
        def same(c, k): return np.linalg.norm((c - k) * (wm if min(np.hypot(*c[1:]), np.hypot(*k[1:])) > 10 else 1)) < 12
        if not any(same(c, k) for k in keep): keep.append(c)
    cent = np.array(keep); lab_px = np.linalg.norm(PL[:, None] * wv - cent[None], axis=2).argmin(1)
    K = len(cent)
    key = PI * K + lab_px; u, c = np.unique(key, return_counts=True); bb, pp = u // K, u % K
    o = np.lexsort((c, bb)); bb, pp = bb[o], pp[o]; last = np.r_[bb[1:] != bb[:-1], True]
    reg = np.full(B.size, -1, int); reg[bb[last]] = pp[last]; reg = reg.reshape(B.shape); reg[~ok] = -1
    cols = [np.array([np.percentile(PL[lab_px == j, 0], 75), np.median(PL[lab_px == j, 1]), np.median(PL[lab_px == j, 2])]) for j in range(K)]
    llm_entries = {}; info = {"clusters": K, "parts_llm_kept": 0, "parts_drawn": 0}
    out = np.full(B.shape, -1, int)
    for i in np.unique(bpid[B]):
        pm = B & (bpid == i); sm = pm & (reg >= 0)
        small = i < 0 or sm.sum() < (30 if parts[i].get("role") in ("window", "door") else 12)
        if small and i >= 0:
            h = parts[i].get("colour", "#888888")
            try: rgb = [int(h[q:q + 2], 16) for q in (1, 3, 5)]
            except Exception: rgb = [136, 136, 136]
            llm_entries[i] = len(cols); cols.append(skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0]); out[pm] = llm_entries[i]
            info["parts_llm_kept"] += 1; continue
        if not sm.any(): out[pm] = int(np.bincount(reg[reg >= 0]).argmax()) if (reg >= 0).any() else 0; continue
        info["parts_drawn"] += 1
        tmp = np.where(sm, reg, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); r_ = np.where(pm, tmp[tuple(ind)], -1)
        for _ in range(3):
            X3, Y3, Z3 = np.nonzero(pm); pad = np.pad(r_, 1, constant_values=-1); new = r_.copy()
            offs = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
            nb = np.stack([pad[X3 + 1 + a, Y3 + 1 + b, Z3 + 1 + c] for a, b, c in offs], 1)
            for q in range(len(X3)):
                v = nb[q][nb[q] >= 0]
                if len(v):
                    vals, cnt = np.unique(np.r_[v, r_[X3[q], Y3[q], Z3[q]]], return_counts=True); new[X3[q], Y3[q], Z3[q]] = vals[cnt.argmax()]
            r_ = new
        vals, cnt = np.unique(r_[pm], return_counts=True); major = vals[cnt.argmax()]
        for v_, c_ in zip(vals, cnt):
            if c_ < REGION_MIN * pm.sum(): r_[pm & (r_ == v_)] = major
        out[pm] = r_[pm]
    cols = np.array(cols); ids, labs = block_table()
    bi = np.linalg.norm(cols[:, None] - labs[None], axis=2).argmin(1)
    blk = np.full(B.shape, -1, int); blk[B] = bi[out[B]]
    info["palette_blocks"] = len(set(bi[np.unique(out[B])].tolist())); rep["colour"] = info
    return blk, ids

_T = {}
NOFAM = ("utility", "ore", "soil", "organic", "coral", "gourd", "mushroom", "sculk", "froglight", "light", "ice", "glazed_terracotta", "concrete_powder")
def block_table():
    if _T: return _T["t"]
    ids0, labs0 = lib.block_table(); meta = {b["id"]: b for b in json.load(open(f"{MFROOT}/data/blocks.json"))["blocks"]}
    keep = [k for k, i in enumerate(ids0) if meta[i].get("family") not in NOFAM and not meta[i].get("faces_differ") and not meta[i].get("sides_differ")]
    _T["t"] = ([ids0[k] for k in keep], labs0[keep]); return _T["t"]

def build(src, mode, subj):
    S = lib.SUBJECTS[subj]; t0 = time.time(); rep = {"subject": subj, "src": src, "mode": mode}
    V = {v: lib.load_view(p) for v, p in S["views"].items()}
    W, H, D = lib.block_dims(V, S["organic"])
    if src == "sonnet":
        a = parts4.ask(subj, W, H, D, "sonnet2") or parts4.ask(subj, W, H, D, "sonnet")
    else: a = parts4.ask(subj, W, H, D, src)
    parts = a["spec"]["parts"]; rep["parts_source"] = a.get("source"); rep["n_parts"] = len(parts)
    rep["llm_cli_usd"] = a.get("llm_usd"); rep["prod_est"] = a.get("prod_est")
    W0, H0, D0 = a["dims"]
    occ, pid, sub, rep["skipped"] = raster_all(parts, W0, H0, D0)
    if [W0, H0, D0] != [W, H, D]:
        occ, pid, sub = stretch(occ, (W * R, H * R, D * R)), stretch(pid, (W * R, H * R, D * R)), stretch(sub, (W * R, H * R, D * R))
    M, flips = lib.view_masks(V, W, H, D, R)
    T, rep["view_vs_parts_iou"] = trusted_views(M, occ); rep["trusted_views"] = T
    if mode == "m":
        Hs = H * R; r = Hs - 1 - np.arange(Hs)
        Zs, Xs = sil(M, T, ("front", "back")), sil(M, T, ("right", "left"))
        occ, pid, sub, rep["snap_scale_xyz"] = snap_extent(occ, pid, sub, [Zs.any(0), Zs.any(1)[r], Xs.any(0)])
        occ, pid = shape_match(occ, pid, sub, M, T, V, W, H, D, rep)
        Mt = {v: M[v] for v in T}
        B, rep["completion_added"] = lib.to_blocks(occ, Mt, W, H, D, R)
    else:
        B, _ = lib.to_blocks(occ, {}, W, H, D, R)
    # block part id = majority subvoxel id; completion blocks take the nearest part
    Pb = pid.reshape(W, R, H, R, D, R).transpose(0, 2, 4, 1, 3, 5).reshape(W, H, D, -1)
    bpid = np.full(B.shape, -1, int)
    for x, y, z in zip(*np.nonzero(B)):
        v = Pb[x, y, z]; v = v[v >= 0]
        if len(v): bpid[x, y, z] = np.bincount(v).argmax()
    if (B & (bpid < 0)).any() and (bpid >= 0).any():
        _, ind = ndimage.distance_transform_edt(bpid < 0, return_indices=True); m = B & (bpid < 0); bpid[m] = bpid[tuple(i[m] for i in ind)]
    Tc = sorted(set(T) | {v for v, j in rep["view_vs_parts_iou"].items() if j >= 0.70})   # colour may use near-flat views too
    rep["colour_views"] = Tc
    cm = os.environ.get("V4_COLOUR", "px"); rep["colour_mode"] = cm
    if cm == "llm":   # shape-matched geometry, but each part keeps its LLM 'as drawn' colour (round-2 C colouring)
        ids, labs = block_table(); blk = np.full(B.shape, -1, int); cache_ = {}
        for i in np.unique(bpid[B]):
            h = parts[i].get("colour", "#888888") if i >= 0 else "#888888"
            try: rgb = [int(h[q:q + 2], 16) for q in (1, 3, 5)]
            except Exception: rgb = [136, 136, 136]
            lab = skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0]; blk[B & (bpid == i)] = int(np.linalg.norm(labs - lab, axis=1).argmin())
        rep["colour"] = {"mode": "llm part colours"}
    else:
        blk, ids = (colour_match_px if cm == "px" else colour_match)(B, bpid, parts, V, Tc, W, H, D, rep)
    d = lib.to_model_json(B, blk, ids, f"{subj}_{src}_{mode}")
    rep["audit"] = lib.audit(d); rep["size"] = d["size"]; rep["seconds"] = round(time.time() - t0, 2)
    od = f"{V4}/results/{subj}__{src[0].upper()}{mode}{'L' if os.environ.get('V4_COLOUR') == 'llm' else ''}"; os.makedirs(od, exist_ok=True)
    json.dump(d, open(f"{od}/model.json", "w")); json.dump(rep, open(f"{od}/report.json", "w"), indent=1, default=str)
    print(json.dumps({k: rep.get(k) for k in ("subject", "src", "mode", "size", "audit", "trusted_views", "trimmed_pct", "added_pct", "extended_pct", "snap_scale_xyz", "colour", "seconds")}, default=str), flush=True)

if __name__ == "__main__":
    for s in sys.argv[3:]:
        try: build(sys.argv[1], sys.argv[2], s)
        except Exception as e:
            import traceback; traceback.print_exc(); print(json.dumps({"subject": s, "error": str(e)}), flush=True)
