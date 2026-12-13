"""round 31 H3 BOWL (switch N31_BOWL, default ON since 2026-12-13 by the owner; N31_BOWL=0 off): an arena / amphitheatre gets an open arena floor and seating
that steps down from the outer wall to the arena, laid as stairs. Rules written 2026-12-12 BEFORE any bowl build was looked at.

Why: kind31 (H2) answers "bowl" for the Colosseum, but the build is a filled oval: the drawings are elevations only (front /
right / back, no top view), so every column inside the outer wall is filled up to the wall's height (only a small hole in the
middle survives). The plan said "arena from the top plan (plan19)"; there is no top plan for the Colosseum, so the arena and
the seating come from the build's own footprint instead (a general rule, no per-subject numbers).

Only when kind31's answer for the build is "bowl". "courtyard": NO change in H3 (none of the 20 test builds is a courtyard;
a rule with nothing to test it on is not added). "hollow" / "solid": no change.
B1 footprint F = the top-view occupancy of the solid build with its holes filled; d = the distance (blocks, Euclidean) of each
   footprint column to the nearest column outside F (the grid edge counts as outside); dmax = max d.
B2 arena: columns with d >= A * dmax, A = 0.6 (Roman amphitheatres: arena / outer size about 0.35-0.5). Everything above the
   ground row y = 0 is emptied there (the arena floor = the ground row, open to the sky).
B3 outer wall: columns with d <= S, S = 2 (the 2-block shell); its height hw = the top of the nearest outer-wall column.
B4 seating: columns with S < d < dA (dA = A * dmax): top t = round(1 + (hw - 2 - 1) * (dA - d) / (dA - S)), i.e. a straight
   slope from 2 blocks below the outer wall's top (a 2-block parapet) down to 1 block above the arena floor; cells above t are
   emptied; a column is never raised (t is capped at its own top).
B5 stairs: every seating top cell (no block above it) whose 4-neighbour towards the arena (the one with the LARGEST d; fix
   2026-12-12 before any build: the first text said "smallest", a slip, the arena is the deepest part of the footprint) has a
   lower top becomes stairs half=bottom, facing away from the arena (the raised step towards the outer wall, so the rows face
   the arena); block = frame24.variant(its own block, "stairs") (same texture, else nearest colour of the same material kind
   within dE 12 / 25); no variant -> stays a full block (counted).
B6 order: B2-B4 run on the solid build BEFORE v8 hollow_shell (so the seating wedge gets the same 2-block skin and the space
   under the seats is hollow, like the vaults under real seating; OPEN's arches then reach it); B5 runs at export. Colours are
   unchanged (each remaining cell keeps the colour the colour stage gave it).
B7 report CTX["bowl31"]: dmax, columns arena / seating, cells emptied, stairs placed / kept full, and the front / right / top
   outline IoU against the build without BOWL (report only, no give-back: the far wall keeps the elevations' outline).
AMENDMENT 1 (2026-12-12, after the first bowl build W_bowl, by eye): B2 says "the arena floor = the ground row", but where the
   old build had a hole through the middle there was no ground row, so the arena showed a ragged hole to the void. Arena columns
   with no block at y = 0 get one at export; its block = the most common block of the arena's existing ground cells (else of
   the whole ground row). Reported as CTX["bowl31"]["floor_added"].
Proof (round 31): Colosseum before/after with cut-away views; the 19 other builds byte-identical (kind is not bowl)."""
import os, sys, json
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
A, S = 0.6, 2

def on(): return os.environ.get("N31_BOWL", "1").strip().lower() not in ("", "0", "false", "off", "no")   # default ON since 2026-12-13 (owner)

def carve(B):
    """B2-B4 on the solid grid B (W, H, D; y up), in place. Returns (report, stairs {cell: facing}, arena columns (W, D))."""
    W, H, D = B.shape; B0 = B.copy()
    F = ndimage.binary_fill_holes(B.any(1)); d = ndimage.distance_transform_edt(np.pad(F, 1))[1:-1, 1:-1]
    dmax = float(d.max()); dA = A * dmax
    top = np.where(B.any(1), H - 1 - np.argmax(B[:, ::-1, :], axis=1), -1)
    ring = F & (d <= S)
    if not ring.any() or dA <= S + 1: return dict(skipped="footprint too small", dmax=round(dmax, 1)), {}, None
    _, (ix, iz) = ndimage.distance_transform_edt(~ring, return_indices=True); hw = top[ix, iz]
    arena = F & (d >= dA); seat = F & (d > S) & (d < dA)
    t = np.full((W, D), -1); t[seat] = np.rint(1 + (hw[seat] - 3) * (dA - d[seat]) / (dA - S)).astype(int)
    t[arena] = 0; t = np.minimum(t, top); t[~(arena | seat)] = H
    ys = np.arange(H)[None, :, None]; B &= ~(ys > t[:, None, :])
    top2 = np.where(B.any(1), H - 1 - np.argmax(B[:, ::-1, :], axis=1), -1)
    stairs = {}
    for x, z in np.argwhere(seat):
        y = top2[x, z]
        if y < 1: continue
        nb = [(d[x + a, z + c], a, c) for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + a < W and 0 <= z + c < D]
        if not nb: continue
        _, a, c = max(nb)
        if top2[x + a, z + c] >= y: continue
        fac = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}[(a, c)]   # raised step away from the arena
        stairs[(int(x), int(y), int(z))] = fac
    iou = lambda a, b: float((a & b).sum() / max((a | b).sum(), 1))
    rep = dict(dmax=round(dmax, 1), dA=round(dA, 1), cols_arena=int(arena.sum()), cols_seat=int(seat.sum()), emptied=int(B0.sum() - B.sum()),
               stairs_marked=len(stairs), iou_front=round(iou(B0.any(2), B.any(2)), 3), iou_right=round(iou(B0.any(0), B.any(0)), 3), iou_top=round(iou(B0.any(1), B.any(1)), 3))
    return rep, stairs, arena

def install(mass18):
    B8, CTX, lib = mass18.B8, mass18.CTX, mass18.lib
    if getattr(B8, "_bowl31", False) or not on(): return
    B8._bowl31 = True; hs0 = B8.hollow_shell; tm0 = lib.to_model_json; sc0 = mass18.score; NAME = {}
    def score(name, *a, **k): NAME["s"] = name; return sc0(name, *a, **k)
    mass18.score = score
    def hollow_shell(B, shell=2):
        k31 = sys.modules.get("kind31")
        if k31 is None or k31.LAST.get("type") != "bowl": return hs0(B, shell)
        rep, st, ar = carve(B); CTX["bowl31"] = rep; CTX["bowl31_stairs"] = st; CTX["bowl31_arena"] = ar
        if "shape" in CTX:
            for p in [p for p in CTX["shape"] if not B[p]]: CTX["shape"].pop(p)
        print("BOWL31", rep, flush=True); return hs0(B, shell)
    def to_model_json(B, blk, ids, name):
        ar = CTX.pop("bowl31_arena", None)
        if ar is not None:                                            # amendment 1: the arena floor is the ground row, filled
            g = B[:, 0, :]; miss = ar & ~g; have = ar & g; src = blk[:, 0, :][have] if have.any() else blk[:, 0, :][g]
            if miss.any() and src.size:
                v, c = np.unique(src, return_counts=True); b0 = v[c.argmax()]
                B[:, 0, :] |= miss; blk[:, 0, :][miss] = b0
            CTX.setdefault("bowl31", {})["floor_added"] = int(miss.sum())
        d = tm0(B, blk, ids, name); st = CTX.pop("bowl31_stairs", None)
        if not st: return d
        import frame24, mat19
        from bloxy_pipeline import mc_render
        lo = (CTX.get("grow") or ([0, 0, 0], None))[0]; pal = d["palette"]; T = frame24.table()["info"]
        kinds_of = lambda fam: mat19.KIND.get(fam, "masonry"); pos = {(v["x"] + lo[0], v["y"] + lo[1], v["z"] + lo[2]): v for v in d["voxels"]}
        new = {}; n = dict(stairs=0, kept_full=0, gone=0)
        for p, fac in st.items():
            v = pos.get(p)
            if v is None or (p[0], p[1] + 1, p[2]) in pos: n["gone"] += 1; continue
            base = pal[v["b"]]["id"]
            if T.get(base, {}).get("shape") != "full_block": n["kept_full"] += 1; continue     # (data/blocks.json calls a cube "full_block")
            bid = frame24.variant(base, "stairs", kinds_of)
            if not bid: n["kept_full"] += 1; continue
            props = {"facing": fac, "half": "bottom", "shape": "straight"}; key = (bid, fac)
            if key not in new: new[key] = {"key": f"t{len(new)}", "id": bid, "props": props, "state": "minecraft:" + bid, "count": 0}
            pal[v["b"]]["count"] -= 1; new[key]["count"] += 1; v["b"] = new[key]["key"]; n["stairs"] += 1
        for q in new.values(): pal[q["key"]] = q
        d["palette"] = {k: q for k, q in pal.items() if q["count"] > 0}
        rep = CTX.setdefault("bowl31", {}); rep.update(n); print("BOWL31 stairs", n, flush=True)
        lp = f"{HERE}/cache/bowl31_log.json"; L = json.load(open(lp)) if os.path.exists(lp) else {}
        L[NAME.get("s", name)] = rep; json.dump(L, open(lp, "w"), indent=1)
        return mc_render.attach_bake(d)
    B8.hollow_shell = hollow_shell; lib.to_model_json = to_model_json
