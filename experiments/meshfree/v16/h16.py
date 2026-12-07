#!/usr/bin/env python3
"""round 16: silhouette-consistent thin-aware block grid (SC), hull-supported tip protection in fragment removal, animal thin-hull override.
Builds on the v15 tracing harness (h15). All rules general (no per-subject constants)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
import numpy as np
from scipy import ndimage
from skimage.transform import resize
E = f"{MFROOT}"; sys.path.insert(0, f"{E}/v15")
import h15
from h15 import lib, B8, R, projections, thin_set, frame_recall, load, norm_iou
h15.HERE = f"{E}/v16"; B8.V8 = f"{E}/v16"
CFG = {"grid": "default", "tips": False, "animal_thin": False, "rescue": True}
_hull0 = lib.hull.__closure__[0].cell_contents if lib.hull.__closure__ else lib.hull   # unwrapped original (h15 wrapped it)
for c in (lib.hull.__closure__ or []):
    if callable(c.cell_contents) and getattr(c.cell_contents, "__name__", "") == "hull": _hull0 = c.cell_contents
def rays(img, axis, W, H, D, R_):
    Hs = H * R_; r = Hs - 1 - np.arange(Hs)
    return img[r].T[:, :, None] if axis == "z" else img[r][None]
def thin_px(m, R_):
    t = m & ~ndimage.binary_opening(m, np.ones((3 * R_, 3 * R_), bool)); return ndimage.binary_opening(t, np.ones((2, 2), bool))
# ---- 2. animals: plain hull overrides the superellipse prior on thin parts
def hull16(M, W, H, D, R_, prior=None):
    occ, rep = _hull0(M, W, H, D, R_, prior=prior)
    if prior == "superellipse" and CFG["animal_thin"]:
        plain, _ = _hull0(M, W, H, D, R_, prior=None); tr = np.zeros_like(occ)
        for v, ax in (("front", "z"), ("back", "z"), ("right", "x"), ("left", "x")):
            if v in M: tr |= rays(thin_px(M[v], R_), ax, W, H, D, R_)
        add = plain & tr & ~occ; rep["thin_hull_override_vox"] = int(add.sum()); occ = occ | add
    return occ, rep
h15._wrap("hull", hull16, lambda o, a, k: h15.TR.__setitem__("hull", o[0].copy()))
# ---- 1. silhouette-consistent thin-aware block grid
def cov(m, shape): return resize(m.astype(float), shape, order=1, anti_aliasing=True)
def targets(M, W, H, D):
    out = {}
    for v in M:
        if v == "top": continue
        shape = (H, W) if v in ("front", "back") else (H, D); c = cov(M[v], shape)
        c20 = c >= 0.2; thin = c20 & ~ndimage.binary_opening(c20, np.ones((3, 3), bool))   # narrower than 3 blocks -> lower coverage bar
        out[v] = (c >= 0.35) | thin
    return out
def to_blocks_sc(occ, M, W, H, D, R_, thr=0.5, fallback=None):
    F = occ.reshape(W, R_, H, R_, D, R_).mean((1, 3, 5))
    hs = fallback if fallback is not None else _hull0(M, W, H, D, R_, prior=None)[0]
    Fh = hs.reshape(W, R_, H, R_, D, R_).mean((1, 3, 5))
    T = targets(M, W, H, D); r = H - 1 - np.arange(H)
    # block-level visual hull of the target silhouettes (M masks are already in object order; opposite views: AND if they agree, else OR - lib.pair rule)
    def pairT(a, b):
        A = T[a][r] if a in T else None; Bv = T[b][r] if b in T else None
        if A is None: return Bv
        if Bv is None: return A
        j = (A & Bv).sum() / max((A | Bv).sum(), 1); return (A & Bv) if j >= 0.85 else (A | Bv)
    Zt = pairT("front", "back"); Xt = pairT("right", "left"); BH = np.ones((W, H, D), bool)
    if Zt is not None: BH &= Zt.T[:, :, None]
    if Xt is not None: BH &= Xt[None]
    B = BH & (F >= 0.25)                                  # partial blocks kept where every view's silhouette wants a block
    B |= (F >= thr) & BH                                  # (subset, kept for clarity)
    score = np.where(F > 0, F + 1.0, Fh * 0.5) * (1.0 + 2.0 * BH); added = 0   # completion prefers cells inside the block hull but may leave it when a view needs a cell the opposite view vetoed
    for v in ("front", "back", "right", "left"):
        if v not in T: continue
        S = T[v][r]
        if v in ("front", "back"):
            S = S.T; need = S & ~B.any(2); ok = need & (score.max(2) > 0)
            xs, ys = np.nonzero(ok); B[xs, ys, score.argmax(2)[xs, ys]] = True; added += len(xs)
        else:
            need = S & ~B.any(0); ok = need & (score.max(0) > 0)
            ys, zs = np.nonzero(ok); B[score.argmax(0)[ys, zs], ys, zs] = True; added += len(ys)
    return B, added
_tb_default = h15._otb
def tb_switch(*a, **k): return (to_blocks_sc if CFG["grid"] == "sc" else _tb_default)(*a, **k)
h15._otb = tb_switch
# ---- rescue stages switch (thin add-back / thin fill)
_tab, _tff = B8.thin_addback, B8.thin_fill_from_carve
def tab(occ, Bv, sub, M, T, W, H, D):
    if CFG["rescue"]: return _tab(occ, Bv, sub, M, T, W, H, D)
    z = np.zeros_like(occ); return z, z
def tff(occ, base, M, T, W, H, D, block_rays=None):
    return _tff(occ, base, M, T, W, H, D, block_rays) if CFG["rescue"] else np.zeros_like(occ)
B8.thin_addback, B8.thin_fill_from_carve = tab, tff
# ---- 1b. fragment removal keeps hull-supported thin tips
_rf = B8.rescue_fragments
def block_hull_targets(M, T, W, H, D):
    Tg = targets({v: M[v] for v in T if v != "top"}, W, H, D); r = H - 1 - np.arange(H); BH = np.ones((W, H, D), bool)
    if "front" in Tg or "back" in Tg: BH &= np.logical_or(Tg.get("front", np.zeros(1, bool)), Tg.get("back", np.zeros(1, bool)))[r].T[:, :, None]
    if "right" in Tg or "left" in Tg: BH &= np.logical_or(Tg.get("right", np.zeros(1, bool)), Tg.get("left", np.zeros(1, bool)))[r][None]
    return Tg, BH
def geo_path(B, c, allowed, maxlen):
    """shortest 6-connected path of new blocks inside `allowed` joining component c to body B (None if longer than maxlen)"""
    k6 = ndimage.generate_binary_structure(3, 1); front = B.copy(); step = np.full(B.shape, -1, int); step[B] = 0
    for i in range(1, maxlen + 2):
        nxt = ndimage.binary_dilation(front, k6) & (allowed | c) & (step < 0)
        if not nxt.any(): return None
        step[nxt] = i; front = front | nxt
        if (nxt & c).any(): break
    else: return None
    cur = tuple(np.argwhere(nxt & c)[0]); path = []
    while step[cur] > 1:
        for d in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
            q = tuple(np.add(cur, d))
            if all(0 <= q[j] < B.shape[j] for j in range(3)) and step[q] == step[cur] - 1: cur = q; path.append(q); break
    return [p for p in path if not c[p]]
def rf16(Bb, M, T, W, H, D):
    """fragment removal keeps hull-supported pieces that add drawn silhouette cells: 6-connected pieces (same connectivity as
    drop_fragments) are re-attached by the shortest bridge that stays inside the plain hull AND the drawn block silhouettes."""
    out = _rf(Bb, M, T, W, H, D)
    if not CFG["tips"]: return out
    B, dropped, bridge, kept = out
    if not dropped.any(): return out
    hullb = h15.TR["hull"].reshape(W, R, H, R, D, R).mean((1, 3, 5)) > 0
    Tg, BH = block_hull_targets(M, T, W, H, D); allowed = hullb & BH & ~B
    lab, k = ndimage.label(dropped); dbg = h15.TR.setdefault("rf16", [])
    for i in range(1, k + 1):
        c = lab == i; P0 = oproj(B); Pc0 = oproj(c); gain = int(sum((Pc0[v] & Tg[v] & ~P0[v]).sum() for v in Tg))
        sup = float((c & hullb).sum() / c.sum()); ext = int(np.ptp(np.argwhere(c), 0).max()) + 1
        rec = dict(n=int(c.sum()), hull=round(sup, 2), gain=gain, lo=[int(a) for a in np.argwhere(c).min(0)]); dbg.append(rec)
        if sup < 0.8 or gain == 0: rec["kept"] = False; continue
        path = geo_path(B, c, allowed, maxlen=max(2, ext))        # bridge no longer than the piece itself
        if path is None: rec["kept"] = False; continue
        for p in path: B[p] = True; bridge[p] = True
        B |= c; dropped &= ~c; kept += 1; rec["kept"] = True; rec["bridge"] = len(path)
    return B, dropped, bridge, kept
B8.rescue_fragments = rf16
def oproj(B):
    f = B.any(2).T[::-1]; x = B.any(0)[::-1]; return {"front": f, "back": f, "right": x, "left": x}
def score(name, s, views, a0=None, rho=None):
    rep, stages, final, V, tr, st = h15.run(name, s, views, a0, rho); od = f"{E}/v16/results/{name}__V8"
    A, _, _, _ = load(lib.SUBJECTS[s]["base"]); Bm, _, _, _ = load(f"{od}/model.json"); C = rep["checks"]; cl = rep["cleanliness"]
    return dict(dims=rep["dims"], thin_fair=frame_recall(V, st["clean"], rep["dims"])[0], thin_fair_repo=final["thin"]["thin"], match_own=final["thin"]["match"],
                thin_orig=final["orig"]["thin_recall"], match_orig=final["orig"]["drawing_match"], iou=round(norm_iou(A, Bm)[0], 3), ghost=round(100 * C["a_ghost_grid"]["value"], 1),
                clean=cl["score"], protrusion=cl.get("protrusion_pct"), blocks=rep["audit"]["blocks"], glass=rep["audit"]["glass"], creaking=rep["audit"]["creaking_heart"],
                frag_dropped=C.get("f_fragments", {}).get("value"), route=rep["route"]["route"], model=f"{od}/model.json", stages=[(a, c["thin"]) for a, b, c in stages])
