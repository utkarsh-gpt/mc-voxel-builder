"""round 24 job 2: framing with slabs, stairs, walls and fences (switch N24_FRAME, DEFAULT ON since round 30 (owner 2026-12-12), N24_FRAME=0 off; N24_FRAME_RULES = a comma
list of rule names to switch on, default all). Replaces the SHAPE choice of relief19.proud only; which features are proud,
where their cells go (one block out from the wall, in front of each painted cell) and the colour block stay as in round 20.
Rules fixed before any frame24 build was scored.

Job -> rule (first match; words are matched as WHOLE words of the listed feature's name, lower case, a plural s/es allowed
(fix 18:24, before any per-rule score: substring matching made "bamboo leaves" a cornice via "eave"); sizes are the DRAWN size in blocks:
the feature's box in the panel (percent of the object) x the model's extent on that axis):
  sill     "sill"                                    -> slab type=bottom
  lintel   "lintel", "hood", "canopy", "head"        -> slab type=top; the two end cells of each row: stairs half=top
  cornice  "cornice", "course", "coping", "frieze", "corbel", "eave", "rim"
           drawn height < 0.75 -> slab type=top; 0.75-1.5 -> stairs half=top facing the wall (a lip); > 1.5 -> as today
  buttress "buttress" and drawn >= 1 wide, >= 4 high -> full blocks; the top cell of every column and every 8th cell below
           it: stairs half=bottom facing the wall (the sloped cap / set-offs)
  parapet  "parapet", "railing", "rail", "balustrade", "balcony"  -> wall (masonry, `up` and sides from neighbours) or fence
           (wood), glass blocks stay as today
  column   "column", "post", "pillar", "mullion", "pilaster" and drawn >= 3 high, <= 1.5 wide ->
           width < 0.375 fence, < 0.75 wall, else as today (spire21's ladder)
  steps    "steps", "stairs", "stair"                -> stairs half=bottom facing the wall; the t-th row from the top of the
           feature (t = 0..3) sits t+1 blocks out with full blocks under the treads above it; rows below t = 3: as today
  anything else, or a rule switched off: as today (relief19: full block, or a trapdoor on builds <= 60 blocks).
Facing the wall = the side the wall is on: front view north, back south, right west, left east (mc_render: the raised
step of stairs is on the `facing` side; half=top is the corbel shape).
Block: the colour stage's block for the feature (the same as today). Its variant of the wanted shape = the block of that
shape with the SAME textures (top/side/bottom) in data/blocks.json; else the nearest-colour block of that shape of the same
material kind (mat19.KIND) within dE 12, else within dE 25; else the next thicker shape (fence -> wall -> slab/stairs ->
full block), so an outline never thins because of a missing block. Waxed blocks are never picked.
Walls / fences connect to a neighbouring wall/fence/pane cell or a solid block on the same row (wall "low", fence "true");
a wall gets `up=true` unless it runs straight through (exactly two opposite connections).
F2 (added 19:14 after the per-rule runs, a general rule, recorded as such; switch N24_F2, DEFAULT ON since round 30 with FRAME, N24_F2=0 off): where today's path put a
TRAPDOOR (small builds), the wanted shape is taken from the trapdoor's own material (same wood type / family and id stem,
e.g. spruce_trapdoor -> spruce_fence / spruce_slab / spruce_stairs); if that material has no such shape the trapdoor
stays. Reason: on the tavern the colour stage's full block for a brown rail was deepslate tile, so rails and posts turned
grey where today's trapdoors were brown. Full-block cells (large builds) are unchanged by F2.
The report CTX["frame24"] counts cells per rule and shape, and fallbacks."""
import os, json
import numpy as np
RULES = ("sill", "lintel", "cornice", "buttress", "parapet", "column", "steps")
WORDS = {"sill": ("sill",), "lintel": ("lintel", "hood", "canopy", "head"), "cornice": ("cornice", "course", "coping", "frieze", "corbel", "eave", "rim"),
         "buttress": ("buttress",), "parapet": ("parapet", "railing", "rail", "balustrade", "balcony"), "column": ("column", "post", "pillar", "mullion", "pilaster"),
         "steps": ("steps", "stairs", "stair")}
WALLSIDE = {"front": "north", "back": "south", "right": "west", "left": "east"}
THICKER = {"fence": "wall", "wall": "full", "slab": "full", "stairs": "full"}
DE1, DE2 = 12.0, 25.0
_T = {}
def table():
    if not _T:
        E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        B = json.load(open(f"{E}/data/blocks.json"))["blocks"]
        tk = lambda b: tuple(sorted((k, (v[0] if isinstance(v, list) else v).replace("minecraft:", "")) for k, v in b["textures"].items() if k in ("top", "side", "bottom")))
        _T["by"] = {}; _T["info"] = {}; _T["shape"] = {}
        for b in B:
            if b["id"].startswith("waxed_"): continue
            _T["info"][b["id"]] = b; _T["by"].setdefault(tk(b), {}).setdefault(b["shape"], b["id"])
            _T["shape"].setdefault(b["shape"], []).append((b["id"], np.array(b["overall"]["lab"], float), b.get("family")))
        _T["tk"] = tk
    return _T
def variant(base, shape, kinds_of):
    """block id of `shape` for the full block `base`, or None"""
    T = table(); b = T["info"].get(base)
    if b is None: return None
    if b["shape"] == shape: return base
    same = T["by"].get(T["tk"](b), {}).get(shape)
    if same: return same
    lab = np.array(b["overall"]["lab"], float); k = kinds_of(b.get("family"))
    c = [(float(np.linalg.norm(l - lab)), i) for i, l, f in T["shape"].get(shape, []) if kinds_of(f) == k]
    for lim in (DE1, DE2):
        ok = [q for q in c if q[0] <= lim]
        if ok: return min(ok)[1]
    return None
def rule_of(f, h, w, on):
    import re
    toks = re.findall(r"[a-z]+", (f.get("name") or "").lower()); has = lambda x: any(t in (x, x + "s", x + "es") for t in toks)
    for r in RULES:
        if r in on and any(has(x) for x in WORDS[r]):
            if r == "buttress" and not (w >= 1 and h >= 4): continue
            if r == "column" and not (h >= 3 and w <= 1.5): continue
            return r
    return None
def proud(B, blk, own, jobs, feats, ids, CTX, _old=None):
    import relief19, mat19
    _old(B, blk, own, jobs, feats, ids, CTX)                              # today's placement and shapes first
    add = CTX.get("add") or {}; W, H, D = B.shape; on = [r for r in (os.environ.get("N24_FRAME_RULES") or ",".join(RULES)).split(",") if r]
    kinds_of = lambda fam: mat19.KIND.get(fam, "masonry"); rep = CTX.setdefault("frame24", {"cells": {}, "fallback": {}, "jobs": []})
    solid = lambda q: 0 <= q[0] < W and 0 <= q[1] < H and 0 <= q[2] < D and B[q]
    for j in jobs:
        f = feats[j["i"]]
        if j["skip"] or f["relief"] != "proud" or f["kind"] in relief19.NO_RELIEF or not j.get("proud"): continue
        v = j["view"]; dx = relief19.STEP[v]; ext = W if v in ("front", "back") else D; bx = f["box"]
        h = (bx[3] - bx[1]) / 100 * H; w = (bx[2] - bx[0]) / 100 * ext
        r = rule_of(f, h, w, on)
        if r is None: continue
        cells = [tuple(int(a) for a in p) for p in np.argwhere(own == j["k"])]
        outc = [(p, (p[0] - dx[0], p[1] - dx[1], p[2] - dx[2])) for p in cells]; outc = [(p, o) for p, o in outc if o in add]
        if not outc: continue
        base = ids[j["bi"]]; fac = WALLSIDE[v]; u = 0 if v in ("front", "back") else 2
        def put(o, shape, props):
            s = shape; old = add.get(o)
            if os.environ.get("N24_F2", "1").strip().lower() not in ("", "0", "false", "off", "no") and old and table()["info"].get(old[0], {}).get("shape") == "trapdoor":
                stem = old[0][: -len("_trapdoor")]; T = table()["info"]
                cand = [i for i in (f"{stem}_{shape}", f"{stem}_{'slab' if shape == 'slab' else shape}") if i in T and T[i]["shape"] == shape]
                if not cand and shape in ("wall", "fence"):
                    cand = [f"{stem}_{q}" for q in ("fence", "wall") if f"{stem}_{q}" in T]
                if cand:
                    bid = cand[0]; sh = T[bid]["shape"]; add[o] = (bid, props.get(sh, {})); rep["cells"][f"{r}:{sh}"] = rep["cells"].get(f"{r}:{sh}", 0) + 1
                else: rep["fallback"][f"{r}:keep_trapdoor"] = rep["fallback"].get(f"{r}:keep_trapdoor", 0) + 1
                return
            while s != "full":
                bid = variant(base, s, kinds_of)
                if bid: add[o] = (bid, props.get(s, {})); rep["cells"][f"{r}:{s}"] = rep["cells"].get(f"{r}:{s}", 0) + 1; return
                rep["fallback"][f"{r}:{s}"] = rep["fallback"].get(f"{r}:{s}", 0) + 1; s = THICKER[s]
            add[o] = (base, {}); rep["cells"][f"{r}:full"] = rep["cells"].get(f"{r}:full", 0) + 1
        st = lambda half: {"facing": fac, "half": half, "shape": "straight"}
        P = {"slab_b": {"slab": {"type": "bottom"}}, "slab_t": {"slab": {"type": "top"}}, "st_t": {"stairs": st("top")}, "st_b": {"stairs": st("bottom")}}
        if r == "sill":
            for p, o in outc: put(o, "slab", P["slab_b"])
        elif r == "lintel":
            rows = {}
            for p, o in outc: rows.setdefault(o[1], []).append(o)
            for y, os_ in rows.items():
                us = sorted(q[u] for q in os_); ends = {us[0], us[-1]} if len(us) > 2 else set()
                for o in os_: put(o, "stairs", P["st_t"]) if o[u] in ends else put(o, "slab", P["slab_t"])
        elif r == "cornice":
            if h < 0.75:
                for p, o in outc: put(o, "slab", P["slab_t"])
            elif h <= 1.5:
                for p, o in outc: put(o, "stairs", P["st_t"])
        elif r == "buttress":
            cols = {}
            for p, o in outc: cols.setdefault((o[0], o[2]), []).append(o[1])
            for (x, z), ys in cols.items():
                top = max(ys)
                for y in ys:
                    if (top - y) % 8 == 0: put((x, y, z), "stairs", P["st_b"])
                    else: add[(x, y, z)] = (base, {}); rep["cells"]["buttress:full"] = rep["cells"].get("buttress:full", 0) + 1
        elif r == "parapet":
            for p, o in outc:
                if "glass" in add[o][0] or "pane" in add[o][0]: continue
                put(o, "fence" if kinds_of(table()["info"].get(base, {}).get("family")) == "wood" else "wall", {"wall": {"up": "true"}, "fence": {}})
        elif r == "column":
            s = "fence" if w < 0.375 else ("wall" if w < 0.75 else None)
            if s:
                for p, o in outc: put(o, s, {"wall": {"up": "true"}, "fence": {}})
        elif r == "steps":
            ys = sorted({o[1] for p, o in outc}, reverse=True)
            for p, o in outc:
                t = ys.index(o[1])
                if t > 3: continue
                for k in range(t + 1):
                    q = (o[0] - dx[0] * k, o[1], o[2] - dx[2] * k)
                    if solid(q): break
                    if k < t: add[q] = (base, {}); rep["cells"]["steps:full"] = rep["cells"].get("steps:full", 0) + 1
                    else: put(q, "stairs", P["st_b"])
        rep["jobs"].append(dict(name=f["name"], view=v, rule=r, h=round(h, 2), w=round(w, 2), cells=len(outc)))
    connect(add, solid)
def connect(add, solid):
    T = table()
    shp = lambda bid: T["info"].get(bid, {}).get("shape")
    for o, (bid, props) in list(add.items()):
        s = shp(bid)
        if s not in ("wall", "fence"): continue
        pr = {}
        for side, (a, c) in (("north", (0, -1)), ("south", (0, 1)), ("west", (-1, 0)), ("east", (1, 0))):
            q = (o[0] + a, o[1], o[2] + c); nb = add.get(q)
            if (nb and shp(nb[0]) in ("wall", "fence", "pane", "bars")) or solid(q): pr[side] = "low" if s == "wall" else "true"
        if s == "wall":
            straight = set(pr) in ({"north", "south"}, {"east", "west"})
            pr["up"] = "false" if straight else "true"
        add[o] = (bid, pr)
def install(mass18):
    import relief19
    if getattr(relief19, "_frame24", False): return
    old = relief19.proud
    relief19.proud = lambda *a: proud(*a, _old=old); relief19._frame24 = True
    sc = mass18.score; LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frame24_log.json")
    def score(name, *a, **k):
        r = sc(name, *a, **k); L = json.load(open(LOG)) if os.path.exists(LOG) else {}
        L[name] = mass18.CTX.get("frame24") or {"cells": {}, "fallback": {}, "jobs": []}; json.dump(L, open(LOG, "w"), indent=1); return r
    mass18.score = score
