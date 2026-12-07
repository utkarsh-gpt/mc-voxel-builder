#!/usr/bin/env python3
"""v3 hybrid: B carve+depth base + compact LLM structural hints.  build.py <variant> <subjects...>
variants: B0 (no hints, v3 code path), Hh (Haiku hints), Hs (Sonnet hints)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time
import numpy as np
from scipy import ndimage
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, hints as H_
R = 3
GUARD = os.environ.get("V3_NOGUARD") != "1"
PAIRS = {"front": "back", "back": "front", "right": "left", "left": "right"}

def box_mask(b, W, H, D):
    """0..1 box -> subvoxel mask [x,y,z]"""
    x0, y0, z0, x1, y1, z1 = [float(v) for v in b]
    xs = (np.arange(W * R) + .5) / (W * R); ys = (np.arange(H * R) + .5) / (H * R); zs = (np.arange(D * R) + .5) / (D * R)
    return ((xs >= min(x0, x1)) & (xs <= max(x0, x1)))[:, None, None] & ((ys >= min(y0, y1)) & (ys <= max(y0, y1)))[None, :, None] & \
           ((zs >= min(z0, z1)) & (zs <= max(z0, z1)))[None, None, :]

def prim_mask(t, W, H, D):
    x0, y0, z0, x1, y1, z1 = [float(v) for v in t["box"]]
    xs = (np.arange(W * R) + .5) / (W * R); ys = (np.arange(H * R) + .5) / (H * R); zs = (np.arange(D * R) + .5) / (D * R)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    cx, cz, rx, rz = (x0 + x1) / 2, (z0 + z1) / 2, max(abs(x1 - x0) / 2, .5 / (W * R)), max(abs(z1 - z0) / 2, .5 / (D * R))
    yl, yh = min(y0, y1), max(y0, y1); iny = (Y >= yl) & (Y <= yh)
    if t.get("shape") == "cone":
        f = np.clip((yh - Y) / max(yh - yl, 1e-6), 0, 1); return iny & (((X - cx) / rx) ** 2 + ((Z - cz) / rz) ** 2 <= f ** 2 + 1e-9)
    if t.get("shape") == "cylinder":
        return iny & (((X - cx) / rx) ** 2 + ((Z - cz) / rz) ** 2 <= 1)
    return box_mask(t["box"], W, H, D)

def face_colours(B, V, W, H, D, flips):
    """lib.face_colours, but a dropped (unreliable) view borrows its pair partner's drawing, mirrored"""
    V2 = dict(V); f2 = dict(flips)
    if "front" not in V2 and "back" in V2:
        V2["front"] = {**V2["back"], "rgb": V2["back"]["rgb"][:, ::-1]}; f2.pop("back_flipped", None)
    if "right" not in V2 and "left" in V2:
        V2["right"] = {**V2["left"], "rgb": V2["left"]["rgb"][:, ::-1]}; f2.pop("left_flipped", None)
    return lib.face_colours(B, V2, W, H, D, f2)

def build(variant, subj):
    S = lib.SUBJECTS[subj]; t0 = time.time(); rep = {"subject": subj, "variant": variant}
    Vall = {v: lib.load_view(p) for v, p in S["views"].items()}
    W, H, D = lib.block_dims(Vall, S["organic"]); rep["dims"] = [W, H, D]
    hint = {}
    if variant in ("Hh", "Hs"):
        a = H_.ask(subj, Vall, W, H, D, model="haiku" if variant == "Hh" else "sonnet"); hint = a["hints"] or {}
        rep["llm"] = {"cli_usd": a["cli_usd"], "prod_est_usd": a["prod_est"]["usd"], "model": a["model"]}; rep["hints"] = hint
    # 1. drop angled/unreliable views (never both of a pair, never the front if it has no partner)
    V = dict(Vall); dropped = []; rejected = []
    M0, _ = lib.view_masks(Vall, W, H, D, R)
    pj = {"front": lib.iou(M0["front"], M0["back"]) if "back" in M0 else 1.0,
          "right": lib.iou(M0["right"], M0["left"]) if "left" in M0 else 1.0}
    pj.update({"back": pj["front"], "left": pj["right"]}); rep["pair_iou_raw"] = {k: round(v, 3) for k, v in pj.items()}
    for v in hint.get("unreliable_views") or []:
        v = str(v).lower().replace(" view", "").strip()
        if v in V and v in PAIRS and PAIRS[v] in V and PAIRS[v] not in dropped and (not GUARD or pj[v] < 0.85): V.pop(v); dropped.append(v)
        elif v in Vall: rejected.append(v)
    rep["rejected_unreliable"] = rejected
    rep["dropped_views"] = dropped
    Vc = dict(V)
    if "front" not in Vc:   # carving code is written around a front and a right view: re-label the partner, mirrored
        b = Vc.pop("back"); Vc["front"] = {**b, "mask": b["mask"][:, ::-1], "holes": b["holes"][:, ::-1], "rgb": b["rgb"][:, ::-1]}
    if "right" not in Vc:
        l = Vc.pop("left"); Vc["right"] = {**l, "mask": l["mask"][:, ::-1], "holes": l["holes"][:, ::-1], "rgb": l["rgb"][:, ::-1]}
    M, flips = lib.view_masks(Vc, W, H, D, R)
    # 2. hull with per-band slice shape
    sq, r2 = lib.hull(M, W, H, D, R, prior=None); rep.update(r2)
    rd, _ = lib.hull(M, W, H, D, R, prior="superellipse")
    default_round = S["organic"] if "type" not in hint else hint.get("type") == "animal"
    shape = np.full(H * R, default_round)
    for sl in hint.get("slices") or []:
        try:
            y0, y1 = sorted(float(v) for v in sl["y"]); a_, b_ = int(y0 * H * R), int(np.ceil(y1 * H * R)); shape[a_:b_] = sl.get("shape") == "round"
        except Exception: pass
    occ = np.where(shape[None, :, None], rd, sq); rep["round_rows_pct"] = round(float(shape.mean()) * 100, 1)
    occ, rep["holes_carved"] = lib.carve_holes(occ, Vc, W, H, D, R)
    hull_occ = occ.copy()
    # 3. depth fusion (reliable views only)
    occ, rep["depth"] = lib.depth_carve(occ, Vc, W, H, D, R, flips=flips)
    # 4. symmetry
    if hint.get("symmetric_x") is True:
        sym = lib.iou(M["front"], M["front"][:, ::-1]); rep["front_mirror_iou"] = round(sym, 3)
        if not GUARD or sym >= 0.85: occ = occ & occ[::-1]; rep["symmetrised"] = True
    Hs_, Ws_, Ds_ = H * R, W * R, D * R; r = Hs_ - 1 - np.arange(Hs_)
    # 5. subtract hints (silhouette completion below puts back any ray they would empty)
    sub_n = 0
    # guards: courtyards/hollows only inside the horizontally-eroded hull (walls survive); arches/gaps only where at least one
    # reliable drawing actually shows background there; total removal capped at 35% of the volume
    inner = np.stack([ndimage.binary_erosion(hull_occ[:, y], iterations=2 * R) for y in range(H * R)], 1)
    seen_empty = np.zeros_like(occ)
    for key in ("front", "back"):
        if key in M: seen_empty |= (~M[key][r]).T[:, :, None]
    for key in ("right", "left"):
        if key in M: seen_empty |= (~M[key][r])[None]
    cap = 0.5 * occ.sum(); applied = []
    for s_ in (hint.get("subtract") or [])[:8]:
        try:
            m = box_mask(s_["box"], W, H, D)
            kind = str(s_.get("what", "")).lower()
            if GUARD and kind == "courtyard":   # the LLM box only says "there is a yard, at these heights": the yard is everything
                b = [float(v) for v in s_["box"]]    # inside the walls (hull eroded by ~2.5 blocks) in that height band
                ys = (np.arange(H * R) + .5) / (H * R); top = min(max(b[1], b[4]), float((hint.get("upper") or {}).get("above_y") or 1))
                band = (ys >= min(b[1], b[4])) & (ys <= top)
                wall = int(round(2.5 * R)); m = np.stack([ndimage.binary_erosion(hull_occ[:, y], iterations=wall) if band[y]
                                                          else np.zeros_like(hull_occ[:, y]) for y in range(H * R)], 1)
            elif GUARD: m &= inner if kind == "hollow" else seen_empty
            n = int((occ & m).sum())
            if n and sub_n + n <= (0.7 * occ.sum() + sub_n if kind == "courtyard" else cap): sub_n += n; occ &= ~m; applied.append(s_.get("what"))
        except Exception: pass
    rep["subtract_applied"] = applied
    # 5b. upper parts: above above_y, keep only the listed footprints (resolves the visual-hull "phantom tower grid")
    up = hint.get("upper") or {}; rep["upper_removed"] = 0
    try:
        ay = float(up.get("above_y")); parts = up.get("parts") or []
        if parts and 0.2 < ay < 0.95:
            xs = (np.arange(W * R) + .5) / (W * R); zs = (np.arange(D * R) + .5) / (D * R); keep = np.zeros((W * R, D * R), bool)
            for q in parts:
                x0, z0, x1, z1 = [float(v) for v in q["xz"]]; x0, x1 = sorted((x0, x1)); z0, z1 = sorted((z0, z1))
                pad = 0.5 / max(W, D)   # half a block of slack
                if q.get("shape") == "round":
                    cx, cz, rx, rz = (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2 + pad, (z1 - z0) / 2 + pad
                    keep |= ((xs[:, None] - cx) / rx) ** 2 + ((zs[None] - cz) / rz) ** 2 <= 1
                else:
                    keep |= ((xs >= x0 - pad) & (xs <= x1 + pad))[:, None] & ((zs >= z0 - pad) & (zs <= z1 + pad))[None]
            y0 = int(ay * H * R); above = occ[:, y0:]; rm = above & ~keep[:, None, :]
            if not GUARD or rm.sum() <= 0.7 * max(above.sum(), 1):
                rep["upper_removed"] = int(rm.sum()); occ[:, y0:] &= keep[:, None, :]; hull_occ[:, y0:] &= keep[:, None, :]
    except Exception: pass
    rep["subtract_voxels"] = sub_n
    # 6. thin parts: add where every reliable silhouette allows it (1-block tolerance); protected from later steps
    Hs_, Ws_, Ds_ = H * R, W * R, D * R; r = Hs_ - 1 - np.arange(Hs_)
    Zm = M["front"] | M.get("back", M["front"]); Xm = M["right"] | M.get("left", M["right"])
    Zd = ndimage.binary_dilation(Zm, iterations=R); Xd = ndimage.binary_dilation(Xm, iterations=R)
    allow = Zd[r][:, :, None].transpose(1, 0, 2) & Xd[r][None]
    add_n = 0; thin_occ = np.zeros_like(occ); thin_rej = []
    for t in (hint.get("thin") or [])[:8]:
        try:
            b = [float(v) for v in t["box"]]
            if GUARD and abs(b[3] - b[0]) * abs(b[5] - b[2]) > 0.25: thin_rej.append(t.get("what")); continue   # not thin
            m = prim_mask(t, W, H, D) & allow; thin_occ |= m; add_n += int((m & ~occ).sum())
        except Exception: pass
    occ |= thin_occ; hull_occ |= thin_occ; rep["thin_added_voxels"] = add_n; rep["thin_rejected"] = thin_rej
    # 7. blocks (thin parts count at a lower threshold), colour, palette
    B, rep["completion_added"] = lib.to_blocks(occ, M, W, H, D, R, fallback=hull_occ)
    if thin_occ.any():
        Ft = thin_occ.reshape(W, R, H, R, D, R).mean((1, 3, 5)); B |= Ft >= 0.25
    C, surf = face_colours(B, V if "front" in V and "right" in V else Vc, W, H, D, flips)
    blk, ids = lib.palette_map(B, C, surf)
    d = lib.to_model_json(B, blk, ids, f"{subj}_{variant}")
    rep["audit"] = lib.audit(d); rep["size"] = d["size"]; rep["seconds"] = round(time.time() - t0, 2)
    od = f"{H_.V3}/results/{subj}__{variant}"; os.makedirs(od, exist_ok=True)
    json.dump(d, open(f"{od}/model.json", "w")); json.dump(rep, open(f"{od}/report.json", "w"), indent=1, default=str)
    print(json.dumps({k: rep.get(k) for k in ("subject", "variant", "size", "audit", "dropped_views", "llm", "seconds")}, default=str), flush=True)

if __name__ == "__main__":
    for s in sys.argv[2:]:
        try: build(sys.argv[1], s)
        except Exception as e:
            import traceback; traceback.print_exc(); print(json.dumps({"subject": s, "error": str(e)}), flush=True)
