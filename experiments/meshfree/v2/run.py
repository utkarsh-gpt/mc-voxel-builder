#!/usr/bin/env python3
"""run.py <method> <subject>...   methods: A (carve+prior+holes), B (A + depth fusion), C (LLM parts, see parts.py), D (single view)"""
import sys, os, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
R = 3
def build(method, subj):
    S = lib.SUBJECTS[subj]; t0 = time.time(); rep = {"subject": subj, "method": method}
    V = {v: lib.load_view(p) for v, p in S["views"].items()}
    rep["mask_src"] = {v: V[v]["src"] for v in V}
    W, H, D = lib.block_dims(V, S["organic"])
    if method == "D":
        import single; W, H, D = single.dims(S, S["organic"])
    rep["dims_target"] = [W, H, D]
    M, flips = lib.view_masks(V, W, H, D, R); rep["flips"] = flips
    t1 = time.time()
    if method in ("A", "B"):
        occ, r2 = lib.hull(M, W, H, D, R, prior="superellipse" if S["organic"] else None); rep.update(r2)
        occ, rep["holes_carved"] = lib.carve_holes(occ, V, W, H, D, R)
        hull_occ = occ.copy()
        if method == "B":
            occ, rep["depth"] = lib.depth_carve(occ, V, W, H, D, R, flips=flips)
    elif method in ("C", "Cs"):
        import parts; occ, rep["parts"] = parts.occupancy(subj, V, M, W, H, D, R, model="opus" if method == "C" else "sonnet")
    elif method == "C2":   # parts intersected with the (dilated) hull
        import parts
        from scipy import ndimage
        po, rep["parts"] = parts.occupancy(subj, V, M, W, H, D, R)
        hu, _ = lib.hull(M, W, H, D, R); occ = po & ndimage.binary_dilation(hu, iterations=R)
    elif method == "D":
        import single; occ, rep["single"] = single.occupancy(subj, S, W, H, D, R)
    rep["t_geometry"] = round(time.time() - t1, 2)
    B, rep["completion_added"] = lib.to_blocks(occ, M if method not in ("C", "Cs", "D") else {}, W, H, D, R,
                                               fallback=hull_occ if method == "B" else None)
    if method == "D":
        import single; C, surf = single.colours(subj, S, B)
    elif method in ("C", "Cs"):
        import parts; C = parts.colours(subj, B, R, model="opus" if method == "C" else "sonnet"); pad = np.pad(B, 1)
        surf = B & ~(pad[2:, 1:-1, 1:-1] & pad[:-2, 1:-1, 1:-1] & pad[1:-1, 2:, 1:-1] & pad[1:-1, :-2, 1:-1] & pad[1:-1, 1:-1, 2:] & pad[1:-1, 1:-1, :-2])
    else:
        C, surf = lib.face_colours(B, V, W, H, D, flips)
    blk, ids = lib.palette_map(B, C, surf)
    d = lib.to_model_json(B, blk, ids, f"{subj}_{method}")
    rep["audit"] = lib.audit(d); rep["size"] = d["size"]; rep["seconds"] = round(time.time() - t0, 2)
    od = f"{lib.V2}/results/{subj}__{method}"; os.makedirs(od, exist_ok=True)
    json.dump(d, open(f"{od}/model.json", "w")); json.dump(rep, open(f"{od}/report.json", "w"), indent=1, default=str)
    np.save(f"{od}/occ.npy", B)
    print(json.dumps({k: rep[k] for k in ("subject", "method", "size", "audit", "seconds") if k in rep}, default=str), flush=True)
    return rep
if __name__ == "__main__":
    m = sys.argv[1]
    for s in sys.argv[2:]:
        try: build(m, s)
        except Exception as e:
            import traceback; traceback.print_exc(); print(json.dumps({"subject": s, "method": m, "error": str(e)}), flush=True)
