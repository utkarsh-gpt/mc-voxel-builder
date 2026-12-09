"""Round 23, Track B: colour. Two rules on top of mat19 (round 20), fixed before any build was scored.

B1. The named block wins over a wider dE when only the lightness differs.
    mat19 rule 2 takes the block the list names only when it is within NAME_DE (15) of the material's listed colour.
    St James lists "sandstone wall #a8957a -> sandstone", but the listed (= drawn) colour is 20 L* darker than Minecraft
    sandstone (dE 22), so the nearest masonry block won: packed_mud, brown. A drawing (and the colour the list reads off
    it) is darker than the material's albedo: line hatching, texture strokes and NB2's soft shading only ever darken. So:
    the named block is also taken when its hue/chroma agree with the listed colour (distance in the a*b* plane at most
    NAME_AB) and it is LIGHTER than the listed colour by at most NAME_DL in L*. A named block darker than the listed colour
    still needs NAME_DE (a dark block for a light material is not explained by drawing darkening), and the kind rule,
    "two materials never share a block" and the nearest-block fallback are unchanged.
    (Cases in the cached lists, predicted before scoring: st_james sandstone wall (dAB 9.9, +19.7 L) and University
    College's light stone trim (dAB 11.7, +23.3 L) switch to sandstone; nothing else changes.)
B2. Drawn ink lines are not material evidence.
    The sheets are line drawings: outlines, stone coursing, window frames are dark ink. University College's sheet is
    densely textured: 10-15% of its object pixels are ink, at about 4 pixels per block. Each ink pixel votes for the
    darkest listed material ("dark stone base"): that material's centre moved onto the ink (drawn L* 28 vs listed 35) and
    it took 23% of all pixels and every block where the texture is dense: the dark blotches. Rule: a drawing pixel is ink
    when its L* is more than INK_DL below the median L* of its neighbourhood (a window of INK_WIN blocks on that drawing).
    Ink pixels are left out of the materials' centres (mat19 rule 1) and out of each block's vote (rule 3). A block whose
    every sampled pixel is ink counts as unseen and takes the nearest shown block of its part (rule 3 as before). Dark
    areas wider than the window (a dark base course, a dark roof, a door) are not ink: they are their own median.
    Features (windows, doors) are painted afterwards by round 17 as before.
    B2 v1 (first full cycle) also had: (b) one colour per block, the mean of its non-ink pixels, and (c) MIN_PATCH (mat19
    rule 4, 4 shown blocks, set on 40-block builds) scaled with the build: 4 x (longest footprint side / 40)^2, so the
    smallest kept patch is the same share of a facade at 130 blocks as at 40. Result: University College got DARKER
    (cobbled_deepslate 20.2k -> 22.4k blocks, bigger dark blobs), St James' timber blobs grew. Cause: the listed materials
    are closer to each other than the drawing's stone texture varies at block scale (UC: wall L* 47, "dark base" 39), so
    any per-block choice is noise and merging only makes the noise patches bigger.
    B2 v2 (added after v1, fixed before its full cycle): (d) texture scale: a block's colour is the mean of the non-ink
    pixels of its 3x3x3 neighbourhood of surface blocks (a material region narrower than about 2 blocks is texture, not
    material). Trial by eye on UC and St James (one view each): (d) alone left specks and blobs; (d)+(a) fewer; (d)+(a)+(c)
    cleanest. v2 = (a)+(b)+(c)+(d). Trial switches: N23_B2INK, N23_B2PATCH, N23_B2SMOOTH, N23_B2MEAN (all default 1).
(Track B changes only the colour stage: shape, roofs and features are untouched.)"""
import numpy as np
from scipy import ndimage
from skimage import color as skc
NAME_AB = 12.0      # B1: a*b* distance under which the named block is the same colour, only lighter or darker
NAME_DL = 25.0      # B1: at most this much lighter (L*) than the listed colour
INK_DL = 15.0       # B2: this much darker than the neighbourhood median = a drawn line
INK_WIN = 2.0       # B2: neighbourhood window, in blocks of that drawing
STATS = {}
import os
PATCH_SCALE = os.environ.get("N23_B2PATCH", "1") == "1"   # B2c (see docstring)
SMOOTH = os.environ.get("N23_B2SMOOTH", "1") == "1"   # B2d (see docstring)
INK = os.environ.get("N23_B2INK", "1") == "1"   # B2a trial switch
BLOCK_MEAN = os.environ.get("N23_B2MEAN", "1") == "1"   # B2b (see docstring)

def pick_blocks_wide(base):
    def pick(mats, cent, share, ids, labs):
        out = base(mats, cent, share, ids, labs); STATS["b1"] = []
        used = set()
        for j in sorted(range(len(mats)), key=lambda j: -share[j]):
            nb = mats[j].get("block")
            if nb in ids:
                b = ids.index(nb); d = labs[b] - cent[j]; ab = float(np.hypot(d[1], d[2])); dl = float(d[0])
                if out[j] != b and b not in used and b not in [out[q] for q in range(len(mats)) if q != j] and ab <= NAME_AB and 0 <= dl <= NAME_DL:
                    STATS["b1"].append(dict(material=mats[j].get("name"), was=ids[out[j]], now=nb, dAB=round(ab, 1), dL=round(dl, 1))); out[j] = b
            used.add(out[j])
        return out
    return pick

def ink_maps(V, T, W, H, D):
    """per drawing: 1.0 where a pixel is ink (B2), as an rgb-shaped indicator for face_samples"""
    out = {}
    for v in V:                       # every view face_samples may read (v5 adds the top plan from V, not from T)
        q = V[v]
        if "rgb" not in q or "mask" not in q: out[v] = q; continue
        m = q["mask"]; cols = W if v in ("front", "back", "top") else D
        L = skc.rgb2lab(np.clip(q["rgb"][..., :3].astype(float) / 255, 0, 1))[..., 0]
        ppb = 0.5 * (m.shape[1] / max(cols, 1) + m.shape[0] / max(D if v == "top" else H, 1)); win = max(3, int(round(INK_WIN * ppb)) | 1)
        Lm = np.where(m, L, np.nan); med = ndimage.generic_filter(Lm, np.nanmedian, size=win, mode="nearest") if win <= 5 else None
        if med is None:      # large windows: median of the object pixels via a fast approximation (fill the page with the object's median)
            Lf = np.where(m, L, np.median(L[m]) if m.any() else 50.0); med = ndimage.median_filter(Lf, size=win, mode="nearest")
        ink = m & (L < med - INK_DL); out[v] = dict(q, rgb=np.repeat(ink[..., None], 3, 2).astype(float) * 255.0)
    return out

def install(mat19, mass18):
    """B1: mat19.pick_blocks (looked up at call time); B2: wraps the colour stage mass18._cmp (= mat19's colour, installed
    by new19 / old20 before this) so its face_samples drop ink pixels"""
    if getattr(mass18, "_mat23", False): return
    mat19.pick_blocks = pick_blocks_wide(mat19.pick_blocks)
    v4b = mass18.v4b; col = mass18._cmp
    if not hasattr(v4b, "_fs_orig23"): v4b._fs_orig23 = v4b.face_samples
    def colour(B, bpid, parts, V, T, W, H, D, rep):
        fs = v4b.face_samples; F0 = v4b._fs_orig23; STATS.clear()
        if len(mass18.CTX.get("materials") or []) < 2: return col(B, bpid, parts, V, T, W, H, D, rep)   # no material list: mat19 is not used either
        def fs_ink(B_, V_, T_, W_, H_, D_):
            S, N, (ii, ll) = fs(B_, V_, T_, W_, H_, D_)
            ind = ink_maps(V_, T_, W_, H_, D_); sf0 = v4b.shading_flatten
            v4b.shading_flatten = lambda rgb, mask: rgb
            try: _, _, (i2, l2) = F0(B_, ind, T_, W_, H_, D_)
            finally: v4b.shading_flatten = sf0
            if len(i2) != len(ii): STATS["b2"] = "order mismatch: off"; return S, N, (ii, ll)
            ink = l2[:, 0] > 127.5
            if not INK: ink[:] = False
            STATS["b2"] = dict(ink_share=round(float(ink.mean()), 3), pixels=int(len(ii)))
            ii, ll = ii[~ink], ll[~ink]
            if BLOCK_MEAN:                                    # B2b: one colour per block, the mean of its non-ink pixels
                cnt = np.bincount(ii, minlength=B_.size).astype(float)
                sm = np.stack([np.bincount(ii, ll[:, c], minlength=B_.size) for c in range(3)], 1)
                if SMOOTH:                                    # B2d: texture scale: the sums over the 3x3x3 neighbourhood of surface blocks
                    k = np.ones((3, 3, 3), np.float32); cnt = ndimage.convolve(cnt.reshape(B_.shape).astype(np.float32), k, mode="constant").ravel()
                    sm = np.stack([ndimage.convolve(sm[:, c].reshape(B_.shape).astype(np.float32), k, mode="constant").ravel() for c in range(3)], 1)
                mean = sm / np.maximum(cnt, 1)[:, None]; ll = mean[ii]
            return S, N, (ii, ll)
        v4b.face_samples = fs_ink; mp0 = mat19.MIN_PATCH
        if PATCH_SCALE: mat19.MIN_PATCH = max(mp0, int(round(mp0 * (max(W, D) / 40.0) ** 2))); STATS["min_patch"] = mat19.MIN_PATCH
        try: return col(B, bpid, parts, V, T, W, H, D, rep)
        finally:
            v4b.face_samples = fs; mat19.MIN_PATCH = mp0
            if isinstance(rep.get("colour"), dict): rep["colour"]["r23"] = dict(STATS)
    mass18._cmp = colour; mass18._mat23 = True
