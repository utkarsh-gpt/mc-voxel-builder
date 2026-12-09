"""round 20: colour from NAMED MATERIALS. The list call names the object's 3-6 main surface materials (`C|name|#hex|block`).
The colour stage of a build that has them does not cluster the drawing's colours itself (round 19c: with no parts list the
whole building is one part and everything merges into one or two blocks; a free clustering then picks odd blocks, pink planks
for a beige roof). Rules (general, fixed before looking at a build):
  1. palette = the listed materials. Each material's colour is moved onto the drawing: the sampled pixels nearest to it
     (L* at half weight) give its centre (median), twice. A material no pixel is nearest to is dropped. The centre only
     decides which pixels belong to the material. (The most common colour instead of the median was tried: on Robarts the
     shadow grey then took half the building.)
  2. its block: the block the list names says what KIND of material it is (wood, fabric, metal, or masonry = everything
     else, also for a name the table does not know such as concrete or terracotta, which the table leaves out as flat). The
     named block itself is taken when the table has it and it is within NAME_DE of the material's LISTED colour; otherwise
     the table's block of that kind nearest to the listed colour (a named deepslate for a mid-grey slate roof was near
     black; a nearest block of any kind gave planks for plaster and copper for roof tiles). The listed colour, not the drawn
     one, picks the block: the drawing places a material, the list says what it is (plaster drawn in shade is light grey on
     the drawing and the nearest block to that is a grey stone). Two materials never share a block: the one with the
     smaller share takes its next nearest.
  3. a block takes the material most of its pixels are nearest to; a block no drawing shows takes the nearest shown block
     of its part.
  4. per part: one 3x3x3 majority vote, then every connected patch of one material that fewer than MIN_PATCH shown blocks
     belong to takes the material around it. No share rule (a door-sized patch of another material is kept).
(Tried and dropped: cutting the whole block table down to the kinds the list names. The castle's listed part colours, a warm
tan no stone block is near, then came out as mossy green bricks. Only the thin framing panels follow the kinds, relief19.)
Parts with too few samples keep their listed colour, as before. Built masses (domes...) are parts of their own, as before."""
import numpy as np
from scipy import ndimage
from skimage import color as skc
PASSES = 1; MIN_PATCH = 4; WV = np.array([0.5, 1, 1]); NAME_DE = 15.0
KIND = {"wood": "wood", "wool": "fabric", "copper": "metal", "mineral": "metal", "metal": "metal"}       # block family -> kind; every other family is masonry
_F = {}
def families():
    if not _F:
        import json, os
        E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for b in json.load(open(f"{E}/data/blocks.json"))["blocks"]: _F[b["id"]] = b.get("family")
    return _F
def pick_blocks(mats, cent, share, ids, labs):
    """-> table index per material (rules 2)"""
    fam = families(); kind = lambda bid: KIND.get(fam.get(bid), "masonry"); tk = np.array([kind(i) for i in ids]); out = {}; used = set()
    for j in sorted(range(len(mats)), key=lambda j: -share[j]):
        nb = mats[j].get("block"); d = np.linalg.norm(labs - cent[j], axis=1); d = np.where(tk == kind(nb), d, np.inf)
        for u in used: d[u] = np.inf
        if nb in ids and ids.index(nb) not in used and np.linalg.norm(labs[ids.index(nb)] - cent[j]) <= NAME_DE: out[j] = ids.index(nb)
        else: out[j] = int(d.argmin()) if np.isfinite(d).any() else int(np.linalg.norm(labs - cent[j], axis=1).argmin())
        used.add(out[j])
    return [out[j] for j in range(len(mats))]
def kinds(CTX):
    """the kinds the list names, or None when the build has no material list"""
    mats = CTX.get("materials") or []
    if len(mats) < 2: return None
    fam = families(); return {KIND.get(fam.get(m.get("block")), "masonry") for m in mats}
def _hexlab(h):
    try: rgb = [int(h[q:q + 2], 16) for q in (1, 3, 5)]
    except Exception: rgb = [136, 136, 136]
    return skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0]
def _vote(reg, pm, n):
    """3x3x3 majority among the cells of the part (ties: the lowest index)"""
    best = np.full(reg.shape, -1.0); out = reg.copy(); k = np.ones((3, 3, 3))
    for t in range(n):
        m = reg == t
        if not m.any(): continue
        c = ndimage.convolve(m.astype(np.float32), k, mode="constant"); up = pm & (c > best); out[up] = t; best[up] = c[up]
    return out
def _nearest(PL, cent):
    out = np.zeros(len(PL), int)
    for a in range(0, len(PL), 200000): out[a:a + 200000] = np.linalg.norm(PL[a:a + 200000, None] * WV - cent[None] * WV, axis=2).argmin(1)
    return out

def wrap(v4b, CTX, base):
    def colour(B, bpid, parts, V, T, W, H, D, rep):
        mats = CTX.get("materials") or []
        if len(mats) < 2: return base(B, bpid, parts, V, T, W, H, D, rep)
        S, N, (PI, PL) = v4b.face_samples(B, V, T, W, H, D); ok = (N > 0) & B; ids, labs = v4b.block_table(); ids = list(ids)
        cent = np.array([_hexlab(m["colour"]) for m in mats]); listed = cent.copy(); alive = np.ones(len(mats), bool)
        for _ in range(2):
            lp = _nearest(PL, np.where(alive[:, None], cent, 1e6))
            for j in range(len(mats)):
                q = PL[lp == j]
                if len(q) < 0.002 * len(PL): alive[j] = False
                else: cent[j] = np.median(q, 0)
        keep = np.nonzero(alive)[0]; cent = cent[keep]; K = len(keep); lp = _nearest(PL, cent)
        tb = pick_blocks([mats[j] for j in keep], listed[keep], [float((lp == i).mean()) for i in range(K)], ids, labs)
        key = PI * K + lp; u, c = np.unique(key, return_counts=True); bb, pp = u // K, u % K
        o = np.lexsort((c, bb)); bb, pp = bb[o], pp[o]; last = np.r_[bb[1:] != bb[:-1], True]
        reg = np.full(B.size, -1, int); reg[bb[last]] = pp[last]; reg = reg.reshape(B.shape); reg[~ok] = -1
        info = {"mode": "materials", "materials": [dict(name=mats[j]["name"], listed=mats[j]["colour"], block=ids[tb[i]], named=mats[j].get("block"), drawn_lab=[round(float(x), 1) for x in cent[i]],
                                                        share=round(float((lp == i).mean()), 3)) for i, j in enumerate(keep)],
                "dropped": [mats[j]["name"] for j in range(len(mats)) if not alive[j]], "parts_llm_kept": 0, "parts_drawn": 0, "patches_merged": 0}
        out = np.full(B.shape, -1, int); s3 = np.ones((3, 3, 3), bool)
        for i in np.unique(bpid[B]):
            pm = B & (bpid == i); sm = pm & (reg >= 0)
            small = i < 0 or sm.sum() < (30 if parts[i].get("role") in ("window", "door") else 12)
            if small and i >= 0:
                b = int(np.linalg.norm(labs - _hexlab(parts[i].get("colour", "#888888")), axis=1).argmin())
                if b not in tb: tb.append(b)
                out[pm] = tb.index(b); info["parts_llm_kept"] += 1; continue
            if not sm.any(): out[pm] = int(np.bincount(reg[reg >= 0]).argmax()) if (reg >= 0).any() else 0; continue
            info["parts_drawn"] += 1
            tmp = np.where(sm, reg, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); r_ = np.where(pm, tmp[tuple(ind)], -1)
            for _ in range(PASSES): r_ = _vote(r_, pm, K)
            bad = np.zeros_like(pm)
            for t in np.unique(r_[pm]):
                lb, n = ndimage.label(r_ == t, s3)
                if n < 2: continue
                shown = ndimage.sum(sm, lb, np.arange(1, n + 1)); tiny = np.nonzero(shown < MIN_PATCH)[0] + 1
                if len(tiny) and len(tiny) < n: bad |= np.isin(lb, tiny); info["patches_merged"] += int(len(tiny))
            if bad.any() and (pm & ~bad).any():
                tmp = np.where(pm & ~bad, r_, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); r_ = np.where(pm, tmp[tuple(ind)], -1)
            out[pm] = r_[pm]
        tb = np.array(tb); blk = np.full(B.shape, -1, int); blk[B] = tb[out[B]]
        info["palette_blocks"] = int(len(set(blk[B].tolist()))); rep["colour"] = info; CTX["colour_info"] = info
        return blk, ids
    return colour
