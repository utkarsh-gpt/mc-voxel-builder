"""Small shared helpers: Lab/hex conversion, the top-view first-hit map, a 3D majority filter and the photo camera fit."""
import hashlib, json, os, threading
import numpy as np
from scipy import ndimage
from skimage import color as skc
from . import scorer, vox
from .context import p as _p, current

TOP_W = 0.6     # the top drawing is often an oblique roof plan: prefer an elevation whenever one sees the block


def hexlab(h): return skc.rgb2lab(np.array([[[int(h[i:i + 2], 16) for i in (1, 3, 5)]]], float)/255)[0, 0]
def labhex(l): r = (np.clip(skc.lab2rgb(np.asarray(l, float)[None, None])[0, 0], 0, 1)*255).round().astype(int); return "#%02x%02x%02x" % tuple(r)


def top_maps(occ):
    """top view: rows = z ascending (front at the bottom, as ortho_paint), cols = x; first hit from above"""
    W, H, D = occ.shape; A = occ.transpose(2, 0, 1)                    # [z, x, y]
    hit = A.any(2); ytop = H - 1 - np.argmax(A[:, :, ::-1], 2)
    X = np.broadcast_to(np.arange(W)[None], (D, W)); Z = np.broadcast_to(np.arange(D)[:, None], (D, W))
    return hit, np.stack([X, ytop, Z], -1)


def majority(M, mask, names, keep=(), passes=2, own_max=2, maj_min=4):
    W, H, D = M.shape
    for _ in range(passes):
        cnt = np.zeros(M.shape + (len(names),))
        for i, k in enumerate(names):
            cnt[..., i] = ndimage.convolve(((M == k) & mask).astype(float), np.ones((3, 3, 3)), mode="constant") - ((M == k) & mask)
        own = np.zeros(M.shape)
        for i, k in enumerate(names): own = np.where(M == k, cnt[..., i], own)
        best = cnt.argmax(-1); bc = cnt.max(-1)
        ch = mask & (own <= own_max) & (bc >= maj_min) & ~np.isin(M, list(keep))
        for i, k in enumerate(names): M[ch & (best == i)] = k
    return M


_PM_FN = None
def _pm_call(args): return _PM_FN(*args)
def _pmap(fn, items):
    """map over a fork-based process pool when the job allows it (settings.render_workers > 1) and the process is
    single-threaded (forking a multi-threaded process can deadlock); otherwise serial"""
    global _PM_FN
    import multiprocessing as mp
    try: workers = int(current().settings.render_workers)
    except Exception: workers = 1
    if workers <= 1 or threading.active_count() > 1 or "fork" not in mp.get_all_start_methods() or len(items) < 16:
        return [fn(*x) for x in items]
    _PM_FN = fn
    with mp.get_context("fork").Pool(min(workers, os.cpu_count() or 1)) as pool: return pool.map(_pm_call, items, chunksize=4)


def fit_cardinal(ref_img, occ, col):
    """photo camera for a block model: search azimuth 0..350 (10 deg) x elevation -35..35, then refine +-6 deg.
    objective = silhouette IoU + colour agreement - small penalty for extreme elevation (stops 'view from top' optima).
    Cached per job in out/cache/cam_<hash>.json (same model + same photo -> same camera, the search is deterministic)."""
    rr, rm, _ = scorer.normalize(np.asarray(ref_img.convert("RGB")), scorer.ref_mask(ref_img)); L1 = skc.rgb2lab(rr)
    def obj(a, e):
        img, m = vox.render(occ, col, a, e, 160)
        vr, vm, _ = scorer.normalize(np.asarray(img), m); both = rm & vm
        iou = both.sum()/(rm | vm).sum()
        dE = np.linalg.norm(L1[both]-skc.rgb2lab(vr)[both], axis=1).mean() if both.any() else 100
        return iou + 0.5*max(0, 1-dE/50) - 0.002*abs(e - 5)
    key = hashlib.sha1(np.ascontiguousarray(occ).tobytes() + np.ascontiguousarray(col).tobytes() + ref_img.tobytes()).hexdigest()[:20]
    cp = _p(f"out/cache/cam_{key}.json")
    if os.path.exists(cp): return tuple(json.load(open(cp)))
    grid = [(a, e) for a in range(0, 360, 10) for e in range(-35, 36, 10)]
    best = max(zip(_pmap(obj, grid), *zip(*grid)))
    _, a0, e0 = best
    fine = [(a, e) for a in range(a0-6, a0+7, 3) for e in range(e0-6, e0+7, 3)]
    best = max([best] + list(zip(_pmap(obj, fine), *zip(*fine))))
    os.makedirs(_p("out/cache"), exist_ok=True); json.dump([int(best[1] % 360), int(best[2])], open(cp, "w"))
    return best[1] % 360, best[2]


_REMBG = {}
_REMBG_LOCK = threading.Lock()
def rembg_session(model=None):
    """one rembg ONNX session per model per process (the Docker image bakes the model into U2NET_HOME)"""
    if model is None:
        try: model = current().settings.rembg_model
        except Exception: model = "isnet-general-use"
    with _REMBG_LOCK:
        if model not in _REMBG:
            from rembg import new_session
            _REMBG[model] = new_session(model)
        return _REMBG[model]


def release_rembg():
    """drop the cached rembg session(s) (~0.9 GB resident with the ONNX arena) and hand the freed heap back to the OS.
    Called after every pipeline stage and before shape_fit's full-grid passes; the next mask call reloads it (~1 s).
    A job thread still inside remove() keeps its own reference, so this is safe with concurrent jobs."""
    with _REMBG_LOCK:
        had = bool(_REMBG); _REMBG.clear()
    if had: trim_memory()
    return had


def trim_memory():
    """gc + glibc malloc_trim: return freed numpy / ONNX heap pages to the OS so RSS falls between stages"""
    import gc
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
