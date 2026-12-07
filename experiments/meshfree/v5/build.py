#!/usr/bin/env python3
"""v5 'B-first': carve+depth base; validation checks flag REGIONS; LLM shapes (cached Sonnet parts) applied only there.
build.py <subjects...>     env V5_FORCE_LLM=0/1 (debug)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, importlib.util
import numpy as np
from scipy import ndimage
from skimage import color as skc
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, f"{MFROOT}/v4")
import lib, parts4
spec = importlib.util.spec_from_file_location("v4b", f"{MFROOT}/v4/build.py"); v4b = importlib.util.module_from_spec(spec); spec.loader.exec_module(v4b)
R = 3; V5 = f"{MFROOT}/v5"
PAIR_THR = 0.85

def projZ(o): return o.any(2).T[::-1]
def projX(o): return o.any(0)[::-1]

def base_volume(V, M, flips, W, H, D, organic):
    occ, rep = lib.hull(M, W, H, D, R, prior="superellipse" if organic else None)
    occ, rep["holes_carved"] = lib.carve_holes(occ, V, W, H, D, R)
    hull_occ = occ.copy()
    occ, _ = lib.depth_carve(occ, V, W, H, D, R, flips=flips)
    return occ, hull_occ, rep

def ray_vol(img_z=None, img_x=None, H=0, W=0, D=0):
    """image-space (rows top-first) masks -> 3D [x,y,z] masks of the rays through them"""
    r = H * R - 1 - np.arange(H * R); out = np.zeros((W * R, H * R, D * R), bool)
    if img_z is not None: out |= img_z[r].T[:, :, None]
    if img_x is not None: out |= img_x[r][None]
    return out

def redundant(occ, cand):
    """voxels of cand whose removal keeps every silhouette pixel of occ covered (both axes): silhouette-redundant"""
    rest = occ & ~cand
    pz, px = projZ(occ), projX(occ); rz, rx = projZ(rest), projX(rest)
    lostz, lostx = pz & ~rz, px & ~rx
    return cand & ~ray_vol(lostz, lostx, *occ_dims(occ))

def occ_dims(o): return (o.shape[1] // R, o.shape[0] // R, o.shape[2] // R)

# ------------------------------------------------------------------ checks (LLM-free first)
def check_pairs(M, W, H, D):
    """(b) outline disagreement between opposite views: region = rays through the XOR of the pair, opened (no edge noise)"""
    out = {}; reg = np.zeros((W * R, H * R, D * R), bool)
    for a, b, ax in (("front", "back", "z"), ("right", "left", "x")):
        if b not in M: continue
        j = lib.iou(M[a], M[b]); x = M[a] ^ M[b]
        x = ndimage.binary_opening(x, np.ones((R, R)))                     # ignore sub-block edge noise
        frac = float(x.sum() / max((M[a] | M[b]).sum(), 1))
        out[f"{a}/{b}"] = {"iou": round(j, 3), "xor_frac": round(frac, 3), "fired": j < PAIR_THR}
        if j < PAIR_THR:
            x = ndimage.binary_dilation(x, iterations=R)
            reg |= ray_vol(x if ax == "z" else None, x if ax == "x" else None, H, W, D)
    return out, reg

def check_ghosts(M, T, W, H, D, base):
    """(a) visual-hull ambiguity: at a height where BOTH axis silhouettes split into >= 2 separate runs, the carve makes a
    runs_z x runs_x grid of columns although the object may have fewer (castle turrets). Region = those layers' columns
    that lie in a 'cross' cell (not directly supported as the single run)."""
    Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left"))
    Hs = H * R; reg = np.zeros((W * R, Hs, D * R), bool); rows = 0
    def runs(row):
        lab, k = ndimage.label(ndimage.binary_closing(row, np.ones(R))); return lab, k
    for y in range(Hs):
        lz, kz = runs(Zs[Hs - 1 - y]); lx, kx = runs(Xs[Hs - 1 - y])
        if kz >= 2 and kx >= 2:
            rows += 1; reg[:, y, :] = (lz > 0)[:, None] & (lx > 0)[None, :]
    reg &= base
    # only worth flagging if the ambiguous grid holds a meaningful amount of material (>= 3% of the base)
    fired = reg.sum() >= 0.03 * base.sum()
    return {"ambiguous_rows_pct": round(100 * rows / Hs, 1), "voxels_pct": round(100 * reg.sum() / max(base.sum(), 1), 1), "fired": bool(fired)}, (reg if fired else reg & False)

def check_thin(M, T, W, H, D, base):
    """(c) thin drawn features (narrower than ~3 blocks) with weak support in the base projection"""
    out = {}; reg = np.zeros_like(base); pz, px = projZ(base), projX(base); tot = 0; miss = 0; MISS = []
    for v in T:
        m = M[v]; thin = m & ~ndimage.binary_opening(m, np.ones((3 * R, 3 * R)))
        thin = ndimage.binary_opening(thin, np.ones((2, 2)))
        p = pz if v in ("front", "back") else px
        lab, k = ndimage.label(thin)
        for i in range(1, k + 1):
            c = lab == i; n = c.sum()
            if n < 2 * R * R: continue
            tot += n; cov = (c & p).sum() / n
            # weak = not covered, or covered only by a 1-voxel-deep sliver (silhouette completion) along the ray
            if cov < 0.6:
                miss += n; cd = ndimage.binary_dilation(c, iterations=R); MISS.append((v, c & ~p))
                reg |= ray_vol(cd if v in ("front", "back") else None, cd if v in ("right", "left") else None, H, W, D)
    fired = miss >= 4 * R * R
    out = {"thin_px": int(tot), "missed_px": int(miss), "fired": bool(fired)}
    return out, (reg if fired else reg & False), (MISS if fired else [])

def extend_nearest(occ, miss2d, axis, allow):
    """LLM-free thin fix: each missed silhouette pixel copies the depth column of the nearest covered pixel (a spire grows
    from the roof below it, a tail from the body), clipped to the exact silhouettes"""
    Hs = occ.shape[1]; p = projZ(occ) if axis == "z" else projX(occ); add = np.zeros_like(occ)
    if not p.any(): return add
    _, ind = ndimage.distance_transform_edt(~p, return_indices=True)
    for a_, b_ in zip(*np.nonzero(miss2d & ~p)):
        sa, sb = ind[0][a_, b_], ind[1][a_, b_]; y, ys = Hs - 1 - a_, Hs - 1 - sa
        if axis == "z": add[b_, y, :] |= occ[sb, ys, :] & allow[b_, y, :]
        else: add[:, y, b_] |= occ[:, ys, sb] & allow[:, y, b_]
    return add & ~occ

def check_holes(V, M, W, H, D):
    """(d, drawing cue) see-through openings drawn in only ONE view of a pair: carving cannot make them"""
    n = 0; reg = np.zeros((W * R, H * R, D * R), bool)
    for a, b, shp, ax in (("front", "back", (H * R, W * R), "z"), ("right", "left", (H * R, D * R), "x")):
        if a not in V: continue
        ha = lib.rs(V[a]["holes"], shp, 0.5); hb = lib.rs(V[b]["holes"], shp, 0.5) if b in V else np.zeros(shp, bool)
        if a in ("right",): ha = ha[:, ::-1]
        if b in ("back",): hb = hb[:, ::-1]
        one = (ha ^ hb); one = ndimage.binary_opening(one, np.ones((R, R))); n += int(one.sum())
        if one.any(): reg |= ray_vol(one if ax == "z" else None, one if ax == "x" else None, H, W, D)
    return {"one_view_hole_px": n, "fired": n >= 4 * R * R}, reg

# ------------------------------------------------------------------ colour sampling incl. the top drawing (roofs are seen from above)
_TOP = {}
_fs4 = v4b.face_samples
def face_samples_top(B, V, T, W, H, D):
    S, N, (PI, PL) = _fs4(B, V, T, W, H, D)
    if "top" not in V or "orient" not in _TOP: return S, N, (PI, PL)
    k = v4b.KPX; lab = v4b.shading_flatten(V["top"]["rgb"].astype(float), V["top"]["mask"])
    from skimage.transform import resize
    g = resize(lab, (D * k, W * k, 3), order=1, anti_aliasing=False); m = resize(V["top"]["mask"].astype(float), (D * k, W * k), order=0) > 0.5
    o = _TOP["orient"]; g = [g, g[::-1], g[:, ::-1], g[::-1, ::-1]][o]; m = [m, m[::-1], m[:, ::-1], m[::-1, ::-1]][o]
    # orientation flips act on whole pixels; re-block after flipping (flip of k-subpixels within a block is harmless)
    g = g.reshape(D, k, W, k, 3).transpose(0, 2, 1, 3, 4).reshape(D, W, k * k, 3); m = m.reshape(D, k, W, k).transpose(0, 2, 1, 3).reshape(D, W, k * k)
    b = np.flip(B, 1); c = np.cumsum(b, 1); first = np.flip(b & (c == 1), 1)            # first block seen from above
    X, Y, Z = np.nonzero(first); px, pm = g[Z, X], m[Z, X]
    flat = np.ravel_multi_index((X, Y, Z), B.shape)
    ii = np.repeat(flat, k * k)[pm.ravel()]; ll = px.reshape(-1, 3)[pm.ravel()]
    PI = np.concatenate([PI, ii]); PL = np.concatenate([PL, ll])
    cnt = np.bincount(PI, minlength=B.size); N = cnt.reshape(B.shape).astype(float)
    for ch in range(3): S[..., ch] = (np.bincount(PI, PL[:, ch], minlength=B.size) / np.maximum(cnt, 1)).reshape(B.shape)
    N[N < k * k / 4] = 0
    return S, N, (PI, PL)
v4b.face_samples = face_samples_top

# ------------------------------------------------------------------ build
def build(subj):
    S = lib.SUBJECTS[subj]; t0 = time.time(); rep = {"subject": subj}
    V = {v: lib.load_view(p) for v, p in S["views"].items()}
    W, H, D = lib.block_dims(V, S["organic"]); rep["dims"] = [W, H, D]
    M, flips = lib.view_masks(V, W, H, D, R)
    _TOP.clear()
    if "top_orient" in flips: _TOP["orient"] = flips["top_orient"]
    base, hull_occ, rep["base"] = base_volume(V, M, flips, W, H, D, S["organic"])
    # trusted views without the LLM: consistent pair -> both; else the view whose outline agrees better with the base projection
    T = []
    for a, b in (("front", "back"), ("right", "left")):
        if b not in M: T.append(a); continue
        if lib.iou(M[a], M[b]) >= PAIR_THR: T += [a, b]
        else:
            p = projZ(base) if a == "front" else projX(base); T.append(a if lib.iou(M[a], p) >= lib.iou(M[b], p) else b)
    checks = {}
    checks["b_pairs"], reg_b = check_pairs(M, W, H, D)
    checks["a_ghost_grid"], reg_a = check_ghosts(M, T, W, H, D, base)
    checks["c_thin"], reg_c, miss_c = check_thin(M, T, W, H, D, base)
    checks["d_holes"], reg_d = check_holes(V, M, W, H, D)
    need = any(c.get("fired") for c in (checks["a_ghost_grid"], checks["d_holes"])) or any(c["fired"] for c in checks["b_pairs"].values())
    checks["c_thin"]["fix"] = "LLM-free extend-nearest (+ shapes when the LLM is called anyway)"
    if os.environ.get("V5_FORCE_LLM") in ("0", "1"): need = os.environ["V5_FORCE_LLM"] == "1"
    rep["checks"] = checks; rep["llm_needed"] = bool(need); rep["trusted_views"] = T
    occ = base.copy(); shape_cov = np.zeros_like(base); pid_full = None; parts = []; thin_add = np.zeros_like(base)
    if need:
        a = parts4.ask(subj, W, H, D, "sonnet2") or parts4.ask(subj, W, H, D, "sonnet")    # cached; calls the CLI only if missing
        parts = a["spec"]["parts"]; rep["parts_source"] = a.get("source"); rep["llm_cli_usd_cached"] = a.get("llm_usd")
        W0, H0, D0 = a["dims"]; po, pid, sub, _ = v4b.raster_all(parts, W0, H0, D0)
        if [W0, H0, D0] != [W, H, D]:
            sh = (W * R, H * R, D * R); po, pid, sub = v4b.stretch(po, sh), v4b.stretch(pid, sh), v4b.stretch(sub, sh)
        Hs = H * R; r = Hs - 1 - np.arange(Hs)
        Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left"))
        po, pid, sub, rep["snap"] = v4b.snap_extent(po, pid, sub, [Zs.any(0), Zs.any(1)[r], Xs.any(0)])
        allow = ray_vol(None, None, H, W, D) | True
        allow = (Zs[r].T[:, :, None] & Xs[r][None])                         # exact trusted silhouettes
        pd = ndimage.binary_dilation(po, iterations=R)                       # shapes + 1 block tolerance
        act = {}
        # (a)+(b): in flagged regions the base is intersected with the shapes (phantoms out) and shapes fill gaps
        RB = (reg_a | reg_b)
        if RB.any():
            new = (base & pd) | (po & allow)
            act["intersect_vox"] = int((occ & RB & ~new).sum()); act["fill_vox"] = int((new & RB & ~occ).sum())
            occ = np.where(RB, new, occ); shape_cov |= RB & po
        # (a, shape-validated) ghost components anywhere: base voxels far from every shape AND silhouette-redundant
        far = base & ~ndimage.binary_dilation(po, iterations=int(1.5 * R)) & occ
        lab, k = ndimage.label(far); sz = np.bincount(lab.ravel()); sz[0] = 0
        big = np.isin(lab, np.nonzero(sz >= 8 * R ** 3)[0])
        ghost = redundant(occ, big) if big.any() else big
        act["ghost_removed_vox"] = int(ghost.sum()); occ &= ~ghost
        # (c): thin misses -> shapes clipped to the silhouettes, only on the flagged rays
        if reg_c.any():
            add = po & allow & reg_c & ~occ; act["thin_added_vox"] = int(add.sum()); occ |= add; shape_cov |= reg_c & po; thin_add = add
        # (d): LLM subtract ops (hollows/courtyards/arches) kept unless the drawings contradict them (they must be
        #      silhouette-redundant for >= 90% of their voxels), plus one-view drawn holes
        if sub.any():
            labs_, ks = ndimage.label(sub); applied = 0
            for i in range(1, ks + 1):
                c = (labs_ == i) & occ
                if not c.any(): continue
                ok = redundant(occ, c)
                if ok.sum() >= 0.9 * c.sum(): occ &= ~c; applied += 1
            act["subtract_ops_applied"] = applied; checks["d_holes"]["llm_subtract_candidates"] = int(ks)
        if checks["d_holes"]["fired"]:
            cut = reg_d & ~po & redundant(occ, reg_d & occ); act["one_view_hole_vox"] = int(cut.sum()); occ &= ~cut
        rep["actions"] = act
        # part id for every voxel: nearest shape voxel (for colour roles / smoothing groups)
        _, ind = ndimage.distance_transform_edt(pid < 0, return_indices=True); pid_full = pid[tuple(ind)]
    if miss_c:   # (c) LLM-free thin fix, applied after the shape steps
        Hs = H * R; r = Hs - 1 - np.arange(Hs)
        Zs, Xs = v4b.sil(M, T, ("front", "back")), v4b.sil(M, T, ("right", "left")); allow_e = Zs[r].T[:, :, None] & Xs[r][None]
        ext = np.zeros_like(occ)
        for v, m2 in miss_c: ext |= extend_nearest(occ | ext, m2, "z" if v in ("front", "back") else "x", allow_e)
        rep["thin_extended_vox"] = int(ext.sum()); occ |= ext; thin_add = thin_add | ext
    Mt = {v: M[v] for v in T}
    B, rep["completion_added"] = lib.to_blocks(occ, Mt, W, H, D, R, fallback=hull_occ)
    if thin_add.any():   # thin shapes are 1-2 blocks wide: a block counts at 25% subvoxel fill (as in round 3)
        Ft = (thin_add | (occ & ndimage.binary_dilation(thin_add, iterations=R))).reshape(W, R, H, R, D, R).mean((1, 3, 5)); B |= Ft >= 0.25
    # floating fragments: 6-connected pieces smaller than max(4 blocks, 0.5% of the largest piece) are dropped
    lab, k = ndimage.label(B); sz = np.bincount(lab.ravel()); sz[0] = 0
    keep = sz >= max(4, 0.005 * sz.max()); keep[0] = False; rep["fragments_dropped_blocks"] = int(B.sum() - keep[lab].sum()); B = keep[lab]
    # colour: drawing clusters everywhere (v4 'px'), LLM part colour on shape-covered blocks
    if pid_full is None: bpid = np.zeros(B.shape, int); parts_c = [{"name": "body", "role": "wall", "colour": "#888888"}]
    else:
        Pb = pid_full.reshape(W, R, H, R, D, R).transpose(0, 2, 4, 1, 3, 5).reshape(W, H, D, -1)
        bpid = np.apply_along_axis(lambda v: np.bincount(v[v >= 0]).argmax() if (v >= 0).any() else 0, 3, Pb); parts_c = parts
    Tc = T
    # without parts there are no part groups to merge regions into: keep drawing regions down to 1% (mode filter still cleans)
    v4b.REGION_MIN = 0.1 if pid_full is not None else 0.01
    blk, ids = v4b.colour_match_px(B, bpid, parts_c, V, Tc, W, H, D, rep)
    if pid_full is not None:
        cov = shape_cov.reshape(W, R, H, R, D, R).mean((1, 3, 5)) >= 0.5
        ids2, labs = v4b.block_table(); assert ids2 == ids
        # anti-murk: anywhere, a block whose drawing colour agrees with its nearest part's LLM colour (dE < 20, L* x0.5) takes
        # the LLM colour (same material, minus the render shading); disagreeing blocks keep the drawing colour
        llm_blk = {}
        for i in np.unique(bpid[B]):
            h = parts[i].get("colour", "#888888")
            try: rgb = [int(h[q:q + 2], 16) for q in (1, 3, 5)]
            except Exception: rgb = [136, 136, 136]
            l3 = skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0]; llm_blk[i] = (l3, int(np.linalg.norm(labs - l3, axis=1).argmin()))
        agree = 0
        for i, (l3, bi) in llm_blk.items():
            m = B & (bpid == i) & ~cov
            if not m.any(): continue
            dl = np.linalg.norm((labs[blk[m]] - l3) * np.array([0.5, 1, 1]), axis=1) < 20
            idx = tuple(a[dl] for a in np.nonzero(m)); blk[idx] = bi; agree += int(dl.sum())
        rep["llm_colour_agree_blocks"] = agree
        for i in np.unique(bpid[B & cov]):
            h = parts[i].get("colour", "#888888")
            try: rgb = [int(h[q:q + 2], 16) for q in (1, 3, 5)]
            except Exception: rgb = [136, 136, 136]
            lab3 = skc.rgb2lab(np.array(rgb, float)[None, None] / 255)[0, 0]; blk[B & cov & (bpid == i)] = int(np.linalg.norm(labs - lab3, axis=1).argmin())
        rep["shape_coloured_blocks"] = int((B & cov).sum())
    d = lib.to_model_json(B, blk, ids, f"{subj}_v5")
    rep["audit"] = lib.audit(d); rep["size"] = d["size"]; rep["seconds"] = round(time.time() - t0, 2)
    od = f"{V5}/results/{subj}__V5"; os.makedirs(od, exist_ok=True)
    json.dump(d, open(f"{od}/model.json", "w")); json.dump(rep, open(f"{od}/report.json", "w"), indent=1, default=str)
    fired = [k for k, c in checks.items() if (c.get("fired") if "fired" in c else any(x["fired"] for x in c.values()))]
    print(json.dumps({"subject": subj, "fired": fired, "llm": rep["llm_needed"], "actions": rep.get("actions"), "frag": rep["fragments_dropped_blocks"],
                      "audit": rep["audit"], "s": rep["seconds"]}), flush=True)

if __name__ == "__main__":
    for s in sys.argv[1:]:
        try: build(s)
        except Exception as e:
            import traceback; traceback.print_exc(); print(json.dumps({"subject": s, "error": str(e)}), flush=True)
