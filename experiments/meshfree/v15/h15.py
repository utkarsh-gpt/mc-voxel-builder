#!/usr/bin/env python3
"""round-15 harness: runs the v8 build on a views dict with TRACING of every pre-block stage, and scores thin recall per stage vs the views that went in."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, importlib.util, traceback
import numpy as np
from scipy import ndimage
from skimage.transform import resize
E = f"{MFROOT}"; HERE = f"{E}/v15"
for p in (f"{E}/v2", f"{E}/scripts", f"{E}/v8/sheet", f"{E}/v14"): sys.path.insert(0, p)
import lib, lv8; lv8.install()
sys.path.append(f"{E}/v8"); import extras
from evaluate import drawing_metrics, projections
from compare import load, norm_iou
sp = importlib.util.spec_from_file_location("v8b", f"{E}/v8/build.py"); B8 = importlib.util.module_from_spec(sp); sp.loader.exec_module(B8)
B8.V8 = HERE; R = B8.R
ANCH = {}; FOOT = {}; _o = lib.block_dims      # FOOT["building"]: longest footprint side in blocks (round 19: the list call sizes large buildings; default 40)
def bd(V, organic):
    if not ANCH: return _o(V, organic)
    fb = FOOT.get("building") or 40
    a0, rho = ANCH["a0"], ANCH["rho"]; Wr, Dr = a0, a0 * rho; foot, hcap = (32, 44) if organic else (fb, round(64 * fb / 40))
    s = foot / max(Wr, Dr); s = min(s, hcap); return max(3, round(Wr * s)), max(3, round(s)), max(3, round(Dr * s))
lib.block_dims = bd
TR = {}

MODE = {"depth": "default", "frag": "default", "cell": 0.35, "cell_thin": None}   # depth: default | off | protect ; frag: default | thinkeep
_dc_orig = lib.depth_carve
def _dc(occ, V, W, H, D, R_, flips=None, margin_blocks=1.0, views=lib.V4, max_frac=0.4):
    if MODE["depth"] == "default": return _dc_orig(occ, V, W, H, D, R_, flips=flips, margin_blocks=margin_blocks, views=views, max_frac=max_frac)
    if MODE["depth"] == "off": return occ, {"off": True}
    Hs, Ws, Ds = H * R_, W * R_, D * R_; rep = {}; mg = margin_blocks * R_; prot_total = 0
    for v in views:
        if v not in V: continue
        dv = lib.depth(V[v]["path"]); b = V[v]["box"]; dv = dv[b[0]:b[1], b[2]:b[3]]; mk = V[v]["mask"]
        if (flips or {}).get(f"{v}_flipped"): dv = dv[:, ::-1]; mk = mk[:, ::-1]
        if v == "front":   A = occ.transpose(1, 0, 2)[::-1]
        elif v == "back":  A = occ.transpose(1, 0, 2)[::-1, ::-1, ::-1]
        elif v == "right": A = occ.transpose(1, 2, 0)[::-1, ::-1]
        else:              A = occ.transpose(1, 2, 0)[::-1, :, ::-1]
        A = A.copy(); n = A.shape[2]; dd = resize(dv, A.shape[:2], order=1); hit = A.any(2); idx = np.arange(n)
        first = np.where(A, idx, -1).max(2); last = np.where(A, idx, n).min(2); mm = lib.rs(mk, A.shape[:2]); m = hit & mm
        if m.sum() < 50: continue
        a, c = lib._irls_fit(dd[m].ravel(), first[m].ravel().astype(float))
        if a <= 0: rep[v] = {"skipped": "negative slope"}; continue
        pred = a * dd + c; lim = np.clip(pred + mg, last, first); lim = np.maximum(lim, first - max_frac * (first - last + 1))
        cut = A & (idx[None, None, :] > lim[..., None])
        thin = mm & ~ndimage.binary_opening(mm, np.ones((3 * R_, 3 * R_), bool)); thin = ndimage.binary_opening(thin, np.ones((2, 2), bool)); thin = ndimage.binary_dilation(thin, iterations=1)
        prot = cut & thin[..., None]; prot_total += int(prot.sum()); cut &= ~thin[..., None]; A &= ~cut
        rep[v] = {"removed": int(cut.sum()), "protected_thin": int(prot.sum())}
        if v == "front":   occ = A[::-1].transpose(1, 0, 2)
        elif v == "back":  occ = A[::-1, ::-1, ::-1].transpose(1, 0, 2)
        elif v == "right": occ = A[::-1, ::-1].transpose(2, 0, 1)
        else:              occ = A[::-1, :, ::-1].transpose(2, 0, 1)
        occ = np.ascontiguousarray(occ)
    rep["protected_total"] = prot_total
    return occ, rep
lib.depth_carve = _dc
def _wrap(name, fn, rec):
    def f(*a, **k):
        out = fn(*a, **k); rec(out, a, k); return out
    setattr(lib, name, f)
_wrap("view_masks", lib.view_masks, lambda o, a, k: TR.__setitem__("M", o[0]))
_wrap("hull", lib.hull, lambda o, a, k: TR.__setitem__("hull", o[0].copy()))
_wrap("carve_holes", lib.carve_holes, lambda o, a, k: TR.__setitem__("holes", o[0].copy()))
_wrap("depth_carve", lib.depth_carve, lambda o, a, k: TR.__setitem__("depth", o[0].copy()))
def _tb(occ, M, W, H, D, R_, thr=0.5, fallback=None):
    TR["tb_in"] = occ.copy(); TR["tb_pre"] = occ.reshape(W, R_, H, R_, D, R_).mean((1, 3, 5)) >= thr
    out = _otb(occ, M, W, H, D, R_, thr, fallback); TR["tb_out"] = out[0].copy(); return out
import inspect, textwrap
_src = textwrap.dedent(inspect.getsource(lib.to_blocks)); assert "rs(m, shape, 0.35)" in _src
_src = _src.replace("rs(m, shape, 0.35)", "cellf(m, shape)").replace("def to_blocks(", "def to_blocks_patched(")
_ns = dict(lib.__dict__); _ns["MODE"] = MODE
def cellf(m, shape):
    c = lib.rs(m, shape, MODE["cell"])
    if MODE["cell_thin"]:
        c2 = lib.rs(m, shape, MODE["cell_thin"]); thin = c2 & ~ndimage.binary_opening(c2, np.ones((3, 3), bool)); c = c | thin
    return c
_ns["cellf"] = cellf; exec(_src, _ns); _otb = _ns["to_blocks_patched"]; lib.to_blocks = _tb
def thin_set(m, shape):
    m6 = resize(m.astype(float), (shape[0] * 6, shape[1] * 6), order=1, anti_aliasing=True) >= 0.5
    thin = m6 & ~ndimage.binary_opening(m6, np.ones((19, 19), bool)); thin = ndimage.binary_opening(thin, np.ones((3, 3))); return m6, thin
def thin_recall(V, occ, dims=None):
    """same definition as evaluate.drawing_metrics (yaw 0), but returns per view and also match; occ may be subvoxel (block shape taken from dims)"""
    P = projections(occ); hit = all_ = 0; per = {}; match = {}
    for v in V:
        if v == "top": continue
        p = P[v]; ys, xs = np.nonzero(p)
        if not len(ys): continue
        p = p[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        bs = (round(p.shape[0] / (R if occ.shape[0] % R == 0 and dims is None else 1)), round(p.shape[1] / (R if occ.shape[0] % R == 0 and dims is None else 1))) if dims is None else None
        m = V[v]["mask"]; Mm = resize(m.astype(float), p.shape, order=1, anti_aliasing=True) >= 0.5; match[v] = float((Mm & p).sum() / max((Mm | p).sum(), 1))
        shape = bs if dims is None else p.shape
        m6, thin = thin_set(m, shape)
        if thin.sum() > 0:
            P2 = resize(p.astype(float), m6.shape, order=0) > 0.5; h = int((thin & P2).sum()); a = int(thin.sum()); hit += h; all_ += a; per[v] = round(h / a, 3)
    return {"thin": None if not all_ else round(hit / all_, 3), "per_view": per, "match": round(float(np.mean(list(match.values()))), 3), "thin_px": all_}
def run(name, s, views, a0=None, rho=None, extra=None):
    """build views under name; returns (row dict, traces dict). `s` = base subject (cached parts, ref, offline)"""
    S0 = lib.SUBJECTS[s]; lib.SUBJECTS[name] = {"views": views, "base": S0["base"], "ref": S0.get("ref"), "organic": S0.get("organic"), "offline": True}; B8.PARTS_ALIAS[name] = s
    ANCH.clear()
    if a0 is not None: ANCH.update(a0=a0, rho=rho)
    B8.THR['rescue_fragments'] = (MODE['frag'] == 'rescue'); TR.clear(); B8.build(name); od = f"{HERE}/results/{name}__V8"
    rep = json.load(open(f"{od}/report.json")); st = dict(np.load(f"{od}/stages.npz")); W, H, D = rep["dims"]
    V = {v: lib.load_view(p) for v, p in views.items()}
    Bm, _, _, _ = load(f"{od}/model.json"); Vo = {v: lib.load_view(p) for v, p in S0["views"].items()}
    rows = []
    def add(stage, occ, sub=False):
        r = thin_recall(V, occ, dims=None if not sub else 1) if not sub else thin_recall(V, occ, dims=1); rows.append((stage, occ.sum(), r))
    # stage 0: the masks themselves (as given to the carve) -> projections = masks at subvoxel res
    M = TR["M"]; Hs, Ws = H * R, W * R
    def mproj(M):   # fake occ from masks: only used for the 'mask' stages
        return None
    stages = []
    def meas(stage, occ, subvox):
        P = projections(occ); res = thin_recall_p(V, P, (W, H, D), subvox); stages.append((stage, int(occ.sum()), res))
    # subvoxel stages (hull etc.) measured at block-shape = W/H/D
    for k, lab in (("hull", "hull = AND of silhouettes (subvoxel)"), ("holes", "+ see-through hole carve"), ("depth", "+ depth carve (DA2)")):
        meas(lab, TR[k], True)
    meas("blocks: mean>=.5 of R^3 (no completion)", TR["tb_pre"], False); meas("blocks + silhouette completion (to_blocks)", TR["tb_out"], False)
    for k, lab in (("base", "stage 'base' (carve+depth blocks)"), ("shapes", "shapes (gated LLM / trim)"), ("thin", "thin add-back + thin fill"), ("clean", "fragment removal (final geometry)")):
        if k in st: meas(lab, st[k], False)
    final = {"thin": thin_recall(V, Bm.astype(bool) if Bm.shape == (W, H, D) else Bm, 1), "orig": drawing_metrics(Vo, Bm)}
    return rep, stages, final, V, TR.copy(), st
def thin_recall_p(V, P, blockdims, subvox):
    W, H, D = blockdims; hit = all_ = 0; per = {}; match = {}
    for v in V:
        if v == "top" or v not in P: continue
        p = P[v]; ys, xs = np.nonzero(p)
        if not len(ys): continue
        p = p[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; k = R if subvox else 1
        shape = (max(1, round(p.shape[0] / k)), max(1, round(p.shape[1] / k)))
        m = V[v]["mask"]; Mm = resize(m.astype(float), p.shape, order=1, anti_aliasing=True) >= 0.5; match[v] = float((Mm & p).sum() / max((Mm | p).sum(), 1))
        m6, thin = thin_set(m, shape)
        if thin.sum() > 0:
            P2 = resize(p.astype(float), m6.shape, order=0) > 0.5; h = int((thin & P2).sum()); a = int(thin.sum()); hit += h; all_ += a; per[v] = round(h / a, 3)
    return {"thin": None if not all_ else round(hit / all_, 3), "per_view": per, "match": round(float(np.mean(list(match.values()))), 3), "thin_px": all_}

def frame_recall(V, occ, dims):
    """thin recall in the PIPELINE frame (no bbox crop of the projection): mask stretched onto the (H,W|D) grid exactly as view_masks does"""
    W, H, D = dims; P = projections(occ); hit = tot = 0; ext = {}
    for v in V:
        if v == "top": continue
        shape = (H, W if v in ("front", "back") else D); p = P[v]
        m = V[v]["mask"]; m6, thin = thin_set(m, shape)
        if p.shape != shape: return None
        P2 = resize(p.astype(float), m6.shape, order=0) > 0.5
        hit += int((thin & P2).sum()); tot += int(thin.sum())
        ys, xs = np.nonzero(p); ext[v] = (int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1)
    return round(hit / max(tot, 1), 3), ext
