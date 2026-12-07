#!/usr/bin/env python3
"""v6 combined: router (organic vs building) -> animals: SmL (Sonnet parts + shape matching + LLM colours);
buildings: checks -> pass: B path (no LLM) | flagged: v5 gated shapes; both paths get r4 thin add-back + fragment cleanup.
Every stage is captured (block grids + region masks) into results/<subj>__V6/stages.npz for the pass renders."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, importlib.util
import numpy as np
from scipy import ndimage
from skimage import color as skc, measure
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, f"{MFROOT}/v4")
import lib, parts4
def _load(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
v5 = _load("v5b", f"{MFROOT}/v5/build.py"); v4b = v5.v4b
R = 3; V6 = f"{MFROOT}/v6"
THR = {"route_rect_building": 0.37, "route_rect_animal": 0.27, "pair_iou": 0.80, "pair_area": 0.04, "ghost_frac": 0.03,
       "thin_cov": 0.60, "thin_min_px_blocks2": 4, "hole_min_blocks2": 4, "frag_frac": 0.005, "frag_min": 4}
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
    else:   # ambiguous: fold into the parts call (needed anyway on most such subjects): roof/window/door roles => building
        W, H, D = lib.block_dims(V, False); a = parts4.ask(subj, W, H, D, "sonnet2") or parts4.ask(subj, W, H, D, "sonnet")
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

def load_parts(subj, W, H, D, M, T):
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

# ------------------------------------------------------------------ build
def build(subj):
    S = lib.SUBJECTS[subj]; t0 = time.time(); rep = {"subject": subj}; st = {}
    V = {v: lib.load_view(p) for v, p in S["views"].items()}
    rt = route(subj, V); rep["route"] = rt; organic = rt["route"] == "animal"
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
        po, pid, sub, snap = v4b.snap_extent(po, pid, sub, [Zs.any(0), Zs.any(1)[r], Xs.any(0)])
        tol = 2; allow = (ndimage.binary_dilation(Zs, iterations=tol)[r].T[:, :, None] & ndimage.binary_dilation(Xs, iterations=tol)[r][None])
        trim = po & ~allow
        exact = Zs[r].T[:, :, None] & Xs[r][None]
        missZ = Zs & ~projZ(po & allow); missX = Xs & ~projX(po & allow)
        checks["s_outside_silhouette"] = {"value": round(float(trim.sum() / max(po.sum(), 1)), 3), "thr": 0.0, "fired": bool(trim.any()),
                                          "action": "trim parts voxels outside the trusted silhouettes / visual hull"}
        checks["s_missing_material"] = {"value": round(float((missZ.sum() + missX.sum()) / max(Zs.sum() + Xs.sum(), 1)), 3), "thr": 0.0,
                                        "fired": bool(missZ.any() or missX.any()), "action": "add back from carve / extend nearest part (thin add-back)"}
        checks["snap"] = {"value": snap, "thr": "3% extent mismatch", "fired": any(s_ != 1.0 for s_ in snap), "action": "stretch parts extent onto silhouette bbox"}
        st["reg_trim"] = bmask(trim, W, H, D); st["reg_miss"] = bmask(v5.ray_vol(missZ, missX, H, W, D) & exact & ~po, W, H, D)
        hullcap = ndimage.binary_dilation(hull_occ, iterations=1)   # parts may not exceed the visual hull (+1 subvoxel)
        trim |= po & allow & ~hullcap; st["reg_trim"] = bmask(trim, W, H, D)
        checks["s_outside_silhouette"]["value"] = round(float(trim.sum() / max(po.sum(), 1)), 3)
        occ = po & allow & hullcap; pid = np.where(occ, pid, -1)
        st["shapes"] = blocks(occ, W, H, D); st["shapes_kind"] = "trim + snap to silhouettes"
        shape_cov = occ.copy()
    else:
        # ---------------- building
        st["base"] = blocks(base, W, H, D); st["base_kind"] = "carve + depth (B)"
        T, regs, miss_c = building_checks(M, V, W, H, D, base, checks, st)
        reg_a, reg_b, reg_d = regs["a"], regs["b"], regs["d"]; cd = {"fired": checks["d_one_view_holes"]["fired"]}
        need = checks["a_ghost_grid"]["fired"] or checks["d_one_view_holes"]["fired"] or any(c["fired"] for k, c in checks.items() if k.startswith("b_"))
        occ = base.copy(); act = {}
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
            big = np.isin(lab, np.nonzero(sz >= 8 * R ** 3)[0]); ghost = v5.redundant(occ, big) if big.any() else big
            occ &= ~ghost; st["sh_ghost_removed"] = bmask(ghost, W, H, D); st["sh2"] = blocks(occ, W, H, D)
            checks["a2_ghost_vs_shapes"] = {"value": round(float(ghost.sum() / max(base.sum(), 1)), 3), "thr": "far from shapes & silhouette-redundant, >= 8 blocks",
                                            "fired": bool(ghost.any())}
            applied = 0; subr = np.zeros_like(occ)
            if sub.any():
                labs_, ks = ndimage.label(sub)
                for i in range(1, ks + 1):
                    c = (labs_ == i) & occ
                    if c.any() and v5.redundant(occ, c).sum() >= 0.9 * c.sum(): occ &= ~c; subr |= c; applied += 1
            checks["d2_llm_subtract_ops"] = {"value": f"{applied}/{int(ndimage.label(sub)[1]) if sub.any() else 0} applied", "thr": ">= 90% silhouette-redundant", "fired": applied > 0}
            st["sh_subtract"] = bmask(subr, W, H, D); st["sh3"] = blocks(occ, W, H, D)
            if cd["fired"]:
                cut = reg_d & ~po & v5.redundant(occ, reg_d & occ); occ &= ~cut; st["sh_hole_cut"] = bmask(cut, W, H, D)
                checks["d_one_view_holes"]["action_vox"] = int(cut.sum())
            st["shapes"] = blocks(occ, W, H, D); st["shapes_kind"] = "gated shapes: intersect / fill / ghost-remove / subtract"
        else:
            st["shapes"] = st["base"].copy(); st["shapes_kind"] = "skipped (all checks passed, no LLM)"
    rep["trusted_views"] = T; rep["llm_called"] = llm_called; rep["checks"] = checks
    # ---------------- thin add-back (both paths)
    b1, b2 = thin_addback(occ, base, sub, M, T, W, H, D)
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
    st["thin"] = Bb.copy(); st["thin_added"] = Bb & ~blocks(occ, W, H, D)
    checks["c2_thin_addback"] = {"value": int(st["thin_added"].sum()), "thr": "missed silhouette px", "fired": bool(st["thin_added"].any()), "unit": "blocks added"}
    # ---------------- fragments
    B, dropped = drop_fragments(Bb); st["clean"] = B; st["dropped"] = dropped
    checks["f_fragments"] = {"value": int(dropped.sum()), "thr": f"6-conn pieces < max({THR['frag_min']}, {THR['frag_frac']*100:.1f}% of largest)", "fired": bool(dropped.any()), "unit": "blocks dropped"}
    # ---------------- colour
    if parts is not None:
        bpid = part_ids(pid, W, H, D); ids, labs = v4b.block_table()
        if organic:   # SmL: LLM part colours
            blk = np.full(B.shape, -1, int)
            for i in np.unique(bpid[B]): blk[B & (bpid == i)] = int(np.linalg.norm(labs - llm_lab(parts[i]), axis=1).argmin())
            rep["colour"] = "LLM part colours"
        else:         # v5 colouring: drawing clusters + LLM colour where shape-covered or agreeing
            v4b.REGION_MIN = 0.1; blk, ids = v4b.colour_match_px(B, bpid, parts, V, T, W, H, D, rep)
            cov = blocks(shape_cov, W, H, D)
            for i in np.unique(bpid[B]):
                l3 = llm_lab(parts[i]); bi = int(np.linalg.norm(labs - l3, axis=1).argmin())
                m = B & (bpid == i); dl = np.zeros(B.shape, bool)
                dl[m] = np.linalg.norm((labs[blk[m]] - l3) * np.array([0.5, 1, 1]), axis=1) < 20
                blk[(m & cov) | dl] = bi
    else:
        v4b.REGION_MIN = 0.01; bp = np.zeros(B.shape, int)
        blk, ids = v4b.colour_match_px(B, bp, [{"name": "body", "role": "wall", "colour": "#888888"}], V, T, W, H, D, rep)
    d = lib.to_model_json(B, blk, ids, f"{subj}_v6")
    rep["audit"] = lib.audit(d); rep["size"] = d["size"]; rep["seconds"] = round(time.time() - t0, 2)
    rep["stage_blocks"] = {k: int(v.sum()) for k, v in st.items() if isinstance(v, np.ndarray) and k in ("base", "shapes", "thin", "clean")}
    od = f"{V6}/results/{subj}__V6"; os.makedirs(od, exist_ok=True)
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
