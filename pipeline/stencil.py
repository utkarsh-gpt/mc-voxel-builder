#!/usr/bin/env python3
"""Stencil v2 (template catalog infrastructure, Opus round 4 B1-B5). Pure geometry + bookkeeping, no subject knowledge.

A Stamp is a set of cells a template wants to write, in face-local or world coordinates:
    Stamp(kind="face", face="front", owner="part_id", layer=30, cells={(i, j, k): Cell}, a0=, b0=, ref=)
        i = 0.. along the face's a axis (= the viewer's right standing outside), j = 0.. up (face b), k = depth relative to
        the local wall plane: 0 = the face cell itself, -1 one cell deeper (into the wall), +1 one cell proud (outside).
    Stamp(kind="volume", owner=, layer=, cells={(x, y, z): Cell})         world coordinates (roof / dome / spire refits)
A Cell is {op: solid|air|keep, shape: full|slab|stairs|wall|fence|trapdoor|bars|rod|chain|log, state {half, facing (face-
relative out|in|left|right|up|down, or a world direction), axis (u|v|n or x|y|z), open}, role, through, protect}.
Roles -> label roles in write_alias (ROLE_LABEL): wall/infill/roof -> plain, trim/frame/ridge/accent -> trim, shadow ->
shadow, deck -> smooth, glass -> a window-glass cell (registered as a template window feature so the 0-stray-glass audit
holds), door -> door leaves.
apply(stamper, stamp) resolves face-relative facings to world (mc_map only ever sees world states; stairs shape "auto" is
fixed by mc_map.connect's vanilla corner pass), honours layers (higher layer wins; at an equal layer the existing cell
wins; protect cells are never overwritten by a lower or equal layer), keeps an undo journal, applies the backing rule (a
recess or glass cell gets a solid cell behind it) and, for stamps with through-cuts or deep air, the connectivity guard
(roll back when > GUARD_MAX cells newly lose their connection to the ground).
Layers: massing 0 < refit 10 < articulation 20 < openings 30 < trim 40 < addons 50.
STENCIL_V1=1 (read once per Stamper) restores the old code path untouched.
"""
import os
import numpy as np
from scipy import ndimage

L_MASSING, L_REFIT, L_ARTIC, L_OPEN, L_TRIM, L_ADDON = 0, 10, 20, 30, 40, 50
GUARD_MAX = 8
FACE_OUT = {"front": "south", "back": "north", "right": "east", "left": "west"}
FACE_RIGHT = {"front": "east", "back": "west", "right": "north", "left": "south"}     # +a = cross(up, out)
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}
DV = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
ROLE_LABEL = {"wall": "plain", "infill": "plain", "roof": "plain", "glass": "plain", "door": "plain", "trim": "trim", "frame": "trim",
              "ridge": "trim", "accent": "trim", "shadow": "shadow", "deck": "smooth"}
WORLD = set(DV)

def v1():
    return os.environ.get("STENCIL_V1") == "1"

class Cell:
    __slots__ = ("op", "shape", "state", "role", "through", "protect")
    def __init__(s, op="solid", shape="full", role="wall", through=False, protect=False, **state):
        s.op, s.shape, s.role, s.through, s.protect, s.state = op, shape, role, through, protect, state
    def __repr__(s): return f"Cell({s.op},{s.shape},{s.role},{s.state})"

def solid(shape="full", role="wall", **st): return Cell("solid", shape, role, **st)
def air(through=False, role="wall"): return Cell("air", "full", role, through=through)
def keep(shape="full", role="wall", **st): return Cell("keep", shape, role, **st)

class Stamp:
    def __init__(s, kind="face", owner=None, layer=L_OPEN, cells=None, face=None, a0=0, b0=0, ref=0, mirror=False, type="", lod=""):
        s.kind, s.owner, s.layer, s.cells, s.face, s.a0, s.b0, s.ref, s.mirror = kind, owner, layer, dict(cells or {}), face, a0, b0, ref, mirror
        s.type, s.lod = type, lod
    def width(s): return 1 + max((i for i, _, _ in s.cells), default=0)
    def put(s, i, j, k, cell):
        s.cells[(i, j, k)] = cell; return s

def world_facing(face, rel, mirror=False):
    """face-relative direction -> world (north/south/east/west/up/down)"""
    if rel in WORLD or rel is None: return rel
    if rel == "out": return FACE_OUT[face]
    if rel == "in": return OPP[FACE_OUT[face]]
    if rel in ("right", "left"):
        if mirror: rel = "left" if rel == "right" else "right"
        r = FACE_RIGHT[face]; return r if rel == "right" else OPP[r]
    raise ValueError(rel)

def world_axis(face, ax):
    if ax in ("x", "y", "z") or ax is None: return ax
    if ax == "v": return "y"
    n_is_z = face in ("front", "back")
    return ("x" if n_is_z else "z") if ax == "u" else ("z" if n_is_z else "x")

def shape_dict(cell, face=None, mirror=False):
    """Cell -> the voxel-file shape dict mc_map._place resolves (None = full block)"""
    sh, st = cell.shape, cell.state
    f = lambda key, d=None: world_facing(face, st.get(key, d), mirror) if face else st.get(key, d)
    if sh == "full": return None
    if sh == "slab": return {"type": "slab", "align": st.get("half", "bottom"), "size": 0.5}
    if sh == "stairs": return {"type": "stairs", "facing": f("facing", "in"), "half": st.get("half", "bottom"), "shape": st.get("sshape", "auto")}
    if sh in ("wall", "fence", "bars", "chain"): return {"type": sh} if sh != "chain" else {"type": "chain", "axis": world_axis(face, st.get("axis", "y"))}
    if sh == "trapdoor": return {"type": "trapdoor", "facing": f("facing", "out"), "half": st.get("half", "bottom"), "open": bool(st.get("open", False))}
    if sh == "rod": return {"type": "rod", "facing": f("facing", "up")}
    if sh == "log": return {"type": "log", "axis": world_axis(face, st.get("axis", "y"))}
    raise ValueError(sh)

# ------------------------------------------------------------------ canvas (bookkeeping on a Stamper)
class Canvas:
    """layers / protect / stamp roles / journal on top of a Stamper's occ, own and shapes"""
    def __init__(s, S_):
        s.S = S_; s.layer = {}; s.protect = set(); s.role = {}; s.writer = {}; s.log = {"conflicts": 0, "rollbacks": 0, "guarded": 0, "backing": 0}
        s.clog = __import__("collections").Counter()   # conflict breakdown: "<writer type> < <holder>@L<layer>"
    def detached(s):
        occ = s.S.occ
        lab, k = ndimage.label(occ)
        if not k: return 0
        grounded = np.unique(lab[:, 0, :]); grounded = grounded[grounded > 0]
        sizes = np.bincount(lab.ravel(), minlength=k + 1); sizes[0] = 0
        return int(sizes.sum() - sizes[grounded].sum())

def canvas(S_):
    if getattr(S_, "cv", None) is None: S_.cv = Canvas(S_)
    return S_.cv

def apply(S_, st, guard=None):
    """write a Stamp onto the Stamper S_. Returns {"ok", "cut", "add", "glass", "door", "written", "skipped", "rolled_back"}"""
    cv = canvas(S_); occ = S_.occ; W, H, D = occ.shape
    F = S_.faces[st.face] if st.kind == "face" else None
    res = {"ok": False, "cut": [], "add": [], "glass": [], "door": [], "keep": [], "written": 0, "skipped": 0, "rolled_back": False}
    w = st.width()
    def to_world(i, j, k):
        if F is None: return (i, j, k)
        ii = (w - 1 - i) if st.mirror else i
        a, b = st.a0 + ii, st.b0 + j
        ref = st.ref(a) if callable(st.ref) else (st.ref.get(a) if isinstance(st.ref, dict) else st.ref)
        if ref is None: return None
        n = ref + k
        if not (0 <= a < F.A and 0 <= b < F.B and 0 <= n < F.N): return None
        return tuple(int(c) for c in F.xyz(a, b, n))
    plan = []
    for key, cell in st.cells.items():
        p = to_world(*key)
        if p is None or not (0 <= p[0] < W and 0 <= p[1] < H and 0 <= p[2] < D): res["skipped"] += 1; continue
        plan.append((key, p, cell))
    need_guard = guard if guard is not None else any(c.through or (c.op == "air" and (st.kind == "volume" or key[2] < -1)) for key, _, c in plan)
    before = cv.detached() if need_guard else 0
    journal = []
    def write(p, cell, owner):
        prev = (bool(occ[p]), S_.own.get(p), S_.shapes.get(p), cv.role.get(p), cv.layer.get(p), cv.writer.get(p))
        L0 = cv.layer.get(p); w0 = cv.writer.get(p, S_.own.get(p))
        if L0 is not None and w0 != owner:
            if L0 >= st.layer: cv.log["conflicts"] += 1; cv.clog[f"{st.type or st.kind}<{w0}@L{L0}"] += 1; return False
        if p in cv.protect and (L0 is None or L0 >= st.layer) and w0 != owner: cv.log["conflicts"] += 1; cv.clog[f"{st.type or st.kind}<protect:{w0}"] += 1; return False
        journal.append((p, prev))
        if cell.op == "air":
            occ[p] = False; S_.own.pop(p, None); S_.shapes.pop(p, None); cv.role.pop(p, None)
        else:
            if cell.op == "keep" and not occ[p]: journal.pop(); return False
            occ[p] = True; S_.own[p] = owner
            sd = shape_dict(cell, st.face if F is not None else None, st.mirror)
            if sd: S_.shapes[p] = sd
            else: S_.shapes.pop(p, None)
            cv.role[p] = cell.role
        cv.layer[p] = st.layer; cv.writer[p] = owner
        if cell.protect: cv.protect.add(p)
        return True
    for key, p, cell in plan:
        was = bool(occ[p])
        if not write(p, cell, st.owner): continue
        res["written"] += 1
        if cell.op == "air": (res["cut"].append(p) if (F is None and was) or (F is not None and key[2] <= 0) else None)   # bump clearing (k > 0) is not the opening
        elif cell.op == "keep": res["keep"].append(p)
        else:
            if cell.role == "glass": res["glass"].append(p)
            elif cell.role == "door": res["door"].append(p)
            if not was or key[2] > 0: res["add"].append(p)
    # backing rule (face stamps): the deepest air cell of a column gets a solid cell behind it
    if F is not None:
        cols = {}
        for (i, j, k), c in st.cells.items():
            if c.op == "air" and not c.through: cols[(i, j)] = min(k, cols.get((i, j), k))
        for (i, j), kmin in cols.items():
            if (i, j, kmin - 1) in st.cells: continue
            p = to_world(i, j, kmin - 1)
            if p and not (p in cv.layer and not occ[p]) and write(p, solid(role="shadow"), st.owner): cv.log["backing"] += 1   # never refill a cut
    if need_guard:
        cv.log["guarded"] += 1
        if cv.detached() - before > GUARD_MAX:
            for p, (o, ow, sh, ro, la, wr) in reversed(journal):
                (cv.writer.__setitem__(p, wr) if wr is not None else cv.writer.pop(p, None))
                occ[p] = o
                (S_.own.__setitem__(p, ow) if ow is not None else S_.own.pop(p, None))
                (S_.shapes.__setitem__(p, sh) if sh is not None else S_.shapes.pop(p, None))
                (cv.role.__setitem__(p, ro) if ro is not None else cv.role.pop(p, None))
                (cv.layer.__setitem__(p, la) if la is not None else cv.layer.pop(p, None))
            cv.log["rollbacks"] += 1; res["rolled_back"] = True
            return res
    res["ok"] = res["written"] > 0
    return res

# ------------------------------------------------------------------ legacy adapter
def wall_thickness(F, a, b, ref, cap=8):
    """solid cells going inward from the wall plane at face column (a, b)"""
    t = 0
    while t < cap and 0 <= ref - t < F.N and F.V[a, b, ref - t]: t += 1
    return t

def from_legacy(stl, owner, face, a0, b0, ref, layer=L_OPEN, F=None):
    """old stencil dict {cut:{(i,j):d}, add:{(i,j):k}, glass, door} -> Stamp. cut d: air at k = -(d-1)..0 (+ clears mesh bumps
    at k = 1, 2), the back cell k = -d solid (glass / door / shadow role); add k: solid at 1..k. With F, a cut never goes
    through the wall: d <= thickness - 1 (a thin wall keeps its back layer, so no floating backing plate / tracery)"""
    st = Stamp("face", owner, layer, face=face, a0=a0, b0=b0, ref=ref, type=stl.get("type", ""), lod=stl.get("lod", ""))
    rf = ref if callable(ref) else (lambda a: ref)
    dd = {}
    for (i, j), d in stl["cut"].items():
        if F is not None and 0 <= a0 + i < F.A and 0 <= b0 + j < F.B:
            t = wall_thickness(F, a0 + i, b0 + j, rf(a0 + i))
            if t and t <= d: d = max(1, t - 1)
        dd[(i, j)] = d
    for grp in (stl["glass"], stl["door"]):   # one depth per pane / leaf set: a clamped row must not float proud of the rest
        g = [dd[c] for c in grp if c in dd]
        if g and min(g) < max(g):
            for c in grp:
                if c in dd and dd[c] == stl["cut"][c]: dd[c] = min(g)
                elif c in dd: dd[c] = min(g)
    for (i, j), d in dd.items():
        for k in range(-(d - 1), 3): st.cells[(i, j, k)] = air()
        role = "glass" if (i, j) in stl["glass"] else ("door" if (i, j) in stl["door"] else "wall")
        st.cells[(i, j, -d)] = solid(role=role)
    for (i, j), k in stl["add"].items():
        for kk in range(0, k + 1): st.cells[(i, j, kk)] = solid(role="trim" if kk > 0 else "wall")
    return st

# ------------------------------------------------------------------ helpers templates share
def glass_feature(S_, cells, part, face, colour=None, template="", lod=""):
    """register stamped glass cells as a template window (mc_map puts panes only on these; the audit allows them)"""
    if not cells: return None
    OUT = {"front": (0, 0, 1), "back": (0, 0, -1), "right": (1, 0, 0), "left": (-1, 0, 0)}
    ax = "z" if face in ("front", "back") else "x"
    us = [c[0] if ax == "z" else c[2] for c in cells]; ys = [c[1] for c in cells]; pl = [c[2] if ax == "z" else c[0] for c in cells]
    f = {"kind": "window", "template": template or "v2", "lod": lod, "view": face, "out": list(OUT[face]),
         "rect": {"axis": ax, "plane": int(np.median(pl)), "u": [int(min(us)), int(max(us))], "y": [int(min(ys)), int(max(ys))]},
         "w": int(max(us) - min(us) + 1), "h": int(max(ys) - min(ys) + 1), "arch": False, "round": False,
         "colour": colour or "#2a3550", "glass_cells": [list(map(int, c)) for c in cells], "part": part, "src": "v2", "kit": ""}
    S_.feats.append(f); return f

def face_of_cell(occ, p):
    """the outward face a surface cell looks through (air neighbour), front/back/right/left, or None"""
    x, y, z = p; W, H, D = occ.shape
    for nm, (dx, dz) in (("front", (0, 1)), ("back", (0, -1)), ("right", (1, 0)), ("left", (-1, 0))):
        q = (x + dx, y, z + dz)
        if not (0 <= q[0] < W and 0 <= q[2] < D) or not occ[q]: return nm
    return None

def register_glass_by_face(S_, cells, part, colour=None, template="", lod=""):
    """volume-stamp glass (bands around round hosts): one template window per facing so each rect stays planar"""
    groups = {}
    for p in cells:
        f = face_of_cell(S_.occ, p)
        if f: groups.setdefault((f, p[2] if f in ("front", "back") else p[0]), []).append(p)
    return [glass_feature(S_, cs, part, f, colour, template, lod) for (f, _), cs in groups.items()]
