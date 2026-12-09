"""round 20: RELIEF. Listed features get depth instead of being painted flat on the wall.

  recessed (windows, doors, openings; `relief: recessed` in the list): the wall block the feature was painted on is taken
      out and the feature sits one block in. A window is a glass pane there (glass only in windows), tinted like the drawn
      glazing; a door or opening is the drawn colour. A cell is cut only where the block behind it is solid and no outline
      of the build changes; a feature is cut when at least RECESS_SHARE of its cells can be, else it stays flat (reported).
  proud (bands, beams, timber framing, trims; `relief: proud` in the list; CFG["proud"]): one more block is set ON the wall
      in front of every cell the feature was painted on. Large builds (longest side above THIN_MAX blocks): a full block of
      the feature's block. Small builds: a thin block lying against the wall (an open trapdoor of the nearest colour, within
      THIN_DE of the drawn colour), else a full block. Where two faces' proud cells meet at a corner the corner cell is
      filled, so framing runs round the building. These cells lie outside the built grid (CTX["add"]); the export grows
      the model by a block where needed.

The cut happens in v17 place() (hook `recess`), after the features are painted and before the interior is hollowed.
Blocks that are not full cubes (panes, later trapdoors) cannot live in the block table of the colour stage, so they are
carried per cell in CTX["shape"] and written into model.json by the export wrapper below."""
import numpy as np
from skimage import color as skc
RECESS_SHARE = 0.8; GLASS_CHROMA = 35.0
NO_RELIEF = ("sign", "light", "marking", "eye", "nose", "mouth", "wheel")          # painted only, whatever the list says
STEP = {"front": (0, 0, -1), "back": (0, 0, 1), "right": (-1, 0, 0), "left": (1, 0, 0)}      # one block INTO the wall, per view
# glass panes a window may take, with the colour the glass reads as (Minecraft dye colours; clear glass = pale blue-white)
PANES = {"glass_pane": "#d8eef2", "white_stained_glass_pane": "#f9fffe", "light_gray_stained_glass_pane": "#9d9d97", "gray_stained_glass_pane": "#474f52",
         "black_stained_glass_pane": "#1d1d21", "light_blue_stained_glass_pane": "#3ab3da", "cyan_stained_glass_pane": "#169c9c", "blue_stained_glass_pane": "#3c44aa",
         "brown_stained_glass_pane": "#835432"}
_lab = lambda h: skc.rgb2lab(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)[None, None] / 255)[0, 0]
_PL = {k: _lab(v) for k, v in PANES.items()}
def pane_for(lab): return min(_PL, key=lambda k: float(np.linalg.norm((_PL[k] - lab) * np.array([1, 2, 2]))))        # hue first: grey glass stays grey

def recess(B, blk, own, jobs, feats, CTX):
    """called from v17 place() with its own arrays -> sets j["recessed"] per job, fills CTX["shape"] for panes"""
    shape = CTX.setdefault("shape", {}); W, H, D = B.shape; inside = lambda q: 0 <= q[0] < W and 0 <= q[1] < H and 0 <= q[2] < D
    for j in jobs:
        f = feats[j["i"]]; j["recessed"] = 0
        if j["skip"] or f["relief"] != "recessed" or f["kind"] in NO_RELIEF: continue
        dx = STEP[j["view"]]; cand = [tuple(int(a) for a in p) for p in np.argwhere(own == j["k"])]
        go = [(p, (p[0] + dx[0], p[1] + dx[1], p[2] + dx[2])) for p in cand]; go = [(p, q) for p, q in go if inside(q) and B[q] and own[q] < 0]
        if not go: continue
        B2 = B.copy()
        for p, _ in go: B2[p] = False
        go = [(p, q) for p, q in go if B2[p[0], p[1], :].any() and B2[:, p[1], p[2]].any() and B2[p[0], :, p[2]].any()]     # no outline changes
        if len(go) < RECESS_SHARE * len(cand): continue
        glassy = float(np.hypot(j["col"][1], j["col"][2])) <= GLASS_CHROMA      # round 21: a strongly coloured "window" is a shutter or a painted panel: it keeps its own block in the recess
        pane = pane_for(j["col"]) if f["kind"] == "window" and glassy else None; ax = "x" if j["view"] in ("front", "back") else "z"
        for p, q in go:
            B[p] = False; own[p] = -1; blk[q] = j["bi"]; own[q] = j["k"]; j["recessed"] += 1
            if pane: shape[q] = (pane, ax)
        if pane: j["block"] = pane

THIN_MAX = 60; THIN_DE = 25.0
FACING = {"front": "south", "back": "north", "right": "east", "left": "west"}     # an open trapdoor's panel lies against the side opposite to `facing`
_TD = {}
_TF = {}
def trapdoors():
    if not _TD:
        import json, os
        E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for b in json.load(open(f"{E}/data/blocks.json"))["blocks"]:
            if b["shape"] == "trapdoor" and not b["id"].startswith("waxed_"): _TD[b["id"]] = np.array(b["overall"]["lab"], float); _TF[b["id"]] = b.get("family")
    return _TD
def proud(B, blk, own, jobs, feats, ids, CTX):
    """called from v17 place() after recess -> sets j["proud"] per job, fills CTX["add"] {cell: (block id, props)}"""
    import mat19
    add = CTX.setdefault("add", {}); W, H, D = B.shape; thin = max(W, D) <= THIN_MAX; td = trapdoors(); ks = mat19.kinds(CTX)
    td = {k: v for k, v in td.items() if ks is not None and mat19.KIND.get(_TF.get(k), "masonry") in ks}      # a thin panel only of a kind of material the list names (no wooden trim on a stone castle or a plastered chapel); no material list, no thin panels
    thin = thin and bool(td); solid = lambda q: 0 <= q[0] < W and 0 <= q[1] < H and 0 <= q[2] < D and B[q]
    for j in jobs:
        f = feats[j["i"]]; j["proud"] = 0
        if j["skip"] or f["relief"] != "proud" or f["kind"] in NO_RELIEF: continue
        dx = STEP[j["view"]]; kind = None
        if thin:
            t = min(td, key=lambda k: float(np.linalg.norm(td[k] - j["col"])))
            if np.linalg.norm(td[t] - j["col"]) <= THIN_DE: kind = (t, {"facing": FACING[j["view"]], "open": "true", "half": "bottom"})
        if kind is None: kind = (ids[j["bi"]], {})
        for p in np.argwhere(own == j["k"]):
            o = (int(p[0]) - dx[0], int(p[1]) - dx[1], int(p[2]) - dx[2])
            if solid(o) or o in add or o[1] < 0 or o[1] >= H: continue
            add[o] = kind; j["proud"] += 1
        if j["proud"]: j["proud_block"] = kind[0]
    for o in list(add):                                          # corners: an empty cell between two proud cells of perpendicular faces
        for a in (-1, 1):
            for c in (-1, 1):
                q = (o[0] + a, o[1], o[2] + c); n1, n2 = (o[0] + a, o[1], o[2]), (o[0], o[1], o[2] + c)
                if q in add or solid(q) or solid(n1) or solid(n2): continue
                if (q[0], q[1], q[2] - c) in add or (q[0] - a, q[1], q[2]) in add:
                    k2 = add.get((q[0], q[1], q[2] - c)) or add.get((q[0] - a, q[1], q[2]))
                    if (q[0], q[1], q[2] - c) in add and (q[0] - a, q[1], q[2]) in add and not k2[1]: add[q] = k2      # full blocks only: a thin panel has no corner piece

def install(mass18):
    """export: cells in CTX["shape"] are written as their own block (a pane joined to its neighbours along the wall)"""
    lib = mass18.lib; CTX = mass18.CTX; prev = lib.to_model_json
    def to_model_json(B, blk, ids, name):
        d = prev(B, blk, ids, name); shape = {p: v for p, v in (CTX.get("shape") or {}).items() if B[p]}; add = CTX.get("add") or {}
        cell = {p: v for p, v in (CTX.get("cell") or {}).items() if B[p] and p not in shape}      # round 21: spire cells (wall / fence / bars posts)
        CTX["grow"] = None
        if not shape and not add and not cell: return d
        from bloxy_pipeline import mc_render
        pal = d["palette"]; new = {}; W, H, D = B.shape
        if add:                                                  # proud blocks stand outside the built grid: grow the model where needed
            lo = [min(0, min(o[a] for o in add)) for a in range(3)]; hi = [max(n - 1, max(o[a] for o in add)) for a, n in enumerate((W, H, D))]; d["size"] = [hi[a] - lo[a] + 1 for a in range(3)]
            for o, (bid, props) in add.items():
                key = (bid, tuple(sorted(props.items())))
                if key not in new: new[key] = {"key": f"s{len(new)}", "id": bid, "props": dict(props), "state": "minecraft:" + bid, "count": 0}
                new[key]["count"] += 1; d["voxels"].append({"x": o[0], "y": o[1], "z": o[2], "b": new[key]["key"]})
            CTX["grow"] = (lo, (W, H, D))
        else: lo = [0, 0, 0]
        for v in d["voxels"]:
            p = (v["x"], v["y"], v["z"])
            if v["b"] in new or (p not in shape and p not in cell): continue
            if p in cell: bid, props = cell[p]
            else:
                bid, ax = shape[p]; nb = [("west", (-1, 0, 0)), ("east", (1, 0, 0))] if ax == "x" else [("north", (0, 0, -1)), ("south", (0, 0, 1))]
                props = {s: "true" for s, (a, b, c) in nb if 0 <= p[0] + a < W and 0 <= p[2] + c < D and B[p[0] + a, p[1], p[2] + c]}
                if len(props) < 2: bid, props = bid[:-5], {}             # round 21 (Utkarsh): a pane only between two blocks; a pane with an open side is a full glass block
            key = (bid, tuple(sorted(props.items())))
            if key not in new: new[key] = {"key": f"s{len(new)}", "id": bid, "props": props, "state": "minecraft:" + bid, "count": 0}
            pal[v["b"]]["count"] -= 1; new[key]["count"] += 1; v["b"] = new[key]["key"]
        for q in new.values(): pal[q["key"]] = q
        for v in d["voxels"]: v["x"] -= lo[0]; v["y"] -= lo[1]; v["z"] -= lo[2]
        d["palette"] = {k: q for k, q in pal.items() if q["count"] > 0}
        return mc_render.attach_bake(d)
    lib.to_model_json = to_model_json
    res0 = mass18.residue
    def residue(d, occ):
        """the residue measure reads the model back on the built grid: popped-out cells outside it are left out"""
        g = CTX.get("grow")
        if g:
            lo, (W, H, D) = g; occ = occ[-lo[0]:-lo[0] + W, -lo[1]:-lo[1] + H, -lo[2]:-lo[2] + D]
            vox = [dict(v, x=v["x"] + lo[0], y=v["y"] + lo[1], z=v["z"] + lo[2]) for v in d["voxels"]]
            d = dict(d, voxels=[v for v in vox if 0 <= v["x"] < W and 0 <= v["y"] < H and 0 <= v["z"] < D])
        return res0(d, occ)
    mass18.residue = residue
