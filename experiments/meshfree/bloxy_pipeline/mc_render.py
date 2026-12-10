"""Minecraft-block model helpers: block geometry (boxes per blockstate), viewer bake data and .schem / .litematic export.

Mojang-free: no vanilla texture PNG is read at runtime. `attach_bake` fills each palette entry's 4x4 per-face colour grid
from, in order,
  1. an optional bake table (settings.bake_table_path: {block_id: {"top"|"side"|"bottom"|"side_upper": [16 hex or null]}},
     e.g. generated from an openly licensed resource pack with scripts/build_bake_table.py), else
  2. flat per-face colours from data/blocks.json (derived colour statistics), so the viewer never draws grey blocks.
Model JSON (mc_blocks): {"size":[W,H,D], "palette":{"b0":{"id":"stone_bricks","props":{...},"state":"minecraft:..."}}, "voxels":[{"x","y","z","b"}]}"""
import json, os, threading
import numpy as np
from .config import DATA_DIR
from .context import current

_LOCK = threading.Lock()
_BLOCKS: dict = {}      # {id: block}
_BAKES: dict = {}       # bake table path -> table


def blocks():
    if not _BLOCKS:
        with _LOCK:
            if not _BLOCKS:
                _BLOCKS.update({b["id"]: b for b in json.load(open(os.path.join(DATA_DIR, "blocks.json")))["blocks"]})
    return _BLOCKS


def bake_table():
    try:
        path = current().settings.bake_table_path
    except Exception:
        path = None
    if not path:
        return None
    if path not in _BAKES:
        with _LOCK:
            if path not in _BAKES:
                _BAKES[path] = json.load(open(path))
    return _BAKES[path]


def _flat_cells(bid, face, F=4):
    """F*F copies of the face's measured colour (blocks.json), None where the face is mostly see-through"""
    b = blocks().get(bid)
    if b is None:
        return [None] * (F * F)
    faces = b.get("faces") or {}
    f = faces.get(face) or faces.get("side") or b.get("overall") or {}
    hx = (f.get("hex") or (b.get("overall") or {}).get("hex") or "#808080").lower()
    cover = f.get("alpha_coverage")
    if cover is not None and float(cover) <= 0.3:
        return [None] * (F * F)
    return [hx] * (F * F)


def face_bake(bid, face, props=None, F=4):
    """F*F hex grid (row-major, row 0 = texture top) for one face of a block"""
    if props and props.get("half") == "upper" and face == "side":
        b = blocks().get(bid) or {}
        if "side_upper" in (b.get("faces") or {}) or "side_upper" in ((bake_table() or {}).get(bid) or {}):
            face = "side_upper"
    tbl = bake_table()
    if tbl and bid in tbl and face in tbl[bid] and len(tbl[bid][face]) == F * F:
        return list(tbl[bid][face])
    return _flat_cells(bid, face, F)


def boxes(bid, props):
    """Block-space boxes [(x0,y0,z0,x1,y1,z1)] in 0..1 for a blockstate."""
    shape = blocks()[bid]["shape"]; t = 3/16
    if shape == "slab":
        ty = props.get("type", "bottom")
        return [(0, 0, 0, 1, .5, 1)] if ty == "bottom" else [(0, .5, 0, 1, 1, 1)] if ty == "top" else [(0, 0, 0, 1, 1, 1)]
    if shape == "trapdoor":
        if props.get("open") == "true":   # panel against the side opposite to 'facing'
            f = props.get("facing", "north")
            return [{"north": (0, 0, 1-t, 1, 1, 1), "south": (0, 0, 0, 1, 1, t), "west": (1-t, 0, 0, 1, 1, 1), "east": (0, 0, 0, t, 1, 1)}[f]]
        return [(0, 0, 0, 1, t, 1)] if props.get("half", "bottom") == "bottom" else [(0, 1-t, 0, 1, 1, 1)]
    if shape == "door":   # 3/16 leaf against the side opposite to 'facing' when closed; open swings it to the hinge side
        f = props.get("facing", "north")
        if props.get("open") == "true":
            cw = {"north": "east", "east": "south", "south": "west", "west": "north"}; ccw = {v: k for k, v in cw.items()}
            f = (cw if props.get("hinge", "left") == "right" else ccw)[f]
        return [{"north": (0, 0, 1-t, 1, 1, 1), "south": (0, 0, 0, 1, 1, t), "west": (1-t, 0, 0, 1, 1, 1), "east": (0, 0, 0, t, 1, 1)}[f]]
    if shape == "shelf":  # 26.3 shelf: back board (3/16) against the side opposite to 'facing' + top/bottom lips (2/16 deep, 4/16 tall)
        f = props.get("facing", "north"); p = 1/16
        rot = {"north": lambda x0, z0, x1, z1: (x0, z0, x1, z1), "south": lambda x0, z0, x1, z1: (1-x1, 1-z1, 1-x0, 1-z0),
               "east": lambda x0, z0, x1, z1: (1-z1, x0, 1-z0, x1), "west": lambda x0, z0, x1, z1: (z0, 1-x1, z1, 1-x0)}[f]
        out = []
        for (x0, y0, z0, x1, y1, z1) in ((0, 0, 13*p, 1, 1, 1), (0, 0, 11*p, 1, 4*p, 13*p), (0, 12*p, 11*p, 1, 1, 13*p)):
            a, b_, c, d_ = rot(x0, z0, x1, z1); out.append((a, y0, b_, c, y1, d_))
        return out
    if shape == "stairs": return stair_boxes(props)
    if shape in ("wall", "pane", "bars", "fence"): return connect_boxes(shape, props)
    return [(0, 0, 0, 1, 1, 1)]
SIDES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
def connect_boxes(shape, props):
    """Connecting blocks: centre post + an arm toward every connected side (wall: low/tall arms; pane/bars/fence: true)."""
    p = 1/16
    post, arm_w, arms_y = {"wall": ((4*p, 12*p), (5*p, 11*p), [(0, 14*p)]), "pane": ((7*p, 9*p), (7*p, 9*p), [(0, 1)]),
                           "bars": ((7*p, 9*p), (7*p, 9*p), [(0, 1)]), "fence": ((6*p, 10*p), (7*p, 9*p), [(6*p, 9*p), (12*p, 15*p)])}[shape]
    out = []
    if shape != "wall" or props.get("up", "true") == "true": out.append((post[0], 0, post[0], post[1], 1, post[1]))
    else:                                                   # round 24: a wall without its post still runs through the centre
        ns = any(props.get(q, "none") not in ("none", "false") for q in ("north", "south")); ew = any(props.get(q, "none") not in ("none", "false") for q in ("east", "west"))
        if ew: out.append((post[0], 0, arm_w[0], post[1], 14*p, arm_w[1]))
        if ns: out.append((arm_w[0], 0, post[0], arm_w[1], 14*p, post[1]))
    for side, (dx, dz) in SIDES.items():
        v = props.get(side, "false")
        if v in ("false", "none"): continue
        ys = [(0, 1)] if (shape == "wall" and v == "tall") else arms_y
        for y0, y1 in ys:
            if dx: x0, x1 = (post[1], 1) if dx > 0 else (0, post[0]); out.append((x0, y0, arm_w[0], x1, y1, arm_w[1]))
            else: z0, z1 = (post[1], 1) if dz > 0 else (0, post[0]); out.append((arm_w[0], y0, z0, arm_w[1], y1, z1))
    return out or [(post[0], 0, post[0], post[1], 1, post[1])]
def stair_boxes(props):
    """Minecraft stairs: half-block base + the step on the 'facing' side; outer = one quarter step at facing+left/right corner,
    inner = facing half + the left/right half. half=top mirrors vertically."""
    f = props.get("facing", "north"); sh = props.get("shape", "straight"); top = props.get("half", "bottom") == "top"
    cw = {"north": "east", "east": "south", "south": "west", "west": "north"}; ccw = {v: k for k, v in cw.items()}
    half = {"north": (0, 0, 1, .5), "south": (0, .5, 1, 1), "west": (0, 0, .5, 1), "east": (.5, 0, 1, 1)}   # (x0,z0,x1,z1)
    base = (0, .5, 0, 1, 1, 1) if top else (0, 0, 0, 1, .5, 1); y0, y1 = (0, .5) if top else (.5, 1)
    def box(r): return (r[0], y0, r[1], r[2], y1, r[3])
    def isect(a, b): return (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    if sh == "straight": steps = [half[f]]
    elif sh.startswith("outer"): steps = [isect(half[f], half[ccw[f] if sh.endswith("left") else cw[f]])]
    else:
        o = half[ccw[f] if sh.endswith("left") else cw[f]]; steps = [half[f], isect(o, half[{"north": "south", "south": "north", "east": "west", "west": "east"}[f]])]
    return [base] + [box(r) for r in steps]

FACES = [((0, 1, 0), "top"), ((0, -1, 0), "bottom"), ((1, 0, 0), "side"), ((-1, 0, 0), "side"), ((0, 0, 1), "side"), ((0, 0, -1), "side")]
def face_quad(b, n):
    """corners (p0 = texture top-left, p1 = top-right, p3 = bottom-left) and texture sub-rect (u0,v0,u1,v1 in px)."""
    x0, y0, z0, x1, y1, z1 = b
    if n == (0, 1, 0): return np.array([[x0, y1, z0], [x1, y1, z0], [x0, y1, z1]]), (x0*16, z0*16, x1*16, z1*16)
    if n == (0, -1, 0): return np.array([[x0, y0, z1], [x1, y0, z1], [x0, y0, z0]]), (x0*16, (1-z1)*16, x1*16, (1-z0)*16)
    if n == (0, 0, 1): return np.array([[x0, y1, z1], [x1, y1, z1], [x0, y0, z1]]), (x0*16, (1-y1)*16, x1*16, (1-y0)*16)
    if n == (0, 0, -1): return np.array([[x1, y1, z0], [x0, y1, z0], [x1, y0, z0]]), ((1-x1)*16, (1-y1)*16, (1-x0)*16, (1-y0)*16)
    if n == (1, 0, 0): return np.array([[x1, y1, z1], [x1, y1, z0], [x1, y0, z1]]), ((1-z1)*16, (1-y1)*16, (1-z0)*16, (1-y0)*16)
    return np.array([[x0, y1, z0], [x0, y1, z1], [x0, y0, z0]]), (z0*16, (1-y1)*16, z1*16, (1-y0)*16)

def load_model(path):
    d = json.load(open(path)) if isinstance(path, str) else path
    cells = {}
    for v in d["voxels"]:
        p = d["palette"][v["b"]]; cells[(v["x"], v["y"], v["z"])] = (p["id"], p.get("props", {}))
    return d, cells

def export(path, out_base):
    """.schem (Sponge, via mcschematic) and .litematic (via litemapy). Returns written paths."""
    d, cells = load_model(path); W, H, D = d["size"]; written = []
    states = {k: (v["state"] if "state" in v else "minecraft:" + v["id"]) for k, v in d["palette"].items()}
    if os.environ.get("N24_STATE"):      # round 24 (default off): a state written without [props] gets the entry's props, so slab type,
        for k, v in d["palette"].items():  # stairs facing/half, trapdoor state and wall/pane/fence connections reach .schem/.litematic
            if v.get("props") and "[" not in states[k]:
                states[k] += "[" + ",".join(f"{a}={b}" for a, b in sorted(v["props"].items())) + "]"
    try:
        import mcschematic
        s = mcschematic.MCSchematic()
        for v in d["voxels"]: s.setBlock((v["x"], v["y"], v["z"]), states[v["b"]])
        folder, name = os.path.dirname(out_base), os.path.basename(out_base)
        s.save(folder, name, mcschematic.Version.JE_1_21_5 if hasattr(mcschematic.Version, "JE_1_21_5") else list(mcschematic.Version)[-1]); written.append(out_base + ".schem")
    except Exception as e: written.append(f"schem failed: {e}")
    try:
        from litemapy import Region, BlockState
        reg = Region(0, 0, 0, W, H, D); sch = reg.as_schematic(name=d.get("name", "build"), author="bloxy", description="bloxy pipeline")
        for v in d["voxels"]:
            st = states[v["b"]]; bid, _, props = st.partition("[")
            pr = dict(p.split("=") for p in props.rstrip("]").split(",")) if props else {}
            reg[v["x"], v["y"], v["z"]] = BlockState(bid, **pr)
        sch.save(out_base + ".litematic"); written.append(out_base + ".litematic")
    except Exception as e: written.append(f"litematic failed: {e}")
    return written

def attach_bake(d, F=4):
    """Adds per-palette-entry viewer data: 'boxes' (block-space boxes) and 'bake' = FxF hex grids of the top/side/bottom
    faces (row-major, row 0 = texture top; None = cut-out cell). Uses the bake table when configured, else flat colours."""
    src = "bake_table" if bake_table() else "flat_blocks_json"
    for k, p in d["palette"].items():
        p["boxes"] = [list(map(float, b)) for b in boxes(p["id"], p.get("props", {}))]
        p["bake"] = {face: face_bake(p["id"], face, p.get("props", {}), F) for face in ("top", "side", "bottom")}
    d["format"] = "mc_blocks"; d["bake_res"] = F; d["bake_source"] = src
    return d
