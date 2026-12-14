"""round 31 E1 EAVE (switch N31_EAVE, default ON since 2026-12-14 by the owner; N31_EAVE=0 off): pitched roofs get 45-degree slopes laid as stairs and a one-block
eave overhang. Rules written 2026-12-14 BEFORE any build with them was looked at.

Why: roof22 / roof23 / mass18 build pitched roofs as a half-block height field (full blocks and slabs). A 45-degree slope
(rise one block per block) therefore reads as a staircase of full blocks, and every roof stops flush with its wall (round 23
NOTES: "optional items not done: eave overhang, stairs for 45-degree slopes").

Roof cells: cells owned (mass18 CTX["own"]) by a built part of type gable_roof, hip_roof or tier_roof (CTX["mass_report"]),
still in the build at export. Surface height of a column, in half blocks: S = 2y + 2 for its top cell at y when that cell is a
full block or a top slab, 2y + 1 for a bottom slab (CTX["sh"]); an empty column has S = 0. Directions: the 4 horizontal ones.
E1 45-degree stairs: a roof cell that is the top of its column and a full block becomes stairs (half=bottom, shape=straight,
   facing = the uphill direction -d, i.e. its raised step uphill) when exactly one neighbour column n = c + d has S(n) = S(c) - 2
   (one block lower), the opposite neighbour c - d is not lower than c, and neither side neighbour is exactly one block lower
   (a hip corner stays a full block). Side neighbours lower by more (a gable's edge) are allowed. A neighbour column's
   height counts its E2 eave (so the lowest row of a 45-degree slope, whose eave is one block lower, is stairs too; E2 is
   decided first). Every other pitch (slab
   steps, steps of 2+ blocks) is unchanged.
E2 eaves: a roof cell c that is the top of its column, with a full block or a slab directly under it (the roof sits on a wall
   there), whose neighbour column n = c + d holds no roof cell and is lower than S(c) - 2 (the roof's edge), and whose opposite
   neighbour c - d is a roof column at least as high as c (uphill), gets one block at e = c + d continuing the slope:
   p = min(S(c - d) - S(c), 2) half blocks (the local pitch, at most one block); p = 0 (flat): no eave.
   target surface S_e = S(c) - p; p = 2: stairs (half=bottom, facing -d) in row ceil(S_e / 2) - 1; p = 1: S_e even -> top slab in
   row S_e / 2 - 1, odd -> bottom slab in row (S_e - 1) / 2. Only when e and the cell under e are empty (it overhangs; a roof
   edge that already overhangs its wall has no wall under it and gets nothing, e.g. pagoda skirts). A hip corner (two eave
   directions d1, d2 at one cell) also gets the diagonal cell c + d1 + d2, same piece as its d1 eave.
   Block: the same texture as c (frame24.variant(c's block, "stairs" / "slab"), else nearest colour of the same material kind
   within frame24's DE1 / DE2); no variant -> no eave (counted). The model grows where an eave stands outside the grid
   (CTX["grow"] updated as relief19 does).
E3 order: decided at export on the grids the writer gets (outermost wrapper, after BOWL, before loose30); stairs and eaves are
   applied to the written model. Colours unchanged. Report CTX["eave31"]: stairs, kept_full, eaves by kind, no_variant, corners,
   grid growth; log v31/cache/eave31_log.json.
AMENDMENT 1 (2026-12-14, after a smoke build of the tavern, counts only, no render looked at): palette27 wraps frame24.variant
   so the nearest-colour fallback is refused when its base block is not in the build's palette; the tavern's roof is
   chiseled_red_sandstone (no stairs of its own texture), so 289 of 306 planned stairs stayed full although red_sandstone_stairs
   is the same family (red_sandstone) at dE 1.4. Block choice for E1 / E2 is now: frame24.variant as before; when it gives
   nothing, the nearest piece of the wanted shape whose data/blocks.json family is the roof block's own family, within
   frame24.DE1 (12). Still nothing -> full block / no eave (counted).
Proof plan: 20-build hash check (builds with no pitched roof byte-identical), before/after renders and close-ups of the tavern,
St James, cathedral, pagoda, castle, Santorini, onion church, UC, Robarts, Mississauga; owner judges by eye. Owner 2026-12-14: "keep it from now on" -> default ON."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
ROOFS = ("gable_roof", "hip_roof", "tier_roof")
DIRS = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}      # +x east, -x west, +z south, -z north


def on(): return os.environ.get("N31_EAVE", "1").strip().lower() not in ("", "0", "false", "off", "no")


def plan(B, sh, own, rep):
    """-> (stairs {cell: facing}, eaves {cell: (shape, props, source cell)}, counts)"""
    ks = [r["k"] for r in rep if r.get("status") == "built" and r.get("type") in ROOFS and "k" in r]
    W, H, D = B.shape; n = dict(stairs_planned=0, eaves_planned=0, corners=0, roofs=len(ks))
    if not ks: return {}, {}, n
    roof = B & np.isin(own, ks)
    has = B.any(1); top = np.where(has, H - 1 - np.argmax(B[:, ::-1, :], axis=1), -1)
    tsh = np.take_along_axis(sh, np.clip(top, 0, H - 1)[:, None, :], 1)[:, 0, :]
    S = np.where(has, 2 * top + np.where(tsh == 1, 1, 2), 0)
    rtop = has & np.take_along_axis(roof, np.clip(top, 0, H - 1)[:, None, :], 1)[:, 0, :]       # columns whose top cell is a roof cell
    def Sat(x, z): return int(S[x, z]) if 0 <= x < W and 0 <= z < D else 0
    def rat(x, z): return bool(rtop[x, z]) if 0 <= x < W and 0 <= z < D else False
    stairs, eaves = {}, {}
    def empty(p): return not (0 <= p[0] < W and 0 <= p[1] < H and 0 <= p[2] < D) or not B[p]
    cols = [(int(a), int(b)) for a, b in zip(*np.nonzero(rtop))]
    for x, z in cols:                                                                         # E2 first (E1 reads its eaves)
        y = int(top[x, z]); s = int(S[x, z])
        if y == 0 or not B[x, y - 1, z]: continue                                             # on a wall only
        eds = []
        for d in DIRS:
            nx, nz = x + d[0], z + d[1]; ux, uz = x - d[0], z - d[1]
            if rat(nx, nz) or Sat(nx, nz) >= s - 2: continue
            if not rat(ux, uz) or Sat(ux, uz) < s: continue
            p = min(Sat(ux, uz) - s, 2)
            if p <= 0: continue
            se = s - p
            if p == 2: cell, shape, props = (nx, (se + 1) // 2 - 1, nz), "stairs", {"facing": DIRS[(-d[0], -d[1])], "half": "bottom", "shape": "straight"}
            elif se % 2 == 0: cell, shape, props = (nx, se // 2 - 1, nz), "slab", {"type": "top"}
            else: cell, shape, props = (nx, (se - 1) // 2, nz), "slab", {"type": "bottom"}
            if cell[1] < 0 or not empty(cell) or not (cell[1] == 0 or empty((cell[0], cell[1] - 1, cell[2]))): continue
            eaves[cell] = (shape, props, (x, y, z)); eds.append((d, cell))
        if len(eds) == 2 and eds[0][0][0] != -eds[1][0][0]:
            (d1, c1), (d2, _) = eds; cc = (c1[0] + d2[0], c1[1], c1[2] + d2[1])
            if empty(cc) and (cc[1] == 0 or empty((cc[0], cc[1] - 1, cc[2]))): eaves.setdefault(cc, eaves[c1]); n["corners"] += 1
    es = {}
    for (ex, ey, ez), (shape, props, _) in eaves.items():
        es[(ex, ez)] = max(es.get((ex, ez), 0), 2 * ey + (1 if props.get("type") == "bottom" else 2))
    def Se(x, z): return max(Sat(x, z), es.get((x, z), 0))
    for x, z in cols:                                                                         # E1
        y = int(top[x, z]); s = int(S[x, z])
        if int(tsh[x, z]) != 0: continue
        down = [d for d in DIRS if Se(x + d[0], z + d[1]) == s - 2]
        if len(down) != 1: continue
        d = down[0]; side = [(d[1], d[0]), (-d[1], -d[0])]
        if Se(x - d[0], z - d[1]) >= s and not any(Se(x + a, z + c) == s - 2 for a, c in side):
            stairs[(x, y, z)] = DIRS[(-d[0], -d[1])]
    n.update(stairs_planned=len(stairs), eaves_planned=len(eaves)); return stairs, eaves, n


def install(mass18):
    lib, CTX = mass18.lib, mass18.CTX
    if getattr(mass18, "_eave31", False) or not on(): return
    mass18._eave31 = True
    tm0 = lib.to_model_json; sc0 = mass18.score; NAME = {}
    def score(name, *a, **k): NAME["s"] = name; return sc0(name, *a, **k)
    mass18.score = score
    def to_model_json(B, blk, ids, name):
        own, sh, rep = CTX.get("own"), CTX.get("sh"), CTX.get("mass_report") or []
        if own is None or own.shape != B.shape: return tm0(B, blk, ids, name)
        shx = sh if sh is not None and sh.shape == B.shape else np.zeros(B.shape, np.int8)
        stairs, eaves, n = plan(B, shx, own, rep)
        if os.environ.get("N31_EAVE_DEBUG"): np.savez_compressed(f"{HERE}/cache/eave31_dbg_{NAME.get('s', name)}.npz", B=B, sh=shx, own=own, ks=np.array([r["k"] for r in rep if r.get("status") == "built" and r.get("type") in ROOFS]))
        d = tm0(B, blk, ids, name)
        if not stairs and not eaves: return d
        if E not in sys.path: sys.path.insert(0, E)
        sys.path.insert(0, f"{E}/v24"); sys.path.insert(0, f"{E}/v19")
        import frame24, mat19
        from bloxy_pipeline import mc_render
        g = CTX.get("grow"); lo = list(g[0]) if g else [0, 0, 0]
        pal = d["palette"]; T = frame24.table()["info"]; kinds_of = lambda fam: mat19.KIND.get(fam, "masonry")
        pos = {(v["x"] + lo[0], v["y"] + lo[1], v["z"] + lo[2]): v for v in d["voxels"]}
        new = {}; n.update(stairs=0, kept_full=0, eaves_stairs=0, eaves_slab=0, no_variant=0, grew=False)
        def piece(bid, props):
            key = (bid, tuple(sorted(props.items())))
            if key not in new: new[key] = {"key": f"e{len(new)}", "id": bid, "props": dict(props), "state": "minecraft:" + bid, "count": 0}
            new[key]["count"] += 1; return new[key]["key"]
        src_id = {p: pal[pos[p]["b"]]["id"] for p in set(stairs) | {v[2] for v in eaves.values()} if p in pos}
        def pick(base, shape):
            r = frame24.variant(base, shape, kinds_of)
            if r or base not in T: return r
            lab = np.array(T[base]["overall"]["lab"], float); fam = T[base].get("family")
            c = [(float(np.linalg.norm(l - lab)), i) for i, l, f in frame24.table()["shape"].get(shape, []) if fam and f == fam]
            c = [q for q in c if q[0] <= frame24.DE1]
            return min(c)[1] if c else None
        for p, fac in stairs.items():                                                         # E1
            v = pos.get(p)
            why = "gone" if v is None else "covered" if (p[0], p[1] + 1, p[2]) in pos else None if T.get(src_id.get(p), {}).get("shape") == "full_block" else "shape:" + str(T.get(src_id.get(p), {}).get("shape"))
            if why: n["kept_full"] += 1; n.setdefault("why", {}); n["why"][why] = n["why"].get(why, 0) + 1; continue
            bid = pick(src_id[p], "stairs")
            if not bid: n["kept_full"] += 1; n.setdefault("why", {}); w_ = "no stairs:" + src_id[p]; n["why"][w_] = n["why"].get(w_, 0) + 1; continue
            pal[v["b"]]["count"] -= 1; v["b"] = piece(bid, {"facing": fac, "half": "bottom", "shape": "straight"}); n["stairs"] += 1
        add = []
        for p, (shape, props, c) in eaves.items():                                            # E2
            if p in pos or c not in src_id: continue
            bid = pick(src_id[c], shape)
            if not bid: n["no_variant"] += 1; continue
            add.append((p, piece(bid, props))); n["eaves_stairs" if shape == "stairs" else "eaves_slab"] += 1
        for q in new.values(): pal[q["key"]] = q
        if add:
            Wd, Hd, Dd = d["size"]; jl = [min(0, min(p[a] - lo[a] for p, _ in add)) for a in range(3)]
            jh = [max(s - 1, max(p[a] - lo[a] for p, _ in add)) for a, s in enumerate((Wd, Hd, Dd))]
            for p, k in add: d["voxels"].append({"x": p[0] - lo[0], "y": p[1] - lo[1], "z": p[2] - lo[2], "b": k})
            if any(jl) or [jh[a] + 1 for a in range(3)] != [Wd, Hd, Dd]:
                for v in d["voxels"]: v["x"] -= jl[0]; v["y"] -= jl[1]; v["z"] -= jl[2]
                d["size"] = [jh[a] - jl[a] + 1 for a in range(3)]; n["grew"] = True
                CTX["grow"] = ([lo[a] + jl[a] for a in range(3)], tuple(B.shape))
        d["palette"] = {k: q for k, q in pal.items() if q["count"] > 0}
        CTX["eave31"] = n; print("EAVE31", n, flush=True)
        os.makedirs(f"{HERE}/cache", exist_ok=True); lp = f"{HERE}/cache/eave31_log.json"; L = json.load(open(lp)) if os.path.exists(lp) else {}
        L[NAME.get("s", name)] = n; json.dump(L, open(lp, "w"), indent=1)
        return mc_render.attach_bake(d)
    lib.to_model_json = to_model_json
