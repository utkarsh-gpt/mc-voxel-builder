#!/usr/bin/env python3
"""Colour stage: base materials -> brightness ramps -> cause/cluster placement -> cleanup -> gradient blends -> palette.
Shared helpers for palette_generic / auto_cfg (the hand-zoned per-subject palettes were removed)."""
import json, hashlib, numpy as np
from scipy import ndimage
from skimage import color as skc
from . import vox

# ---------------- colour helpers ----------------
def hex2lab(h): return skc.rgb2lab(np.array(vox.hex2rgb(h), float)[None, None]/255)[0, 0]
def lab2hex(l):
    L, a, b = l; C = np.hypot(a, b); H = np.arctan2(b, a)
    for _ in range(50):
        rgb = skc.lab2rgb(np.array([[[L, C*np.cos(H), C*np.sin(H)]]]))[0, 0]
        raw = skc.lab2rgb(np.array([[[L, C*np.cos(H), C*np.sin(H)]]]))  # skimage clips; check via roundtrip
        back = skc.rgb2lab(rgb[None, None])[0, 0]
        if np.linalg.norm(back - [L, C*np.cos(H), C*np.sin(H)]) < 1.5 or C < 1: break
        C *= 0.98
    return "#%02x%02x%02x" % tuple((np.clip(rgb, 0, 1)*255).round().astype(int))
def dE(a, b): return float(np.linalg.norm(np.asarray(a) - np.asarray(b)))
def rot_toward(h, target, deg):
    d = (target - h + 180) % 360 - 180
    return h + np.sign(d)*min(abs(d), deg)

def ramp(base_hex, lo, hi, dL_dn, dL_up, mode, dh=0, db_up=0, db_dn=0, cd=0, cu=0):
    """returns {shade: lab}"""
    L0, a0, b0 = hex2lab(base_hex); C0 = np.hypot(a0, b0); h0 = np.degrees(np.arctan2(b0, a0)) % 360
    out = {}
    for s in range(lo, hi+1):
        L = L0 + (s*dL_up if s > 0 else s*dL_dn)
        if mode == "chromatic":
            h = rot_toward(h0, 85 if s > 0 else 250, abs(s)*dh) if s else h0
            C = min(C0*(1 + cu*s) if s > 0 else C0*(1 - cd*abs(s)), C0 + 10)
            a, b = C*np.cos(np.radians(h)), C*np.sin(np.radians(h))
        else:
            a, b = a0, b0
            if s > 0: b += s*db_up
            elif s < 0: b -= abs(s)*db_dn; a -= 0.3*abs(s)
        out[s] = np.array([L, a, b])
    return out

# ---------------- per-subject material + ramp specs (TEXTURE_RULES.md §1-§3) ----------------
DEF = dict(w_open=0.9, w_up=0.6, w_h=0.5, w_dir=0.35, w_n=0.8, scale=4, q=(0.03, 0.10, 0.07, 0.02))
SUN = np.array([-0.5, 1.0, 0.6]); SUN /= np.linalg.norm(SUN)

def noise(shape, scale, key, octaves=True):
    rng = np.random.default_rng(int(hashlib.md5(key.encode()).hexdigest()[:8], 16))
    def one(s):
        g = [int(np.ceil(n/s)) + 2 for n in shape]; lat = rng.uniform(-1, 1, g)
        z = ndimage.zoom(lat, [ (n+2*s)/gg for n, gg in zip(shape, g)], order=1)
        return z[:shape[0], :shape[1], :shape[2]]
    n = one(scale)
    if octaves and scale >= 2: n = n + 0.4*one(max(scale/2, 1))
    return n

# ---------------- geometry ----------------
def load(path):
    d = json.load(open(path)); W, H, D = d["size"]
    occ = np.zeros((W, H, D), bool); occw = np.zeros((W, H, D)); lab0 = np.zeros((W, H, D, 3))
    pal = {k: hex2lab(v) for k, v in d["palette"].items()}
    for v in d["voxels"]:
        x, y, z = v["x"], v["y"], v["z"]; occ[x, y, z] = True; s = v.get("s"); occw[x, y, z] = s.get("size", 1.0) if s else 1.0
        lab0[x, y, z] = pal[v["c"]]
    return d, occ, occw, lab0
def smooth_lab(lab0, occ, zone=None, passes=2):
    out = lab0.copy(); W, H, D = occ.shape
    for _ in range(passes):
        new = out.copy()
        for x, y, z in np.argwhere(occ):
            sl = (slice(max(x-1, 0), x+2), slice(max(y-1, 0), y+2), slice(max(z-1, 0), z+2))
            m = occ[sl] if zone is None else occ[sl] & (zone[sl] == zone[x, y, z])
            new[x, y, z] = np.median(out[sl][m], axis=0)
        out = new
    return out
def lch(lab): return lab[..., 0], np.hypot(lab[..., 1], lab[..., 2]), np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360

# ---------------- zoning per subject ----------------
def surface(occ):
    p = np.pad(occ, 1); n = np.zeros_like(occ)
    for ax in range(3):
        for s in (1, -1): n |= ~np.roll(p, s, ax)[1:-1, 1:-1, 1:-1]
    return occ & n

def mode_filter_labels(M, occ, names, min_size, majority=True):
    """1 pass 3x3x3 mode within occupied, then small components -> most common neighbouring label"""
    idx = {n: i for i, n in enumerate(names)}; A = np.full(occ.shape, -1); 
    for n in names: A[M == n] = idx[n]
    out = A.copy()
    for x, y, z in (np.argwhere(occ) if majority else []):
        sl = (slice(max(x-1, 0), x+2), slice(max(y-1, 0), y+2), slice(max(z-1, 0), z+2)); vals = A[sl][A[sl] >= 0]
        c = np.bincount(vals, minlength=len(names)); 
        if c.max() > c[A[x, y, z]] + 4: out[x, y, z] = c.argmax()       # only flip clear minorities (keeps thin parts)
    for n in names:
        lab_, k = ndimage.label(out == idx[n], np.ones((3, 3, 3)))
        for i in range(1, k+1):
            comp = lab_ == i
            if comp.sum() < min_size.get(n, 1):
                ring = ndimage.binary_dilation(comp, np.ones((3, 3, 3))) & ~comp & (out >= 0)
                if ring.any(): out[comp] = np.bincount(out[ring]).argmax()
    R = np.full(occ.shape, "", object)
    for n in names: R[out == idx[n]] = n
    return R

# ---------------- main ----------------
def cleanup(IDX, M, surf, FORCED, ramps):
    K = np.ones((3, 3, 3), int)
    for m in ramps:
        mm = (M == m) & surf
        if not mm.any(): continue
        for _ in range(2):   # anti-speckle
            for k in np.unique(IDX[mm]):
                if k == 0: continue
                same = ndimage.convolve(((IDX == k) & mm).astype(int), K, mode="constant") - 1
                iso = mm & (IDX == k) & (same < 2) & ~FORCED; IDX[iso] = np.sign(k)*(abs(k) - 1)
        # min cluster
        for k in (-1, 1):
            lab_, n = ndimage.label(mm & (np.sign(IDX) == k) & ~FORCED, K)
            for i in range(1, n+1):
                comp = lab_ == i
                if comp.sum() < 3: IDX[comp] = np.sign(IDX[comp])*(np.abs(IDX[comp]) - 1)
        # anti-splatter
        for _ in range(5):
            changed = False
            for ax in range(3):
                for s in (1, -1):
                    nb = np.roll(IDX, s, ax); nbm = np.roll(mm, s, ax); nbf = np.roll(FORCED, s, ax)
                    sl = [slice(None)]*3; sl[ax] = 0 if s == 1 else -1; nbm[tuple(sl)] = False   # no wrap-around
                    far = np.abs(IDX) > np.abs(nb); tie = np.abs(IDX) == np.abs(nb)
                    bad = mm & nbm & (np.abs(IDX - nb) >= 2) & (far | tie | nbf) & ~FORCED
                    if bad.any(): IDX[bad] = np.sign(IDX[bad])*(np.abs(IDX[bad]) - 1); changed = True
            if not changed: break
    return IDX
