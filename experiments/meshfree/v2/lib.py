"""Mesh-free Bloxy v2: drawings -> blocks, no mesh, no pipeline flow.
Frame: x = object's right, y = up, z = toward the FRONT.  View pixel mapping (after bbox crop):
 front: col -> x            back: col -> x reversed
 right: col -> z reversed   left: col -> z            top: col -> x, row -> z (row 0 = back)  [orientation voted]
"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, json, hashlib, time
import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.transform import resize
from skimage import color as skc

V2 = f"{MFROOT}/v2"; RUN = f"{MFROOT}/seed/run"; MVB = f"{MFROOT}/../../pipeline/ortho"
V4 = ("front", "right", "back", "left")

def _seed(slug, s):
    return {"views": {v: f"{RUN}/{slug}/ortho/input_w1_{v}.png" for v in V4}, "base": f"{RUN}/{slug}/output/model.json",
            "ref": f"{RUN}/{slug}/refs/input.png", **s}
SUBJECTS = {
    "fox": _seed("fox_f", {"organic": True}), "panda": _seed("panda_s", {"organic": True}),
    "castle": _seed("castle_s", {"organic": False}), "tavern": _seed("tavern", {"organic": False, "base_bpm": 2}),
    "clock_tower": _seed("clock_tower", {"organic": False, "base_bpm": 2}), "bus": _seed("double_decker", {"organic": False, "base_bpm": 2}),
    "cottage": {"views": {v: f"{MVB}/cottage_v2_{v}.png" for v in ("front", "right", "back", "top")},
                "base": f"{MFROOT}/seed/cache/exp_cottage/model.json", "ref": f"{MFROOT}/../../viewer/refs/cottage.jpg",
                "organic": False},
}

# ---------------------------------------------------------------- silhouettes
_RS = {}
def _rembg(im):
    from rembg import remove, new_session
    if "s" not in _RS: _RS["s"] = new_session("isnet-general-use")
    return np.asarray(remove(im, session=_RS["s"], only_mask=True)) > 100

def load_view(path):
    """-> dict(mask (cropped, holes filled), holes (see-through openings inside the outline), rgb (cropped), src, box, full_size)"""
    im = Image.open(path).convert("RGB"); key = hashlib.sha1(im.tobytes()).hexdigest()[:16]
    cp = f"{V2}/cache/rembg_{key}.png"
    if os.path.exists(cp): m_r = np.asarray(Image.open(cp)) > 0
    else:
        m_r = _rembg(im); Image.fromarray((m_r * 255).astype(np.uint8)).save(cp)
    a = np.asarray(im).astype(int); nw = (a.min(-1) < 235) | (np.ptp(a, -1) > 25)
    if nw.sum() > 1.6 * max(m_r.sum(), 1):          # grey studio backdrop: non-white is the whole canvas -> rembg only
        src = "rembg"; m = ndimage.binary_opening(m_r, np.ones((3, 3)))
        h = np.ptp(np.nonzero(m)[0]) if m.any() else 10
        m = ndimage.binary_opening(m, np.ones((max(5, int(0.025 * h)), 1)))   # cast ground shadows (thin horizontal strips)
    else:                                              # white page: union (rembg drops white walls / chests)
        src = "rembg|nonwhite"
        nwc = ndimage.binary_opening(ndimage.binary_closing(nw, np.ones((5, 5)), iterations=2), np.ones((5, 5)))
        m = m_r | nwc
    lab, k = ndimage.label(m)
    if k > 1:
        sz = np.bincount(lab.ravel()); sz[0] = 0; keep = sz >= 0.04 * sz.max(); keep[0] = False
        Hh, Ww = m.shape
        objs = ndimage.find_objects(lab); mi = int(sz.argmax()); ms = objs[mi - 1]; mw = ms[1].stop - ms[1].start
        for i, sl in enumerate(objs, 1):   # slivers of the neighbouring sheet panel: narrow pieces off to the side of the main body
            if not sl or i == mi: continue
            narrow = (sl[1].stop - sl[1].start) < 0.12 * Ww
            beside = sl[1].start > ms[1].stop + 0.02 * mw or sl[1].stop < ms[1].start - 0.02 * mw
            if narrow and (beside or sl[1].start == 0 or sl[1].stop == Ww): keep[i] = False
        m = keep[lab]
    filled = ndimage.binary_fill_holes(m)
    holes = filled & ~m
    if holes.any():   # only real openings: >= 0.2% of the silhouette area and showing background-like colour
        lab, k = ndimage.label(holes); sz = np.bincount(lab.ravel()); keep = np.zeros(k + 1, bool)
        for i in range(1, k + 1):
            if sz[i] >= 0.002 * filled.sum():
                px = a[lab == i]
                if src == "rembg":   # backdrop page: the opening must show the backdrop colour (median of the image border)
                    bd = np.median(np.r_[a[0], a[-1], a[:, 0], a[:, -1]], 0)
                    keep[i] = (np.linalg.norm(px - bd, axis=1) < 18).mean() > 0.6
                else: keep[i] = (px.min(-1) > 215).mean() > 0.6
        holes = keep[lab]
    ys, xs = np.nonzero(filled); b = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
    c = lambda q: q[b[0]:b[1], b[2]:b[3]]
    return {"mask": c(filled), "holes": c(holes), "rgb": c(np.asarray(im)), "src": src, "box": b, "full": a.shape[:2], "path": path}

def rs(m, shape, thr=0.5):
    return resize(m.astype(float), shape, anti_aliasing=True, order=1) >= thr

def iou(a, b): return float((a & b).sum() / max((a | b).sum(), 1))

# ---------------------------------------------------------------- scale rule
def block_dims(V, organic):
    """aspect from the drawings; buildings: longest horizontal side 40 (height capped at 64); animals compact: 32 / cap 44"""
    hf, wf = V["front"]["mask"].shape
    def wd(v): h, w = V[v]["mask"].shape; return w / h
    Wr = np.mean([wd(v) for v in ("front", "back") if v in V]); Dr = np.mean([wd(v) for v in ("right", "left") if v in V])
    foot, hcap = (32, 44) if organic else (40, 64)
    s = foot / max(Wr, Dr)          # blocks per unit of height
    if s > hcap: s = hcap
    return max(3, round(Wr * s)), max(3, round(s)), max(3, round(Dr * s))

# ---------------------------------------------------------------- carving
def view_masks(V, W, H, D, R):
    """masks at subvoxel res mapped into the object frame: Z-pair (H,W) col=x, X-pair (H,D) col=z (z=0 back); flips voted"""
    Hs, Ws, Ds = H * R, W * R, D * R; out = {}; rep = {}
    F = rs(V["front"]["mask"], (Hs, Ws)); out["front"] = F
    if "back" in V:
        B = rs(V["back"]["mask"], (Hs, Ws))[:, ::-1]
        if iou(F, B[:, ::-1]) > iou(F, B) + 0.02: B = B[:, ::-1]; rep["back_flipped"] = True
        out["back"] = B
    Rr = rs(V["right"]["mask"], (Hs, Ds))[:, ::-1]; out["right"] = Rr
    if "left" in V:
        L = rs(V["left"]["mask"], (Hs, Ds))
        if iou(Rr, L[:, ::-1]) > iou(Rr, L) + 0.02: L = L[:, ::-1]; rep["left_flipped"] = True
        out["left"] = L
    if "top" in V:
        T0 = rs(V["top"]["mask"], (Ds, Ws)); best = None
        Zp = out["front"] if "back" not in out else (out["front"] | out["back"]); Xp = out["right"] if "left" not in out else (out["right"] | out["left"])
        for k, T in enumerate((T0, T0[::-1], T0[:, ::-1], T0[::-1, ::-1])):
            sc = iou(T.any(0), Zp.any(0)) + iou(T.any(1), Xp.any(0))
            if best is None or sc > best[0]: best = (sc, k, T)
        out["top"] = best[2]; rep["top_orient"] = best[1]
    return out, rep

def pair(a, b, thr=0.85):
    if b is None: return a, None
    j = iou(a, b); return (a & b) if j >= thr else (a | b), round(j, 3)

def hull(M, W, H, D, R, prior=None):
    Hs, Ws, Ds = H * R, W * R, D * R
    Zm, jz = pair(M["front"], M.get("back")); Xm, jx = pair(M["right"], M.get("left"))
    r = Hs - 1 - np.arange(Hs)
    occ = Zm[r][:, :, None].transpose(1, 0, 2) & Xm[r][None, :, :]          # [x, y, z]
    if "top" in M: occ &= M["top"].T[:, None, :]
    if prior == "superellipse":
        p = 2.5; occ2 = np.zeros_like(occ); xi = np.arange(Ws)[:, None]; zi = np.arange(Ds)[None, :]
        def runs(row):
            d = np.diff(np.r_[0, row.astype(int), 0]); return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))
        for y in range(Hs):
            sl = np.zeros((Ws, Ds), bool)
            for xa, xb in runs(Zm[Hs - 1 - y]):
                for za, zb in runs(Xm[Hs - 1 - y]):
                    cx, cz = (xa + xb - 1) / 2, (za + zb - 1) / 2; a, b = max((xb - xa) / 2, .5), max((zb - za) / 2, .5)
                    sl |= (np.abs((xi - cx) / a) ** p + np.abs((zi - cz) / b) ** p) <= 1.0
            occ2[:, y, :] = sl & occ[:, y, :]
        occ = occ2
    return occ, {"pair_iou_front_back": jz, "pair_iou_right_left": jx}

def carve_holes(occ, V, W, H, D, R):
    """see-through openings drawn in BOTH front and back (or right and left) are cut through the full depth"""
    Hs, Ws, Ds = H * R, W * R, D * R; n = 0; r = Hs - 1 - np.arange(Hs)
    if "back" in V:
        hf = rs(V["front"]["holes"], (Hs, Ws), 0.5); hb = rs(V["back"]["holes"], (Hs, Ws), 0.5)[:, ::-1]
        h = hf & hb
        if h.any(): cut = h[r].T[:, :, None]; n += int((occ & cut).sum()); occ &= ~cut
    if "left" in V:
        hr = rs(V["right"]["holes"], (Hs, Ds), 0.5)[:, ::-1]; hl = rs(V["left"]["holes"], (Hs, Ds), 0.5)
        h = hr & hl
        if h.any(): cut = h[r][None]; n += int((occ & cut).sum()); occ &= ~cut
    return occ, n

# ---------------------------------------------------------------- depth (Depth Anything V2 small, ONNX, CPU)
_DS = {}
def depth(path):
    im = Image.open(path).convert("RGB"); key = hashlib.sha1(im.tobytes()).hexdigest()[:16]; cp = f"{V2}/cache/da2_{key}.npy"
    if os.path.exists(cp): return np.load(cp)
    import onnxruntime as ort
    if "s" not in _DS:
        so = ort.SessionOptions(); so.intra_op_num_threads = 4
        _DS["s"] = ort.InferenceSession(f"{V2}/models/da2s.onnx", so, providers=["CPUExecutionProvider"])
    w, h = im.size; sc = 518 / max(w, h); nw, nh = max(14, round(w * sc / 14) * 14), max(14, round(h * sc / 14) * 14)
    x = (np.asarray(im.resize((nw, nh), Image.BICUBIC)).astype(np.float32) / 255 - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    d = _DS["s"].run(None, {"pixel_values": x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    d = resize(d, (h, w), order=1); np.save(cp, d.astype(np.float32)); return d

def _irls_fit(x, y, it=20):
    """L1 fit y ~ a x + b (robust to the hull being wrong in concavities)"""
    A = np.c_[x, np.ones_like(x)]; w = np.ones_like(x)
    for _ in range(it):
        sw = np.sqrt(w); coef = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)[0]
        w = 1 / np.maximum(np.abs(y - A @ coef), 0.5)
    return coef

def depth_carve(occ, V, W, H, D, R, flips=None, margin_blocks=1.0, views=V4, max_frac=0.4):
    """for each view: predicted surface depth = affine(DA2 disparity) fitted to the hull's own first-hit depth; voxels in front
    of the predicted surface (by more than margin) are removed; never empties a ray."""
    Hs, Ws, Ds = H * R, W * R, D * R; rep = {}; mg = margin_blocks * R
    for v in views:
        if v not in V: continue
        dv = depth(V[v]["path"]); b = V[v]["box"]; dv = dv[b[0]:b[1], b[2]:b[3]]; mk = V[v]["mask"]
        if (flips or {}).get(f"{v}_flipped"): dv = dv[:, ::-1]; mk = mk[:, ::-1]
        # move the ray axis last, rays indexed (row from top, col) like the view image
        if v == "front":   A = occ.transpose(1, 0, 2)[::-1]                     # (y_top, x, z) ; looking toward -z, first hit = max z
        elif v == "back":  A = occ.transpose(1, 0, 2)[::-1, ::-1, ::-1]         # cols x reversed, rays reversed (first hit = min z)
        elif v == "right": A = occ.transpose(1, 2, 0)[::-1, ::-1]               # (y_top, z reversed, x) first hit = max x
        else:              A = occ.transpose(1, 2, 0)[::-1, :, ::-1]            # left: (y_top, z, x reversed)
        A = A.copy(); n = A.shape[2]
        dd = resize(dv, A.shape[:2], order=1)
        hit = A.any(2); idx = np.arange(n)
        first = np.where(A, idx, -1).max(2)            # ray coordinate of the first hit from the viewer (viewer at high index)
        last = np.where(A, idx, n).min(2)
        m = hit & (rs(mk, A.shape[:2]))
        if m.sum() < 50: continue
        a, c = _irls_fit(dd[m].ravel(), first[m].ravel().astype(float))
        if a <= 0: rep[v] = {"skipped": "negative slope"}; continue
        pred = a * dd + c
        lim = np.clip(pred + mg, last, first)            # keep at least the deepest voxel of the ray
        lim = np.maximum(lim, first - max_frac * (first - last + 1))   # never carve more than max_frac of a ray (buildings: walls stay)
        cut = A & (idx[None, None, :] > lim[..., None])
        A &= ~cut
        rep[v] = {"a": round(float(a), 3), "b": round(float(c), 2), "removed": int(cut.sum()),
                  "resid_med": round(float(np.median(np.abs(first[m] - (a * dd[m] + c)))), 2)}
        if v == "front":   occ = A[::-1].transpose(1, 0, 2)
        elif v == "back":  occ = A[::-1, ::-1, ::-1].transpose(1, 0, 2)
        elif v == "right": occ = A[::-1, ::-1].transpose(2, 0, 1)
        else:              occ = A[::-1, :, ::-1].transpose(2, 0, 1)
        occ = np.ascontiguousarray(occ)
    return occ, rep

# ---------------------------------------------------------------- to blocks
def to_blocks(occ, M, W, H, D, R, thr=0.5, fallback=None):
    """block = mean of its R^3 subvoxels >= thr; then silhouette completion: every block cell covered by a view silhouette
    gets at least the block of highest subvoxel fraction on its ray (thin spires, poles, ears survive)"""
    F = occ.reshape(W, R, H, R, D, R).mean((1, 3, 5)); B = F >= thr; added = 0
    if fallback is not None:   # rays the depth carve emptied: fall back to the hull's block fractions, damped below any kept ones
        Fh = fallback.reshape(W, R, H, R, D, R).mean((1, 3, 5)); F = np.where(F > 0, F + 1.0, Fh * 0.5)
    def cell(m, shape): return rs(m, shape, 0.35)
    r = H - 1 - np.arange(H)
    specs = [("front", (H, W), 2), ("back", (H, W), 2), ("right", (H, D), 0), ("left", (H, D), 0)]
    for v, shape, ax in specs:
        if v not in M: continue
        S = cell(M[v], shape)[r]                       # rows by y (bottom first), cols in object order
        S = S.T if ax == 2 else S                      # ax 2: (W? no) -> make (x,y) for z rays, (y,z) for x rays
        if ax == 2:
            need = S & ~B.any(2); fx = F.argmax(2); ok = need & (F.max(2) > 0)
            xs, ys = np.nonzero(ok); B[xs, ys, fx[xs, ys]] = True; added += len(xs)
        else:
            need = S & ~B.any(0); fz = F.argmax(0); ok = need & (F.max(0) > 0)
            ys, zs = np.nonzero(ok); B[fz[ys, zs], ys, zs] = True; added += len(ys)
    lab, k = ndimage.label(B, np.ones((3, 3, 3)))
    if k > 1:   # debris: pieces under 1.5% of the main body (but keep thin pieces that fill a silhouette, >= 3 blocks)
        sz = np.bincount(lab.ravel()); sz[0] = 0; B = np.isin(lab, np.nonzero(sz >= max(3, 0.015 * sz.max()))[0])
    return B, added

# ---------------------------------------------------------------- colour
def face_colours(B, V, W, H, D, flips):
    """mean drawing colour of each block from the views its exposed faces point at -> (W,H,D,3) float 0..255 (nan inside)"""
    def grid(v, shape):
        return resize(V[v]["rgb"].astype(float), shape + (3,), order=1, anti_aliasing=True)
    C = np.zeros(B.shape + (3,)); Wt = np.zeros(B.shape)
    pad = np.pad(B, 1); r = H - 1 - np.arange(H)
    ex = {"front": ~pad[1:-1, 1:-1, 2:] & B, "back": ~pad[1:-1, 1:-1, :-2] & B, "right": ~pad[2:, 1:-1, 1:-1] & B,
          "left": ~pad[:-2, 1:-1, 1:-1] & B, "top": ~pad[1:-1, 2:, 1:-1] & B}
    G = {}
    if "front" in V: G["front"] = grid("front", (H, W))[r].transpose(1, 0, 2)[:, :, None]           # (x,y,1,3)
    if "back" in V:
        g = grid("back", (H, W))[r].transpose(1, 0, 2); G["back"] = (g if flips.get("back_flipped") else g[::-1])[:, :, None]
    if "right" in V: G["right"] = grid("right", (H, D))[r][:, ::-1][None]                            # (1,y,z,3)
    if "left" in V:
        g = grid("left", (H, D))[r]; G["left"] = (g[:, ::-1] if flips.get("left_flipped") else g)[None]
    if "top" in V:
        t = grid("top", (D, W)); k = flips.get("top_orient", 0)
        t = [t, t[::-1], t[:, ::-1], t[::-1, ::-1]][k]; G["top"] = t.transpose(1, 0, 2)[:, None]      # (x,1,z,3)
    else:   # no top drawing: tops take the front and side colour of their row (roof colour shows at the eaves)
        parts = [G[v] for v in ("front", "right") if v in G]
        G["top"] = sum(np.broadcast_to(p, B.shape + (3,)) for p in parts) / len(parts)
    if "back" not in G and "front" in G: G["back"] = G["front"]
    if "left" not in G and "right" in G: G["left"] = G["right"]
    for v, e in ex.items():
        g = np.broadcast_to(G[v], B.shape + (3,)); C[e] += g[e]; Wt[e] += 1
    surf = Wt > 0; C[surf] /= Wt[surf][:, None]
    # interior: copy nearest surface colour
    if (B & ~surf).any():
        _, ind = ndimage.distance_transform_edt(~surf, return_indices=True)
        inner = B & ~surf; C[inner] = C[tuple(i[inner] for i in ind)]
    return C, surf

_BLK = {}
BAN = ("glass", "creaking_heart", "shroomlight", "ore", "spawner", "beacon", "command", "structure", "jigsaw", "barrier",
       "sculk", "magma", "glowstone", "lamp", "froglight", "slime", "honey", "ice", "tnt", "furnace", "table", "bookshelf",
       "pumpkin", "melon", "hay", "glazed", "coral", "bee", "chest", "observer", "dispenser", "dropper", "piston", "target",
       "respawn", "lodestone", "crafter", "vault", "trial", "budding", "reinforced", "infested", "mushroom_stem", "suspicious")
def block_table():
    if _BLK: return _BLK["t"]
    d = json.load(open(f"{MFROOT}/data/blocks.json"))["blocks"]
    t = [(b["id"], b["overall"]["lab"]) for b in d
         if b.get("shape") == "full_block" and not b.get("emits_light") and not b.get("gravity") and not b.get("partially_transparent")
         and not b.get("has_cutout") and not b.get("has_translucency") and not b.get("animated") and not b.get("biome_tinted")
         and not any(w in b["id"] for w in BAN) and b["overall"].get("busyness") in ("smooth", "moderate", "textured", None)]
    _BLK["t"] = ([i for i, _ in t], np.array([l for _, l in t], float)); return _BLK["t"]

def palette_map(B, C, surf, k=10):
    """k-means sub-palette over surface colours (Lab), each centre -> nearest allowed full block; blocks snap to the sub-palette"""
    from scipy.cluster.vq import kmeans2
    ids, labs = block_table()
    lab = skc.rgb2lab(np.clip(C[B] / 255, 0, 1)[None])[0]
    s_lab = skc.rgb2lab(np.clip(C[surf & B] / 255, 0, 1)[None])[0]
    rng = np.random.default_rng(0); samp = s_lab[rng.choice(len(s_lab), min(len(s_lab), 20000), replace=False)]
    cent, _ = kmeans2(samp, min(k, len(samp)), seed=0, minit="++")
    bi = np.unique(np.linalg.norm(cent[:, None] - labs[None], axis=2).argmin(1))
    sub = labs[bi]; pick = np.linalg.norm(lab[:, None] - sub[None], axis=2).argmin(1)
    out = np.full(B.shape, -1, int); out[B] = bi[pick]
    # despeckle: a surface block whose label is shared by < 3 of its 26 neighbours takes the neighbours' majority label
    for _ in range(2):
        X, Y, Z = np.nonzero(B & surf); pad = np.pad(out, 1, constant_values=-1); new = out.copy()
        offs = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
        nb = np.stack([pad[X + 1 + a, Y + 1 + b, Z + 1 + c] for a, b, c in offs], 1)
        cur = out[X, Y, Z]; same = (nb == cur[:, None]).sum(1)
        for i in np.nonzero(same < 3)[0]:
            v = nb[i][nb[i] >= 0]
            if len(v): vals, cnt = np.unique(v, return_counts=True); new[X[i], Y[i], Z[i]] = vals[cnt.argmax()]
        out = new
    return out, ids

def to_model_json(B, blk, ids, name):
    import sys; sys.path.insert(0, f"{MFROOT}")
    from bloxy_pipeline import mc_render
    used = sorted(set(blk[B].tolist())); key = {u: f"b{i}" for i, u in enumerate(used)}
    pal = {key[u]: {"key": key[u], "id": ids[u], "props": {}, "state": "minecraft:" + ids[u],
                    "count": int((blk == u).sum())} for u in used}
    X, Y, Z = np.nonzero(B)
    d = {"name": name, "minecraft_version": "26.3", "size": [int(s) for s in B.shape], "camera": {"azim": 35, "elev": 20},
         "palette": pal, "voxels": [{"x": int(x), "y": int(y), "z": int(z), "b": key[int(blk[x, y, z])]} for x, y, z in zip(X, Y, Z)],
         "source": "bloxy meshfree v2"}
    return mc_render.attach_bake(d)

def audit(d):
    ids = {p["id"]: p["count"] for p in d["palette"].values()}
    return {"blocks": len(d["voxels"]), "glass": sum(v for k, v in ids.items() if "glass" in k),
            "creaking_heart": ids.get("creaking_heart", 0), "palette": len(ids)}
