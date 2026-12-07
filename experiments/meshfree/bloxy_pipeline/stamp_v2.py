#!/usr/bin/env python3
"""Stamping v2 (DESIGN.md P3): parts-list-driven, block-native templates instead of rectangles.

    occ2, rep, feats2, own, shapes = stamp(occ, features, parts)

1. openings: detector boxes (feature_detect) on the four faces; overlapping boxes merged
2. match detections to parts (greedy on a type/level/size score, per-part cap ceil(count x 1.25)); tiny unclaimed boxes
   (w x h <= 2, or no ring contrast and no arch) are speckle and are dropped
3. rows: a part's openings on one face share size and sill (snapped to the median); regular rows get missing bays filled
4. symmetry: a part listed on both side faces is mirrored from the stronger face when the weaker one has < 50% of it
5. each opening gets its type's stencil (stamp_templates) at its detected size, on a locally flattened wall patch
   (cells within +-2 of the local plane are flattened; a curved patch keeps the legacy depth-1 cut instead)
6. proud / outline parts: flying buttresses (pier + 45-degree arm on the aisle/clerestory step), buttress piers between the
   bays (stepped set-off, optional pinnacle), battlements / balustrades on flat plateau rims
7. ownership: every stamped cell -> part id; the combined runner keeps these cells out of colour copying, dithering and
   shading, and checks them after the final blocks are written
No subject coordinates, colours or names: every position comes from the detector, the voxels or the parts list.
"""
import collections, json, math
import numpy as np
from scipy import ndimage
from . import stamp_generic as SG, stamp_templates as ST, stencil as STC, templates_v2 as TV
from .config import JobSettings
from .context import NoActiveJob, settings as _settings


def _opts():
    """the active job's settings (library calls without a job get the defaults)"""
    try: return _settings()
    except NoActiveJob: return JobSettings()

FACES = ("front", "back", "right", "left")
AXIS = {"front": "z", "back": "z", "right": "x", "left": "x"}
OUT = {"front": (0, 0, 1), "back": (0, 0, -1), "right": (1, 0, 0), "left": (-1, 0, 0)}
INWARD = {"front": "north", "back": "south", "right": "west", "left": "east"}   # stairs facing = tall back toward the wall
OPENING_KINDS = ("window", "door", "arcade", "arch", "open_arch")
CAP = 1.25
CLAIM_MIN = -0.5

def OUTWARD_SIDE(face, left_half):
    """stairs facing for a gable slope on face 'face': the step rises toward the apex"""
    along = {"front": ("east", "west"), "back": ("west", "east"), "right": ("north", "south"), "left": ("south", "north")}[face]
    return along[0] if left_half else along[1]
SIZED_TYPES = ("opening.lancet", "opening.rect", "belfry_opening", "niche")

def _iou(a, b):
    ax0, ax1, ay0, ay1 = a; bx0, bx1, by0, by1 = b
    ix = max(0, min(ax1, bx1) - max(ax0, bx0)); iy = max(0, min(ay1, by1) - max(ay0, by0))
    inter = ix * iy; ua = (ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter
    return inter / ua if ua else 0.0, inter / max(1, min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0)))

class FaceInfo:
    def __init__(s, F):
        s.F = F; S = F.surf(); s.S = S
        cols = [np.nonzero(S[a] >= 0)[0] for a in range(F.A)]
        s.top = np.array([c.max() if len(c) else -1 for c in cols])
        bots = [c.min() for c in cols if len(c)]
        s.b_lo = int(min(bots)) if bots else 0
        s.b_wall = max(4, int(np.median(s.top[s.top >= 0]))) if (s.top >= 0).any() else F.B - 1
    def hf(s, b): return (b - s.b_lo) / max(1, s.b_wall - s.b_lo)
    def col_top(s, a0, w): t = s.top[max(0, a0):max(0, a0) + max(1, w)]; t = t[t >= 0]; return int(np.median(t)) if len(t) else -1

def global_wall(infos):
    """typical wall top over all four faces (long nave / aisle sides dominate; towers and spires do not stretch it)"""
    tops = np.concatenate([fi.top[fi.top >= 0] for fi in infos.values()])
    b_lo = min(fi.b_lo for fi in infos.values())
    b_wall = max(4, int(np.median(tops))) if len(tops) else 4
    for fi in infos.values(): fi.b_wall, fi.b_lo = b_wall, b_lo
    return b_wall

# ------------------------------------------------------------------ matching
def compat(o, p, PL):
    t = p["type"]; w, h = o["w"], o["h"]; hf = o["hf"]; bf = o["bf"]
    faces = p.get("faces") or []
    if o["face"] not in faces: return None
    roundish = o.get("round") or (abs(w - h) <= max(1, 0.25 * max(w, h)) and min(w, h) >= 4)
    sc = 0.0
    if t in ("opening.rose", "opening.round"):
        if not roundish: return None
        sc += 3 + (1 if (t == "opening.rose" and w >= 7) else 0)
    elif t in ("portal", "door"):
        if bf > 0.12 or h < 3: return None
        sc += 3 + (1 if o.get("kind") == "door" else 0) + (0.5 if (t == "portal" and w >= 3) else 0)
    elif roundish and min(w, h) >= 5: sc -= 2
    if t in ("opening.lancet",): sc += 2 if h >= 1.5 * w else (1 if h >= w else -1)
    elif t == "opening.rect": sc += 1 if h >= w else 0.3
    elif t == "belfry_opening":       # belfries sit in a tower: a column rising clearly above the typical wall top
        if not o.get("on_tower"): return None
        sc += 2 + (1 if h >= 2 * w else 0)
    elif t == "arcade": sc += 2 if (w >= 2 * h or o.get("kind") == "arcade") else -1
    elif t == "niche": sc += 0.3
    elif t not in ST.OPENING_TYPES: return None
    lo, hi = PL.level_of(p)
    c = o["hf"]
    sc += 1.0 if lo <= c <= hi else -1.5
    sc += 0.3 * min(w * h, 30) / 30.0
    return sc

def _merge_dets(dets):
    """merge overlapping boxes on the same face (a big opening detected twice / split)"""
    out = []
    for o in sorted(dets, key=lambda o: -(o["w"] * o["h"])):
        for q in out:
            if q["face"] != o["face"]: continue
            iou, cont = _iou((q["a0"], q["a0"] + q["w"], q["b0"], q["b0"] + q["h"]), (o["a0"], o["a0"] + o["w"], o["b0"], o["b0"] + o["h"]))
            if iou > 0.3 or cont > 0.6:
                a0 = min(q["a0"], o["a0"]); b0 = min(q["b0"], o["b0"]); a1 = max(q["a0"] + q["w"], o["a0"] + o["w"]); b1 = max(q["b0"] + q["h"], o["b0"] + o["h"])
                q.update(a0=a0, b0=b0, w=a1 - a0, h=b1 - b0, merged=q.get("merged", 1) + 1, arch=q.get("arch") or o.get("arch"),
                         ring_dE=max(q.get("ring_dE", 0), o.get("ring_dE", 0)))
                break
        else: out.append(dict(o))
    # a doorway split in two by a central post / trumeau: side-by-side ground-level boxes of the same sill and height
    out.sort(key=lambda o: (o["face"], o["b0"], o["a0"])); res = []
    for o in out:
        q = res[-1] if res else None
        if (q and q["face"] == o["face"] and q["b0"] == o["b0"] and q["h"] == o["h"] and o["h"] >= 5 and o["bf"] <= 0.12
                and 0 <= o["a0"] - (q["a0"] + q["w"]) <= 1):
            q["w"] = o["a0"] + o["w"] - q["a0"]; q["merged"] = q.get("merged", 1) + 1
        else: res.append(o)
    return res

def _on_tower(o, fi, b_wall, tower_subject):
    """belfry test (Opus Q6): the opening sits in a locally prominent column run (a tower rising above the wall top), or the whole
    subject is a tower; either way it must sit high on its column"""
    ct = fi.col_top(o["a0"], o["w"])
    if ct < 0 or o["b0"] < fi.b_lo + 0.55 * (ct - fi.b_lo): return False
    if tower_subject: return True
    thr = o["b0"] + o["h"] + 3; A = len(fi.top); a, b = o["a0"], o["a0"] + o["w"] - 1
    if not all(0 <= x < A and fi.top[x] >= thr for x in range(max(0, a), min(A, b + 1))): return False
    while a - 1 >= 0 and fi.top[a - 1] >= thr: a -= 1
    while b + 1 < A and fi.top[b + 1] >= thr: b += 1
    run = b - a + 1
    return (o["w"] + 2 <= run <= 0.45 * A) and ct >= fi.b_lo + 1.12 * (b_wall - fi.b_lo)

def _assign(dets, pairs, oparts, cap, used, tiny):
    """optimal detection -> part-slot assignment (Opus Q1): each part has ceil(1.25*count) slots, slots past count cost +0.5;
    a detection may stay unclaimed at cost -CLAIM_MIN. Phase A big boxes, phase B tiny boxes into the free slots."""
    from scipy.optimize import linear_sum_assignment
    score = {(i, pid): sc for sc, i, pid in pairs}
    claimed = {}
    for phase in (False, True):
        idx = sorted({i for _, i, _ in pairs if tiny(i) == phase})
        slots = [(p["id"], k) for p in oparts for k in range(used[p["id"]], cap[p["id"]])]
        if not idx or not slots: continue
        n, m = len(idx), len(slots)
        C = np.full((n, m + n), 1e6)
        for r, i in enumerate(idx):
            for c, (pid, k) in enumerate(slots):
                sc = score.get((i, pid))
                if sc is not None and sc >= CLAIM_MIN: C[r, c] = -sc + (0.5 if k >= next(p["count"] for p in oparts if p["id"] == pid) else 0) + 1e-6 * i
            C[r, m + r] = -CLAIM_MIN
        rows, cols = linear_sum_assignment(C)
        for r, c in zip(rows, cols):
            if c < m and C[r, c] < 1e5: pid = slots[c][0]; claimed[idx[r]] = pid; used[pid] += 1
    return claimed

def size_row(row, face, infos, p, rep):
    """crisp openings from the bay rhythm (Opus Q8): detections give the centres and the count; width = largest odd <= period-2,
    capped at max(3, 1.6 x median detected width); never 2 wide for a pointed type; height >= 2w+1 for lancets / belfries"""
    t = p["type"]; pointed = t in ("opening.lancet", "belfry_opening")
    fi = infos[face]; S = fi.S
    row.sort(key=lambda o: o["a0"]); cs = [o["a0"] + o["w"] / 2.0 for o in row]
    per = float(np.median(np.diff(cs))) if len(row) >= 3 else None
    if per is None and (p.get("layout") or {}).get("per_row"):
        live = np.nonzero(fi.top >= 0)[0]
        if len(live): per = (live.max() - live.min() + 1) / max(1, int(p["layout"]["per_row"]))
    mw = float(np.median([o["w"] for o in row])); mh = float(np.median([o["h"] for o in row]))
    if per:
        w = int(per - 2); w -= (1 - w % 2); w = min(w, max(3, int(round(1.6 * mw))))
        if pointed and per >= 5: w = max(3, w)
    else: w = 3 if mw >= 2 else 1
    if w == 2: w = 3 if pointed else 2
    w = max(1, w)
    h = int(max(mh, 2 * w + 1)) if pointed else int(max(mh, min(w, mh + 2)))
    b0 = int(np.median([o["b0"] for o in row]))
    def fits(a0, ww, hh):
        if not (a0 >= 0 and a0 + ww <= S.shape[0] and b0 + hh <= S.shape[1]): return False
        P = S[a0:a0 + ww, max(0, b0 - 1):b0 + hh + 1]
        if not (S[a0:a0 + ww, b0:b0 + hh] >= 0).all(): return False
        for c in P:   # every column of the sized box must be a straight wall (no aisle step / ledge inside it)
            c = c[c >= 0]
            if len(c) and (np.abs(c - np.median(c)) <= 1).mean() < 0.8: return False
        return True
    grid0 = cs[0]
    for o, c in zip(row, cs):
        if per and per >= 3: c = grid0 + round((c - grid0) / per) * per
        ww, hh = w, h
        while hh > max(int(mh), 1) and not fits(int(round(c - ww / 2.0)), ww, hh): hh -= 1
        while ww > 1 and not fits(int(round(c - ww / 2.0)), ww, hh): ww -= 2 if ww > 2 else 1
        if not fits(int(round(c - ww / 2.0)), ww, hh): continue
        if (ww, hh) != (o["w"], o["h"]): rep["row_sized"] += 1
        o.update(a0=int(round(c - ww / 2.0)), w=ww, h=hh, b0=b0)
    return per

# ------------------------------------------------------------------ stamping helpers
def _abn(F, p):
    """world cell -> face (a, b, n)"""
    x, y, z = p; W, D = F.W, F.D
    return {"front": (x, y, z), "back": (W - 1 - x, y, D - 1 - z), "right": (D - 1 - z, y, x), "left": (z, y, W - 1 - x)}[F.name]

class Stamper:
    def __init__(s, occ):
        s.occ = occ; s.W, s.H, s.D = occ.shape
        s.faces = {nm: SG.Face(occ, nm) for nm in FACES}
        s.own = {}; s.shapes = {}; s.checks = []; s.feats = []
        s.rep = collections.Counter()
        s.cv = STC.Canvas(s); s.cur = (STC.L_ARTIC, "wall"); s.soft = {}; s.stamped = []; s.finial_slots = []; s.cuts = set()   # stencil v2 bookkeeping (layer, role of set_cell writes)
    def at(s, layer, role="wall"):
        """set the layer / role procedural templates' set_cell writes are recorded with"""
        s.cur = (layer, role); return s
    def owned_any(s, F, cells_abn):
        return any(F.xyz(a, b, n) in s.own for a, b, n in cells_abn)
    def set_cell(s, F, a, b, n, part, role=None):
        if not (0 <= a < F.A and 0 <= b < F.B and 0 <= n < F.N): return None
        p = tuple(int(c) for c in F.xyz(a, b, n))
        return s.put(p, part, role)
    def put(s, p, part, role=None, shape=None):
        """world-cell write for procedural templates: honours higher layers / protect, records layer + role"""
        L0 = s.cv.layer.get(p)
        if L0 is not None and s.cv.writer.get(p, s.own.get(p)) != part and (L0 > s.cur[0] or p in s.cv.protect): s.cv.log["conflicts"] += 1; s.cv.clog[f"procedural:{part}<{s.cv.writer.get(p, s.own.get(p))}@L{L0}"] += 1; return None
        s.cv.layer[p] = s.cur[0]; s.cv.role[p] = role or s.cur[1]; s.cv.writer[p] = part
        s.occ[p] = True; s.own[p] = part
        if shape: s.shapes[p] = shape
        return p

    def stamp_opening(s, o):
        F = s.faces[o["face"]]; t = o["type"]; part = o["part"] or f"_unlisted:{t}"
        st = ST.for_type(t, o["w"], o["h"], o.get("lights"), o.get("arch"))
        a0, b0 = o["a0"] + max(0, (o["w"] - st["w"]) // 2), o["b0"] + max(0, (o["h"] - st["h"]) // 2)   # a round stencil centred in its box
        cut = {(a0 + i, b0 + j): d for (i, j), d in st["cut"].items()}
        add = {(a0 + i, b0 + j): k for (i, j), k in st["add"].items()}
        allc = list(cut) + list(add)
        if any(not (0 <= a < F.A and 0 <= b < F.B) for a, b in allc): s.rep["skipped:bounds"] += 1; return False
        S = F.surf()
        jmax = max(b for _, b in allc)
        pa0, pa1, pb0, pb1 = max(0, a0 - 1), min(F.A, a0 + o["w"] + 1), max(0, b0 - 1), min(F.B, jmax + 2)
        P = S[pa0:pa1, pb0:pb1]; inst = np.zeros_like(P, bool)
        for a, b in allc: inst[a - pa0, b - pb0] = True
        ring = P[~inst & (P >= 0)]
        if not len(ring): ring = P[P >= 0]
        if not len(ring): s.rep["skipped:no_wall"] += 1; return False
        ref = int(np.median(ring))
        foot = np.zeros_like(P, bool); foot[max(0, a0 - pa0):a0 - pa0 + st["w"], :] = True   # the stencil's own columns:
        live = (P >= 0) & foot; near = live & (np.abs(P - ref) <= 1)                       # a buttress beside it is not curvature
        if not all(S[a, b] >= 0 for a, b in cut): s.rep["legacy_why:hole_in_patch"] += 1; return None
        refcol = None
        if near.sum() < 0.8 * max(1, live.sum()):          # not planar: try a per-column reference (round / polygonal tower)
            refcol = {}
            for a in range(max(pa0, a0), min(pa1, a0 + st["w"])):
                c = S[a, pb0:pb1]; c = c[c >= 0]
                if not len(c): continue
                ra = int(np.median(c))
                if (np.abs(c - ra) <= 1).mean() < 0.8: s.rep["legacy_why:column_not_straight"] += 1; return None   # curved vertically too: legacy
                refcol[a] = ra
            stc = [refcol[a] for a in sorted({a for a, _ in allc}) if a in refcol]
            if not stc: s.rep["legacy_why:no_columns"] += 1; return None
            if max(stc) - min(stc) > 3: s.rep["curved_too_round"] += 1; return None
            near = np.zeros_like(P, bool)
            for a, ra in refcol.items(): near[a - pa0] = (P[a - pa0] >= 0) & (np.abs(P[a - pa0] - ra) <= 1)
            s.rep["curved_columns"] += 1
        if s.owned_any(F, [(a, b, n) for a, b in allc for n in range(max(0, ref - 4), min(F.N, ref + 3))]):
            # a box overlapping a stamped neighbour at its edge columns is narrowed away from it (once), else skipped
            hit = sorted({a for a, b in allc if s.owned_any(F, [(a, b, n) for n in range(max(0, ref - 4), min(F.N, ref + 3))])})
            lo, hi = o["a0"], o["a0"] + o["w"] - 1
            if not o.get("_narrowed") and hit:
                if hit[0] <= lo + 1 and hit[-1] < hi - 1: o2 = dict(o, a0=hit[-1] + 2, w=hi - hit[-1] - 1, _narrowed=True)
                elif hit[-1] >= hi - 1 and hit[0] > lo + 1: o2 = dict(o, w=hit[0] - 1 - lo, _narrowed=True)
                else: o2 = None
                if o2 is not None and o2["w"] >= 1:
                    r2 = s.stamp_opening(o2); s.rep["narrowed"] += 1
                    if r2 is True: o["path_note"] = "narrowed"; return True
            s.rep["skipped:owned"] += 1; o["why"] = "overlap"; return False   # another stamped opening already holds these cells
        # flatten the patch to the local plane (DEPTH relative to a flat wall, not to mesh bumps)
        fm = np.zeros((F.A, F.B), bool); fm[pa0:pa1, pb0:pb1] = near
        if refcol is None: F.flat(fm, ref)
        else:
            for a, ra in refcol.items():
                m1 = np.zeros((F.A, F.B), bool); m1[a] = fm[a]; F.flat(m1, ra)
        rf = (lambda a: refcol.get(a, ref)) if refcol is not None else (lambda a: ref)
        # flattening this patch must not refill an earlier opening's cut (e.g. one round a corner)
        for q in s.cuts:
            if s.occ[q]: s.occ[q] = False; s.rep["v2_cut_kept"] += 1
        glass, door, cut_cells, add_cells = [], [], [], []
        # the opening stencil through the stencil v2 adapter (layers, backing, roles, journal)
        stp = STC.from_legacy(st, part, F.name, a0, b0, rf, layer=STC.L_OPEN, F=F)
        r = STC.apply(s, stp, guard=False)
        cut_cells = r["cut"]; s.cuts.update(map(tuple, cut_cells)); add_cells = [q for q in r["add"] if s.cv.role.get(q) == "trim"]
        glass = [list(c) for c in r["glass"]]; door = [_abn(F, c) for c in r["door"]]
        s.rep["stencil_v2"] += 1
        s.checks.append({"part": part, "type": t, "face": o["face"], "cut": cut_cells, "add": add_cells, "lod": st["lod"]})
        ax = AXIS[o["face"]]
        def uv(a, b, n):
            x, y, z = F.xyz(a, b, n); return (x if ax == "z" else z), (z if ax == "z" else x)
        if glass:
            us = [uv(a0 + i, b0, 0)[0] for i in range(o["w"])]
            pi = 0 if ax == "x" else 2; plane = int(np.median([g[pi] for g in glass]))   # the pane plane is where the panes are
            ys = [g[1] for g in glass]
            s.feats.append({"kind": "window", "template": t, "lod": st["lod"], "view": o["face"], "out": list(OUT[o["face"]]),
                            "rect": {"axis": ax, "plane": int(plane), "u": [int(min(us)), int(max(us))], "y": [int(min(ys)), int(max(ys))]},
                            "w": o["w"], "h": o["h"], "arch": t in ("opening.lancet", "portal") and o["w"] >= 3, "round": t in ("opening.round", "opening.rose"),
                            "colour": o.get("glass_hex") or o.get("colour") or "#2a3550", "glass_cells": glass, "part": part, "src": o["src"], "kit": ""})
        if door:
            us = sorted(uv(a, b, n)[0] for a, b, n in door); plane = uv(*door[0])[1]; ys = sorted(b for _, b, _ in door)
            s.feats.append({"kind": "door", "template": t, "view": o["face"], "out": list(OUT[o["face"]]),
                            "rect": {"axis": ax, "plane": int(plane), "u": [int(us[0]), int(us[-1])], "y": [int(ys[0]), int(ys[0]) + 1]},
                            "w": int(us[-1] - us[0] + 1), "h": 2, "arch": False, "colour": o.get("door_hex") or "#5a3e28", "part": part, "src": o["src"], "kit": ""})
        s.rep[f"template:{t}:{st['lod']}"] += 1
        s.stamped.append({"face": o["face"], "a0": a0, "b0": b0, "w": st["w"], "h": st["h"], "type": t, "part": part, "lod": st["lod"],
                          "ref": ref, "refcol": refcol, "rows": {j: sorted(i for (i, jj) in st["cut"] if jj == j) for j in {jj for _, jj in st["cut"]}},
                          "glass": bool(glass), "door": bool(door)})
        return True

# ------------------------------------------------------------------ proud / outline
    def step_profile(s, F, a, half=1):
        """aisle / clerestory step at face column a: (b_lo, b_step, n_out, n_in) or None"""
        S = s.S0.get(F.name) if getattr(s, "S0", None) else None
        if S is None: S = F.surf()
        cols = [S[aa] for aa in range(max(0, a - half), min(F.A, a + half + 1))]
        p = np.median(np.array(cols, float), 0)
        live = np.nonzero(p >= 0)[0]
        if len(live) < 10: return None
        b_lo, b_hi = int(live.min()), int(live.max()); Hh = b_hi - b_lo
        def mode(v):
            v = v[v >= 0].astype(int); return int(np.bincount(v).argmax()) if len(v) else None
        n_out = mode(p[b_lo:b_lo + max(3, Hh // 3)])      # most common depth of the lower third (Opus Q5)
        if n_out is None: return None
        s0 = b_lo; lim = b_lo + max(2, int(0.08 * Hh))      # plinth: rows standing proud of n_out
        while s0 < lim and p[s0] >= n_out + 1: s0 += 1
        b = s0; gap = 0; b_step = s0
        while b + 1 <= b_hi:
            b += 1
            if p[b] >= n_out - 1: b_step = b; gap = 0
            else:
                gap += 1
                if gap > 3: break                           # window recesses (<= 3 rows) do not end the step
        above = p[b_step + 2:b_step + 2 + max(6, Hh // 3)]
        n_in = mode(above)
        if n_in is None or (above >= 0).sum() < 4: return None
        if n_out - n_in < max(3, round(0.03 * s.H)) or b_step - b_lo < max(4, 0.15 * Hh): return None
        if (p[b_step + 1:] >= 0).sum() < (n_out - n_in) + 3: return None
        return b_lo, b_step, n_out, n_in

    def flyer(s, F, a, part, wd=1, pinnacle=True):
        prof = s.step_profile(F, a)
        if not prof: return "no_step"
        b_lo, b_step, n_out, n_in = prof
        top = b_step + 2
        cells = [(aa, b, n) for aa in range(a, a + wd) for b in range(b_lo, top + 1) for n in (n_out + 1, n_out + 2)]
        if any(not (0 <= aa < F.A and 0 <= n < F.N) for aa, _, n in cells): return "bounds"
        if s.owned_any(F, cells): return "owned"
        added = []
        for aa, b, n in cells:
            if b < F.B:
                q = s.set_cell(F, aa, b, n, part); q and added.append(q)
        n, b = n_out + 1, top
        while n > n_in and b + 1 < F.B:
            for aa in range(a, a + wd):
                for bb in (b, b - 1):
                    q = s.set_cell(F, aa, bb, n, part); q and added.append(q)
                q = tuple(int(c) for c in F.xyz(aa, b, n))
                if not F.V[aa, min(F.B - 1, b + 1), n]: s.shapes[q] = {"type": "stairs", "facing": INWARD[F.name], "half": "bottom", "shape": "straight"}
            n -= 1; b += 1
        if pinnacle and top + 3 < F.B:
            for aa in range(a, a + wd):
                for bb in (top + 1, top + 2):
                    q = s.set_cell(F, aa, bb, n_out + 2, part); q and added.append(q)
                q = tuple(int(c) for c in F.xyz(aa, top + 2, n_out + 2)); s.shapes[q] = {"type": "wall"}
        s.checks.append({"part": part, "type": "flying_buttress", "face": F.name, "cut": [], "add": added, "lod": f"w{wd}"})
        return "ok"

    def pier(s, F, a, b_lo, b_top, part, pinnacle=False):
        S = F.surf(); col = S[a, b_lo:b_top + 1]; col = col[col >= 0]
        if len(col) < 3: return "no_wall"
        ref = int(np.median(col))
        if (np.abs(col - ref) > 2).mean() > 0.3: return "curved"
        cells = [(a, b, n) for b in range(b_lo, b_top + 1) for n in range(max(0, ref - 3), min(F.N, ref + 3))]
        if s.owned_any(F, cells): return "owned"
        mid = b_lo + (b_top - b_lo) // 2; added = []
        for b in range(b_lo, b_top + 1):
            k = 2 if b <= mid else 1
            for n in range(ref + 1, min(F.N, ref + k + 1)):
                q = s.set_cell(F, a, b, n, part); q and added.append(q)
        for b, n in ((mid, ref + 2), (b_top, ref + 1)):
            if n < F.N: s.shapes[tuple(int(c) for c in F.xyz(a, b, n))] = {"type": "stairs", "facing": INWARD[F.name], "half": "bottom", "shape": "straight"}
        if pinnacle and b_top + 3 < F.B and ref + 1 < F.N:
            for bb in (b_top + 1, b_top + 2):
                q = s.set_cell(F, a, bb, ref + 1, part); q and added.append(q)
            s.shapes.pop(tuple(int(c) for c in F.xyz(a, b_top, ref + 1)), None)
            s.shapes[tuple(int(c) for c in F.xyz(a, b_top + 2, ref + 1))] = {"type": "wall"}
        s.checks.append({"part": part, "type": "buttress", "face": F.name, "cut": [], "add": added, "lod": "stepped"})
        return "ok"

    def plateaus(s, min_area=6):
        occ = s.occ; W, H, D = occ.shape
        has = occ.any(1); hm = np.where(has, H - 1 - np.argmax(occ[:, ::-1, :], 1), -1)
        comps = []
        for y in np.unique(hm[hm >= int(0.3 * H)]):
            lab, k = ndimage.label(hm == y)
            for j in range(1, k + 1):
                m = lab == j; xs, zs = np.nonzero(m)
                if m.sum() < min_area or (np.ptp(xs) + 1) < 4 or (np.ptp(zs) + 1) < 4: continue
                if m.sum() / ((np.ptp(xs) + 1) * (np.ptp(zs) + 1)) < 0.3: continue
                pad = np.pad(hm, 1, constant_values=-1)
                rim = []
                for x, z in zip(xs, zs):
                    nb = [pad[x + 1 + dx, z + 1 + dz] for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                    if min(nb) < y - 1: rim.append((int(x), int(z)))
                if rim: comps.append({"y": int(y), "area": int(m.sum()), "rim": rim})
        return comps

    def parapet(s, part, kind, cap):
        comps = sorted(s.plateaus(), key=lambda c: (-c["y"], -c["area"]))[:cap]
        n = 0
        for c in comps:
            y = c["y"] + 1
            if y >= s.H: continue
            added = []
            for x, z in c["rim"]:
                if kind == "parapet.battlement" and (x + z) % 2: continue
                p = (x, y, z)
                if s.occ[p] or p in s.own: continue
                s.occ[p] = True; s.own[p] = part; added.append(p)
                if kind == "parapet.balustrade": s.shapes[p] = {"type": "wall"}
            if added:
                n += 1; s.checks.append({"part": part, "type": kind, "face": "top", "cut": [], "add": added, "lod": "rim"})
        return n


    # -------------------------------------------------------------- gable / balcony templates (general, from the parts list)
    def gable(s, F, part, coping_part=None, style="stepped", check_id=None, xrange=None):
        """a gable end on face F (Opus T1): the widest flat wall-top run inside the part's photo x-range whose top sits within 2
        of the face's wall plane; skipped when >30% of the triangle is already mesh; a 45 deg stepped (or stairs-sloped)
        triangle extruded back through the mass (a roof prism, capped at w deep), height <= 0.6 w; top cells are the coping."""
        S = s.S0.get(F.name) if getattr(s, "S0", None) else F.surf()
        top = np.array([int(np.nonzero(S[a] >= 0)[0].max()) if (S[a] >= 0).any() else -1 for a in range(F.A)])
        live = S[S >= 0]
        if len(live) < 12: return "no_wall"
        plane = int(np.bincount(live.astype(int)).argmax())
        ok = np.array([top[a] >= 0 and abs(int(S[a, top[a]]) - plane) <= 2 for a in range(F.A)])
        if xrange is not None and F.name in ("front", "back"):
            xs = np.array([F.xyz(a, 0, 0)[0] for a in range(F.A)], float)
            ok &= (xs >= xrange[0] - 1) & (xs <= xrange[1] + 1)
        best = None; a = 0
        while a < F.A:
            if not ok[a]: a += 1; continue
            b = a
            while b + 1 < F.A and ok[b + 1] and abs(top[b + 1] - top[a]) <= 1: b += 1
            if best is None or (b - a) > (best[1] - best[0]): best = (a, b)
            a = b + 1
        def _peaked():   # no flat run: does the wall top inside the range already rise to an apex (a mesh gable)?
            cols = [a for a in range(F.A) if top[a] >= 0 and (xrange is None or F.name not in ("front", "back")
                    or xrange[0] - 1 <= F.xyz(a, 0, 0)[0] <= xrange[1] + 1)]
            if len(cols) < 5: return False
            t = top[cols]; k = int(np.argmax(t))
            return t[k] - max(t[0], t[-1]) >= 3 and 0 < k < len(t) - 1   # apex above BOTH ends (a shed ramp is not a gable)
        if best is None or best[1] - best[0] + 1 < 5: return "mesh_has_gable" if _peaked() else "no_flat_top"
        a0, a1 = best; w = a1 - a0 + 1
        base = int(np.median(top[a0:a1 + 1]))
        hmax = max(1, int(0.6 * w)); tri = [(a, k) for a in range(a0, a1 + 1) for k in range(1, min(hmax, min(a - a0, a1 - a) + 1) + 1)]
        have = sum(1 for a, k in tri if base + k < F.B and F.V[a, base + k, max(0, plane - 2):plane + 1].any())
        if have > 0.3 * max(1, len(tri)): return "mesh_has_gable"
        added = []; mid = (a0 + a1) / 2.0
        for a in range(a0, a1 + 1):
            hgt = min(hmax, int(min(a - a0, a1 - a)) + 1)
            depth = [n for n in range(min(F.N - 1, plane), max(-1, plane - w), -1) if F.V[a, base, n]]
            if not depth: continue
            for k in range(1, hgt + 1):
                b = base + k
                if b >= F.B: break
                for n in depth:
                    if not F.V[a, b, n]:
                        q = s.set_cell(F, a, b, n, coping_part if (k == hgt and coping_part) else part); q and added.append(q)
                if k == hgt and style == "sloped" and a != int(round(mid)):
                    for n in depth:
                        q = tuple(int(c) for c in F.xyz(a, b, n))
                        s.shapes[q] = {"type": "stairs", "facing": OUTWARD_SIDE(F.name, a < mid), "half": "bottom", "shape": "straight"}
        if not added: return "nothing_added"
        s.checks.append({"part": check_id or part, "type": "gable", "face": F.name, "cut": [], "add": added, "lod": f"{style}{w}"})
        return "ok"

    def balcony(s, part, band, faces, count=1, rail="wall", xfrac=None, parent_is_tower=False):
        """a gallery around a tower-like shaft at the part's level (Opus T2), on any cross-section (round / polygonal):
        - shaft = a slice component <= 35% of the footprint, or any component when the subject is a tall tower / the parent
          is a tower mass; several shafts resolved by the part's photo x; the shaft must continue >= 3 rows above
        - if the band already holds a pod (slice >= 1.5x the shaft's median), only a railing goes on top of the pod
        - else a ring: full 3x3 dilation, r = 2 when the slice is >= 3 across (inner + outer top slabs, wall-post railing on
          the outer edge, upside-down corbel stairs under the outer ring), r = 1 for thin shafts; 2 rows of headroom
        - count = number of shafts when that many exist at the row, otherwise tiers spaced through the band"""
        occ = s.occ; ys = np.nonzero(occ.any(axis=(0, 2)))[0]
        if not len(ys): return 0, "empty"
        y_lo, y_hi = int(ys.min()), int(ys.max()); Hh = y_hi - y_lo + 1
        foot = occ.any(axis=1); fa = max(1, int(foot.sum())); fx, fz = np.nonzero(foot)
        tall = Hh >= 2.0 * max(np.ptp(fx) + 1, np.ptp(fz) + 1)
        K = np.ones((3, 3), bool); lo, hi = band
        r0, r1 = max(y_lo + 2, int(y_lo + lo * Hh)), min(y_hi - 4, int(y_lo + hi * Hh))
        if r1 < r0: return 0, "band_out_of_range"
        def shafts_at(y):
            lab, nl = ndimage.label(occ[:, y, :], K)
            if not nl: return lab, []
            sz = np.bincount(lab.ravel())[1:]
            ts = [i + 1 for i in np.argsort(-sz) if (sz[i] <= 0.35 * fa or tall or parent_is_tower)]
            if xfrac is not None and len(ts) > 1:
                Wx = max(1, occ.shape[0] - 1); ts.sort(key=lambda t: abs(np.nonzero(lab == t)[0].mean() / Wx - xfrac))
            return lab, ts
        # the shaft's slice size per row of the band (the chosen shaft = the first candidate at the band centre)
        yc = (r0 + r1) // 2; lab_c, ts_c = shafts_at(yc)
        if not ts_c: return 0, "no_shaft"
        multi = len(ts_c) >= count > 1
        cx, cz = [float(v.mean()) for v in np.nonzero(lab_c == ts_c[0])]
        sizes = {}
        for y in range(r0, r1 + 1):
            lab, nl = ndimage.label(occ[:, y, :], K); i = lab[int(round(cx)), int(round(cz))] if occ[int(round(cx)), y, int(round(cz))] else 0
            if i: sizes[y] = int((lab == i).sum())
        if not sizes: return 0, "no_shaft"
        med = float(np.median(list(sizes.values())))
        pods = [y for y, v in sizes.items() if v >= 1.5 * med]
        tiers = [yc] if multi else ([int(round(r0 + (k + 0.5) * (r1 - r0) / max(1, count))) for k in range(max(1, count))])
        n = 0
        for yt in tiers:
            if pods:   # the mesh already has the gallery: a railing on top of the pod
                ytop = max(y for y in pods if y <= max(pods)); ytop = max(pods)
                y = ytop + 1
                lab, ts = shafts_at(ytop); i = lab[int(round(cx)), int(round(cz))] if occ[int(round(cx)), ytop, int(round(cz))] else (ts[0] if ts else 0)
                if not i or y >= s.H: continue
                sl = lab == i; outer = sl & ~ndimage.binary_erosion(sl, K)
                added = []
                for x, z in zip(*np.nonzero(outer)):
                    p = (int(x), y, int(z))
                    if occ[p] or p in s.own: continue
                    occ[p] = True; s.own[p] = part; added.append(p); s.shapes[p] = {"type": rail}
                if added: n += 1; s.checks.append({"part": part, "type": "balcony", "face": "all", "cut": [], "add": added, "lod": "pod_rail"})
                break
            # choose the narrowest shaft row near the tier with shaft >= 3 rows above
            cand = [y for y in sizes if abs(y - yt) <= max(2, (r1 - r0) // 4) and all(occ[int(round(cx)), y + k, int(round(cz))] for k in (1, 2, 3))]
            if not cand: continue
            y = min(cand, key=lambda y: (sizes[y], abs(y - yt)))
            lab, ts = shafts_at(y); targets = ts[:count] if multi else [lab[int(round(cx)), int(round(cz))]]
            for t in targets:
                if not t: continue
                sl = lab == t; xs, zs = np.nonzero(sl); tcx, tcz = xs.mean(), zs.mean()
                across = min(np.ptp(xs) + 1, np.ptp(zs) + 1); r = 2 if across >= 3 else 1
                d1 = ndimage.binary_dilation(sl, K); dr = ndimage.binary_dilation(sl, K, iterations=r)
                ring = dr & ~sl; outer = dr & ~ndimage.binary_erosion(dr, K) & ~sl
                keep = np.ones_like(ring); fs = set(faces or []) & set(FACES)
                if fs and fs != set(FACES):
                    X, Z = np.meshgrid(np.arange(sl.shape[0]), np.arange(sl.shape[1]), indexing="ij"); keep[:] = False
                    if "front" in fs: keep |= Z >= tcz
                    if "back" in fs: keep |= Z <= tcz
                    if "right" in fs: keep |= X >= tcx
                    if "left" in fs: keep |= X <= tcx
                if y + 2 >= s.H or any(occ[int(x), y + k, int(z)] for x, z in zip(*np.nonzero(ring & keep)) for k in (1, 2)): s.rep["balcony_no_headroom"] += 1; continue
                added = []
                for x, z in zip(*np.nonzero(ring & keep)):
                    p = (int(x), y, int(z))
                    if occ[p] or p in s.own: continue
                    occ[p] = True; s.own[p] = part; added.append(p); s.shapes[p] = {"type": "slab", "align": "top"}
                for x, z in zip(*np.nonzero(outer & keep)):
                    p = (int(x), y + 1, int(z))
                    if not (occ[p] or p in s.own): occ[p] = True; s.own[p] = part; added.append(p); s.shapes[p] = {"type": rail}
                    if r == 2 and y - 1 >= 0:
                        q = (int(x), y - 1, int(z))
                        if not (occ[q] or q in s.own):
                            dx, dz = x - tcx, z - tcz
                            fac = ("west" if dx > 0 else "east") if abs(dx) >= abs(dz) else ("north" if dz > 0 else "south")
                            occ[q] = True; s.own[q] = part; added.append(q); s.shapes[q] = {"type": "stairs", "facing": fac, "half": "top", "shape": "straight"}
                if added:
                    n += 1; s.checks.append({"part": part, "type": "balcony", "face": "all", "cut": [], "add": added, "lod": f"ring{r}"})
        return n, "ok" if n else "nothing_added"

# ------------------------------------------------------------------ main
def drop_orphans(S_, occ_in, max_cells=8):
    """v2: a stamp can leave a few cells cut off from the body (a rim cell outside a set-back glass band, a sliver between
    two openings). Components of <= max_cells that were part of the main body before stamping are removed; pieces that
    were already separate in the mesh (lanterns, flyers) are left alone."""
    from scipy import ndimage
    lab0, k0 = ndimage.label(occ_in)
    if not k0: return 0
    sz0 = np.bincount(lab0.ravel()); sz0[0] = 0; main0 = int(sz0.argmax())
    lab, k = ndimage.label(S_.occ)
    if k <= 1: return 0
    sz = np.bincount(lab.ravel()); sz[0] = 0; n = 0
    for c in np.nonzero((sz > 0) & (sz <= max_cells))[0]:
        cells = np.argwhere(lab == c)
        thin = lambda q: (S_.shapes.get(q) or {}).get("type") in ("rod", "wall", "fence", "chain", "bars", "cross")
        if all(lab0[tuple(q)] == main0 and not thin(tuple(q)) for q in cells):   # never a finial rod / cross tip
            for q in map(tuple, cells): S_.occ[q] = False; S_.own.pop(q, None); S_.shapes.pop(q, None); n += 1
    return n

# ------------------------------------------------------------------ symmetric opening layout
SYM_MIN = TV.SYM_MIN     # occupancy mirror share (1-cell tolerance) that makes the building's own massing symmetric
SYM_MATCH = 0.3          # IoU of an opening with the mirror of one on the other side (or across the centre line): same opening

mirror_axis = TV.mirror_axis   # the building's own mirror plane (shared with roof_revolve's tower pairing)

def part_symmetric(p, P):
    """a part takes a mirrored layout when the parts list says so: its own layout / field `symmetric`, else the building's
    left-right symmetry ("bilateral" / "near"); an explicit False or an "asymmetric" building never does"""
    lay = p.get("layout") or {}
    for v in (lay.get("symmetric"), p.get("symmetric")):
        if v is not None: return bool(v)
    return (P or {}).get("symmetry") in ("bilateral", "near")

def _a_mirror(F, ax, m, a0, w):
    """face column range [a0, a0 + w) mirrored about the world plane m on axis ax, for a face whose a runs along ax"""
    c = lambda a: F.xyz(a, 0, 0)[ax]
    s = c(1) - c(0); lo = (m - c(a0 + w - 1) - c(0)) / s; hi = (m - c(a0) - c(0)) / s
    return int(round(min(lo, hi)))

def _fits(S, a0, w, b0, h):
    return a0 >= 0 and b0 >= 0 and a0 + w <= S.shape[0] and b0 + h <= S.shape[1] and not (S[a0:a0 + w, b0:b0 + h] < 0).any()

def _box_of(o): return (o["a0"], o["a0"] + o["w"], o["b0"], o["b0"] + o["h"])

def _pairs(L, M, same=False):
    """deterministic greedy matching of boxes L to boxes M by IoU >= SYM_MATCH (best first, ties by index); same=True matches a
    list against its own mirror images (each opening at most once, never with itself)"""
    cand = []
    for i, a in enumerate(L):
        for j, b in enumerate(M):
            if same and j <= i: continue
            iou = _iou(a, b)[0]
            if iou >= SYM_MATCH: cand.append((-iou, i, j))
    cand.sort(); ui, uj, out = set(), set(), []
    for _, i, j in cand:
        if i in ui or j in uj or (same and (i in uj or j in ui)): continue
        ui.add(i); uj.add(j); out.append((i, j))
    return out

def symmetrise_openings(openings, oparts, P, S_, infos, occ, used, cap, rep):
    """one shared opening layout per symmetric part (part_symmetric) on a building whose own massing mirrors (mirror_axis):
    - mirror-pair faces (right / left for an x mirror, front / back for z): the stronger face (more detected boxes, then larger
      detected area, then face order) is the master; a matched pair takes the master's box on both faces, an opening seen on one
      side only is copied to the other where that wall exists (cap permitting)
    - self-mirrored faces (front / back for an x mirror): openings are paired across the centre line and the partner snaps to
      the exact mirror of the left-most one; an unpaired one gets a mirrored copy where the wall exists, a centred one is centred
    A detected opening is replaced only by its reconciled partner; when the part's count cap blocks the mirror copy of an unpaired
    opening, that opening is dropped instead, so the layout stays symmetric within the count. Returns the part ids it handled."""
    mx = mirror_axis(occ)                     # an explicit part flag wins over the building's "asymmetric" (part_symmetric)
    if mx is None: return set()
    ax, m, share = mx; rep[f"sym_axis_{'xz'[ax // 2]}_pct"] = int(round(100 * share))
    pair = ("right", "left") if ax == 0 else ("front", "back")
    selfs = ("front", "back") if ax == 0 else ("right", "left")
    handled = set()
    for p in sorted(oparts, key=lambda q: q["id"]):
        if not part_symmetric(p, P): continue
        pid = p["id"]; mine = [o for o in openings if o.get("part") == pid]
        if not mine: continue
        handled.add(pid); drop = []
        if int(p.get("count", 1) or 1) == 1:      # a single feature (rose, portal): never copied or dropped; centred when near the axis
            _centre_single(openings, pid, selfs, ax, m, S_, infos, rep); continue
        room = lambda: used[pid] < SYM_CAP * cap[pid]   # mirror copies may double a part's detection cap, never more
        # ---- mirror-pair faces
        f1, f2 = pair; L1 = [o for o in mine if o["face"] == f1]; L2 = [o for o in mine if o["face"] == f2]
        if L1 or L2:
            key = lambda L, f: (len([o for o in L if o.get("src") == "det"]), sum(o["w"] * o["h"] for o in L), f == pair[0])
            (fs, Ls), (fw, Lw) = sorted(((f1, L1), (f2, L2)), key=lambda t: key(t[1], t[0]), reverse=True)
            A = S_.faces[fw].A; Sw = infos[fw].S; Ss = infos[fs].S
            mir = lambda o: A - (o["a0"] + o["w"])                    # pair faces' a axes run opposite ways: z (x) unchanged
            Mw = [(mir(o), mir(o) + o["w"], o["b0"], o["b0"] + o["h"]) for o in Lw]   # weak boxes in master coordinates
            prs = _pairs([_box_of(o) for o in Ls], Mw); ps = {i for i, _ in prs}; pw = {j for _, j in prs}
            for i, j in prs:                                          # matched: the weak side takes the master's box
                o, q = Ls[i], Lw[j]; a0 = mir(o)
                if _fits(Sw, a0, o["w"], o["b0"], o["h"]):
                    q.update(a0=a0, w=o["w"], h=o["h"], b0=o["b0"], src="sym_pair", orig=None); rep[f"sym_paired:{pid}"] += 1
            for i, o in enumerate(Ls):                                # master only: copy across
                if i in ps: continue
                a0 = mir(o)
                if not _fits(Sw, a0, o["w"], o["b0"], o["h"]): rep[f"sym_nowall:{pid}"] += 1; continue
                if not room(): drop.append(o); rep[f"sym_capped_dropped:{pid}"] += 1; continue
                openings.append(dict(o, face=fw, a0=a0, src="mirror", orig=None)); used[pid] += 1; rep[f"mirrored:{pid}"] += 1
            for j, q in enumerate(Lw):                                # weak only: copy to the master side
                if j in pw: continue
                a0 = mir(q)
                if not _fits(Ss, a0, q["w"], q["b0"], q["h"]): rep[f"sym_nowall:{pid}"] += 1; continue
                if not room(): drop.append(q); rep[f"sym_capped_dropped:{pid}"] += 1; continue
                openings.append(dict(q, face=fs, a0=a0, src="mirror", orig=None)); used[pid] += 1; rep[f"mirrored:{pid}"] += 1
        # ---- self-mirrored faces
        for f in selfs:
            L = sorted([o for o in openings if o.get("part") == pid and o["face"] == f and not any(o is d for d in drop)], key=lambda o: (o["a0"], o["b0"]))
            if not L: continue
            F = S_.faces[f]; S = infos[f].S
            Mb = [(_a_mirror(F, ax, m, o["a0"], o["w"]), _a_mirror(F, ax, m, o["a0"], o["w"]) + o["w"], o["b0"], o["b0"] + o["h"]) for o in L]
            done = set()
            for i, o in enumerate(L):                                 # a centred opening (its mirror overlaps itself): centre it
                if _iou(_box_of(o), Mb[i])[0] < 0.5: continue
                w0 = o["w"]   # odd width on an even-width mass (or the reverse) cannot sit on the centre line: one narrower (>= 3) else wider
                for w in (w0, w0 - 1 if w0 - 1 >= 3 else w0 + 1):
                    hit = [a for a in range(o["a0"] - 2, o["a0"] + 3) if _a_mirror(F, ax, m, a, w) == a and _fits(S, a, w, o["b0"], o["h"])]
                    if hit:
                        a0 = min(hit, key=lambda a: (abs(a - o["a0"]), a))
                        if (a0, w) != (o["a0"], w0): o.update(a0=a0, w=w, src="sym_centre", orig=None); rep[f"sym_centred:{pid}"] += 1
                        done.add(i); break
            rest = [i for i in range(len(L)) if i not in done]
            prs = _pairs([_box_of(L[i]) for i in rest], [Mb[i] for i in rest], same=True)
            for i, j in prs:
                o, q = L[rest[i]], L[rest[j]]; done |= {rest[i], rest[j]}
                if (q["a0"], q["b0"]) < (o["a0"], o["b0"]): o, q = q, o   # the left-most one is the master
                a0 = _a_mirror(F, ax, m, o["a0"], o["w"])
                if _fits(S, a0, o["w"], o["b0"], o["h"]):
                    q.update(a0=a0, w=o["w"], h=o["h"], b0=o["b0"], src="sym_pair", orig=None); rep[f"sym_paired:{pid}"] += 1
            for i in range(len(L)):
                if i in done: continue
                o = L[i]; a0 = _a_mirror(F, ax, m, o["a0"], o["w"])
                if not _fits(S, a0, o["w"], o["b0"], o["h"]): rep[f"sym_nowall:{pid}"] += 1; continue
                if not room(): drop.append(o); rep[f"sym_capped_dropped:{pid}"] += 1; continue
                openings.append(dict(o, a0=a0, src="mirror", orig=None)); used[pid] += 1; rep[f"mirrored:{pid}"] += 1
        for o in drop:                        # the part's count is full: an opening that cannot get its mirror is not kept alone
            for k_, q in enumerate(openings):
                if q is o: openings.pop(k_); used[pid] -= 1; break
    for o in openings:                        # reconciled boxes keep a detection of their own (the legacy cut on a curved wall)
        if o.get("part") in handled and o.get("orig") is None and o.get("src") in ("mirror", "sym_pair", "sym_centre"):
            o["orig"] = _orig_for(S_, infos, o); rep["sym_orig_rebuilt"] += 1
    return handled

SYM_CAP = 2         # a symmetric part's mirror copies may take its opening count up to this multiple of its detection cap
SINGLE_NEAR = 0.25  # a single feature within this share of the half-width from the axis is centred on it

def _centre_single(openings, pid, selfs, ax, m, S_, infos, rep):
    """count-1 part on a self-mirrored face: snap onto the mirror line when its centre is within SINGLE_NEAR of the half-width,
    adjusting the width by one when parity requires (as for centred openings in symmetrise_openings)"""
    for o in openings:
        if o.get("part") != pid or o["face"] not in selfs: continue
        F = S_.faces[o["face"]]; S = infos[o["face"]].S; cols = np.nonzero((S >= 0).any(1))[0]
        if not len(cols): continue
        half = (cols.max() - cols.min() + 1) / 2.0; c = o["a0"] + o["w"] / 2.0
        axis_a = (_a_mirror(F, ax, m, o["a0"], o["w"]) + o["w"] / 2.0 + c) / 2.0
        if abs(c - axis_a) > SINGLE_NEAR * half: continue
        w0 = o["w"]
        for w in (w0, w0 - 1 if w0 - 1 >= 3 else w0 + 1):
            hit = [a for a in range(int(axis_a - w / 2.0) - 2, int(axis_a - w / 2.0) + 3) if _a_mirror(F, ax, m, a, w) == a and _fits(S, a, w, o["b0"], o["h"])]
            if hit:
                a0 = min(hit, key=lambda a: (abs(a - o["a0"]), a))
                if (a0, w) != (o["a0"], w0): o.update(a0=a0, w=w, src="sym_centre", orig=None); rep[f"sym_centred:{pid}"] += 1
                break

def _orig_for(S_, infos, o):
    """a feature_detect-style detection for a reconciled opening box (face, a0, w, b0, h): the rect at the local wall plane
    (median surface over the box), the inverse of stamp_generic.ab_range, with the source's kind / arch / ring / colour"""
    F = S_.faces[o["face"]]; S = infos[o["face"]].S; W, D = F.W, F.D; a0, w, b0, h = o["a0"], o["w"], o["b0"], o["h"]
    sv = S[max(0, a0):a0 + w, max(0, b0):b0 + h]; sv = sv[sv >= 0]; nn = int(np.median(sv)) if len(sv) else 0
    a1 = a0 + w - 1
    u, plane = {"front": ([a0, a1], nn), "back": ([W - 1 - a1, W - 1 - a0], D - 1 - nn),
                "right": ([D - 1 - a1, D - 1 - a0], nn), "left": ([a0, a1], W - 1 - nn)}[o["face"]]
    base = dict((o.get("orig") or {})) or {"kind": o.get("kind", "window"), "arch": o.get("arch", False), "round": o.get("round", False),
                                           "ring": {"dE": o.get("ring_dE", 0.0)}, "colour": o.get("colour")}
    return dict(base, out=list(OUT[o["face"]]), rect={"axis": AXIS[o["face"]], "plane": int(plane), "u": [int(u[0]), int(u[1])], "y": [int(b0), int(b0 + h - 1)]},
                w=int(w), h=int(h), cells=None)

# ------------------------------------------------------------------ runtime acceptance guard (D3 / D6 at stamp time)
GUARD_D3_PCT = 3.0      # net cell change of one template, % of the subject's cells (acceptance D3)
GUARD_D6_PTS = 5.0      # mirror mismatch of its cells over the subject's own, points (acceptance D6) ...
GUARD_D6_MIN = 100      # ... measured from this many cells (below, one off-by-one cell is several points)
OPENING_FOLLOWERS = ("opening_trim", "arcade_trim")   # their cells line the detected openings: those outlines set the baseline

def _snapshot(S_):
    """everything a template can change on the stamper (the occupancy is restored in place: the faces hold views of it)"""
    cv = S_.cv
    return {"occ": S_.occ.copy(), "own": dict(S_.own), "shapes": dict(S_.shapes), "soft": dict(S_.soft), "writer": dict(cv.writer),
            "role": dict(cv.role), "layer": dict(cv.layer), "protect": set(cv.protect), "checks": len(S_.checks), "feats": len(S_.feats),
            "slots": len(S_.finial_slots), "cuts": set(S_.cuts)}

def _restore(S_, sn):
    cv = S_.cv
    S_.occ[...] = sn["occ"]
    for attr, key in (("own", "own"), ("shapes", "shapes"), ("soft", "soft")):
        d = getattr(S_, attr); d.clear(); d.update(sn[key])
    for attr in ("writer", "role", "layer"):
        d = getattr(cv, attr); d.clear(); d.update(sn[attr])
    cv.protect.clear(); cv.protect.update(sn["protect"]); S_.cuts.clear(); S_.cuts.update(sn["cuts"])
    del S_.checks[sn["checks"]:]; del S_.feats[sn["feats"]:]; del S_.finial_slots[sn["slots"]:]

def _mirror_share(cells, ax, m, shape):
    """share of cells whose mirror (c -> m - c on axis ax) lands within one cell of a cell (accept_checks._sym)"""
    if not cells: return 1.0
    idx = np.array(sorted(cells)); mask = np.zeros(shape, bool); mask[tuple(idx.T)] = True
    dil = ndimage.binary_dilation(mask, np.ones((3, 3, 3), bool))
    q = idx.copy(); q[:, ax] = m - q[:, ax]; ok = (q[:, ax] >= 0) & (q[:, ax] < shape[ax]); hit = np.zeros(len(q), bool)
    hit[ok] = dil[tuple(q[ok].T)]; return float(hit.mean())

def _opening_outlines(S_):
    """world cells one outside each stamped opening's box (sill / head rows, jamb columns) at its wall plane"""
    out = set()
    for o in S_.stamped:
        if not o.get("rows"): continue
        F = S_.faces[o["face"]]; S = F.surf(); a0, w, b0, h = o["a0"], o["w"], o["b0"], o["h"]
        ring = [(a, b0 - 1) for a in range(a0, a0 + w)] + [(a, b0 + h) for a in range(a0, a0 + w)] +                [(a0 - 1, b) for b in range(b0, b0 + h)] + [(a0 + w, b) for b in range(b0, b0 + h)]
        for a, b in ring:
            if 0 <= a < F.A and 0 <= b < F.B and S[a, b] >= 0: out.add(tuple(int(c) for c in F.xyz(a, b, int(S[a, b]))))
    return out

ROOF_REFITS = ("roof_skin", "roof_revolve")   # they live on the roof surface: that surface's own symmetry is their baseline

def roof_surface(occ, ymin):
    """the sky-exposed top cell of every column above ymin (where roof refits act)"""
    top = TV.column_top(occ); top[:, :max(0, ymin), :] = False
    return {tuple(int(c) for c in q) for q in np.argwhere(top & occ)}

def _guard(name, S_, o0, n0, ch, ctx=None, feats0=0):
    """runtime acceptance checks for one template's output; returns a reason to roll it back, or None.
    D3: |net cell change| <= GUARD_D3_PCT of the subject. D6 (symmetric subject, >= GUARD_D6_MIN live cells): the cells' mirror
    mismatch minus a like-for-like baseline <= GUARD_D6_PTS. Baseline: the subject's own mismatch; for opening followers the
    openings' outlines; for roof refits the roof surface. A template whose parts the list does not call symmetric is not held to
    D6 (a base under a one-sided porch); window_grid's photo-placed strips are left out (as accept_checks D6)."""
    ctx = ctx or {}
    d = int(S_.occ.sum()) - n0
    lim = TV.D3_LIMIT.get(name, GUARD_D3_PCT)
    if abs(d) > lim / 100.0 * max(1, n0): return f"D3 net {d:+d} cells = {100.0 * abs(d) / max(1, n0):.1f}% of {n0}"
    tried = TV.tried(name, ctx, S_) if ctx.get("plist") is not None else set()
    byid = {p["id"]: p for p in ctx.get("plist") or []}
    if tried and not any(part_symmetric(byid[t], ctx.get("P")) for t in tried if t in byid): return None
    live = {q for q in ch if S_.occ[q]}
    if name == "window_grid":
        strip = {tuple(c) for f in S_.feats[feats0:] if f.get("template") == "window_grid" and f.get("lod") == "strip" for c in f.get("glass_cells") or []}
        live = {q for q in live if not any((q[0] + a, q[1], q[2] + b) in strip for a in (-1, 0, 1) for b in (-1, 0, 1))}
    if len(live) < GUARD_D6_MIN: return None
    mx = TV.mirror_axis(o0, prefer=0)                 # left-right first, as D6 and the parts list's symmetry
    if mx is None: return None
    ax, m, share = mx; base = 1.0 - share
    if name in OPENING_FOLLOWERS: base = max(base, 1.0 - _mirror_share(_opening_outlines(S_), ax, m, S_.occ.shape))
    if name in ROOF_REFITS: base = max(base, 1.0 - _mirror_share(roof_surface(o0, int(ctx.get("roof_ymin", 0))), ax, m, S_.occ.shape))
    # an added cell whose mirror already stood before the template restores symmetry (a symmetric-hull pad opposite a minaret)
    comp = set()
    for q in live:
        if o0[q]: continue
        r_ = list(q); r_[ax] = m - r_[ax]
        if 0 <= r_[ax] < o0.shape[ax] and o0[tuple(r_)]: comp.add(q)
    rest = live - comp
    pts = 100.0 * ((1.0 - _mirror_share(rest, ax, m, S_.occ.shape)) * len(rest) / len(live) - base)
    return f"D6 mirror mismatch {pts:.1f} pts over baseline" if pts > GUARD_D6_PTS else None

def stamp(occ, features, parts=None, log=print, glass_hex=None, door_hex=None):
    from . import parts_list as PL
    occ = occ.copy(); occ_in = occ.copy(); S_ = Stamper(occ); rep = S_.rep
    P = parts or {}; plist = list(PL.iter_parts(P)) if not P.get("organic") else []
    infos = {nm: FaceInfo(S_.faces[nm]) for nm in FACES}
    S_.S0 = {nm: infos[nm].S.copy() for nm in FACES}     # surface before any opening is cut (flyer profiles read this)
    # detections in face coordinates
    dets, others = [], []
    for f in features:
        r = f.get("rect"); out = tuple(f.get("out", (0, 0, 0)))
        if not r or f.get("kind") not in OPENING_KINDS or out not in SG.FACE_OF_OUT: others.append(f); continue
        face = SG.FACE_OF_OUT[out]; F = S_.faces[face]
        a0, a1, b0, b1, _ = SG.ab_range(F, r)
        dets.append({"face": face, "a0": int(a0), "b0": int(b0), "w": int(a1 - a0), "h": int(b1 - b0), "kind": f["kind"],
                     "arch": bool(f.get("arch")), "round": bool(f.get("round")), "ring_dE": float((f.get("ring") or {}).get("dE") or 0),
                     "colour": f.get("colour"), "src": "det", "orig": f})
    b_wall = global_wall(infos)
    xs, ys, zs = np.nonzero(occ); tower_subject = (np.ptp(ys) + 1) >= 2.0 * max(np.ptp(xs) + 1, np.ptp(zs) + 1) if len(xs) else False
    for o in dets:
        fi = infos[o["face"]]; o["bf"] = fi.hf(o["b0"])
    dets = _merge_dets(dets)
    for o in dets:   # a merged box: its legacy / check rectangle is the merged one, not the larger part's (Opus bug 4)
        if o.get("merged", 1) > 1 and o.get("orig") and (o["orig"].get("rect") or {}).get("axis"):
            F = S_.faces[o["face"]]; r = dict(o["orig"]["rect"])
            p0 = F.xyz(o["a0"], o["b0"], 0); p1 = F.xyz(o["a0"] + o["w"] - 1, o["b0"] + o["h"] - 1, 0)
            ui = 2 if r["axis"] == "x" else 0
            r["u"] = [int(min(p0[ui], p1[ui])), int(max(p0[ui], p1[ui]))]; r["y"] = [int(min(p0[1], p1[1])), int(max(p0[1], p1[1]))]
            o["orig"] = dict(o["orig"], rect=r, cells=None, w=o["w"], h=o["h"])
    for o in dets:
        fi = infos[o["face"]]; o["hf"] = fi.hf(o["b0"] + o["h"] / 2.0); o["bf"] = fi.hf(o["b0"])
        o["on_tower"] = _on_tower(o, fi, b_wall, tower_subject)
    oparts = [p for p in plist if p["type"] in ST.OPENING_TYPES]
    cap = {p["id"]: math.ceil(p["count"] * CAP) for p in oparts}; used = collections.Counter()
    pairs = []
    for i, o in enumerate(dets):
        if o["w"] * o["h"] <= 2 and not (o["ring_dE"] >= 8 or o["arch"]): continue   # a 1-2 cell box needs contrast evidence
        for p in oparts:
            sc = compat(o, p, PL)
            if sc is not None and sc >= CLAIM_MIN: pairs.append((sc, i, p["id"]))
    tiny = lambda i: dets[i]["w"] * dets[i]["h"] <= 2
    claimed = _assign(dets, pairs, oparts, cap, used, tiny)   # optimal assignment, big boxes first, tiny boxes fill leftover slots
    byid = {p["id"]: p for p in plist}
    # size outliers: a claim more than 3x the median area of its part's claims (a shadow / bay box, not the opening)
    for pid in set(claimed.values()):
        idx = [i for i, q in claimed.items() if q == pid]
        if len(idx) < 3: continue
        big = [dets[i]["w"] * dets[i]["h"] for i in idx if not tiny(i)] or [dets[i]["w"] * dets[i]["h"] for i in idx]
        med = float(np.median(big))
        for i in idx:
            if dets[i]["w"] * dets[i]["h"] > 3 * max(med, 4): claimed.pop(i); rep["unclaimed_outlier"] += 1
    openings = []
    for i, o in enumerate(dets):
        if i in claimed:
            p = byid[claimed[i]]; o.update(part=p["id"], type=p["type"], lights=(p.get("layout") or {}).get("lights"))
            openings.append(o); rep[f"claimed:{p['id']}"] += 1
        elif min(o["w"], o["h"]) >= 2 and o["w"] * o["h"] <= 24 and (o["ring_dE"] >= 12 or o["arch"]):
            t = "opening.round" if o["round"] else ("door" if (o["kind"] == "door" and o["bf"] <= 0.12) else ("opening.lancet" if (o["arch"] and o["h"] >= 1.5 * o["w"]) else "opening.rect"))
            o.update(part=None, type=t); openings.append(o); rep["kept_unlisted"] += 1
        else:
            rep["dropped_speckle"] += 1
    # rows: shared size + sill per (part, face); fill regular gaps
    groups = collections.defaultdict(list)
    for o in openings:
        if o["part"]: groups[(o["part"], o["face"])].append(o)
    for (pid, face), os_ in groups.items():
        if byid[pid]["type"] not in SIZED_TYPES: continue
        bands = collections.defaultdict(list)
        for o in os_: bands[min(bands, key=lambda b: abs(b - o["b0"])) if bands and min(abs(b - o["b0"]) for b in bands) <= 2 else o["b0"]].append(o)
        for _, row in bands.items():
            if len(row) < 2: size_row(row, face, infos, byid[pid], rep); continue
            w = int(np.median([o["w"] for o in row])); h = int(np.median([o["h"] for o in row])); b0 = int(np.median([o["b0"] for o in row]))
            for o in row:
                if abs(o["w"] - w) <= 2 and abs(o["h"] - h) <= 3:
                    o["a0"] += (o["w"] - w) // 2; o.update(w=w, h=h, b0=b0); rep["row_snapped"] += 1
            row.sort(key=lambda o: o["a0"]); cs = [o["a0"] + o["w"] / 2 for o in row]; dif = np.diff(cs); fills = []
            if len(row) >= 3:
                per = float(np.median(dif))
                if per >= w + 1:
                    for k, dd in enumerate(dif):
                        m = int(round(dd / per))
                        if m >= 2 and abs(dd - m * per) <= 0.25 * per:
                            for t in range(1, m):
                                if used[pid] >= cap[pid]: break
                                a0 = int(round(cs[k] + t * per - w / 2.0))
                                S = infos[face].S
                                if a0 < 0 or a0 + w > S.shape[0] or (S[a0:a0 + w, b0:b0 + h] < 0).any(): continue
                                fill = dict(row[0], a0=a0, src="row_fill", orig=None); openings.append(fill); fills.append(fill); used[pid] += 1; rep["row_filled"] += 1
            size_row(row + fills, face, infos, byid[pid], rep)
    seen_ = set(); dd = []   # bay-grid snapping can land two detections on one bay: keep one
    for o in openings:
        key = (o["face"], o["a0"], o["b0"])
        if key in seen_ and o.get("part"): rep["dedup_same_bay"] += 1; used[o["part"]] -= 1; continue
        seen_.add(key); dd.append(o)
    openings[:] = dd
    # symmetry: parts the parts list marks symmetric get one shared layout on mirrored faces; others keep right <-> left fill-in
    sym_done = symmetrise_openings(openings, oparts, P, S_, infos, occ, used, cap, rep)
    for p in oparts:
        if p["id"] in sym_done: continue
        fs = set(p.get("faces") or [])
        if not {"right", "left"} <= fs: continue
        cnt = {f: [o for o in openings if o["part"] == p["id"] and o["face"] == f] for f in ("right", "left")}
        strong, weak = ("right", "left") if len(cnt["right"]) >= len(cnt["left"]) else ("left", "right")
        if not cnt[strong] or len(cnt[weak]) >= 0.5 * len(cnt[strong]): continue
        Fw = S_.faces[weak]; Sw = infos[weak].S; A = Fw.A
        for o in cnt[strong]:
            a0 = A - (o["a0"] + o["w"])
            if a0 < 0 or a0 + o["w"] > A or (Sw[a0:a0 + o["w"], o["b0"]:o["b0"] + o["h"]] < 0).any(): continue
            if any(abs(q["a0"] - a0) < o["w"] and abs(q["b0"] - o["b0"]) < o["h"] for q in cnt[weak]): continue
            if used[p["id"]] >= cap[p["id"]]: rep[f"mirror_capped:{p['id']}"] += 1; break
            openings.append(dict(o, face=weak, a0=a0, src="mirror", orig=None)); used[p["id"]] += 1; rep[f"mirrored:{p['id']}"] += 1
    # glass / door colours from the parts list materials
    for o in openings:
        p = byid.get(o["part"]) or {}
        m = PL.material_of(p) or {}
        if m.get("hex"):
            if o["type"] in ("portal", "door"): o["door_hex"] = m["hex"]
            else: o["glass_hex"] = m["hex"]
        o.setdefault("glass_hex", glass_hex); o.setdefault("door_hex", door_hex)
    # stamp: big openings first, then by area
    pri = {"opening.rose": 0, "opening.round": 0, "portal": 1, "door": 1}
    legacy = []
    for o in sorted(openings, key=lambda o: (pri.get(o["type"], 2), -(o["w"] * o["h"]))):
        ok = S_.stamp_opening(o); o["stamped"] = ok is True
        o["path"] = "v2" if ok is True else (("overlap" if o.get("why") == "overlap" else "skipped") if ok is False else "dropped")
        if ok is None:
            if o.get("orig") is not None and o.get("part"): legacy.append(o["orig"]); rep["legacy_curved"] += 1; o["path"] = "legacy"   # a listed opening on a round wall
            else: rep["dropped_curved_unlisted"] += 1
    # proud / outline parts
    proud_log = collections.Counter()
    rows_by_face = collections.defaultdict(list)
    for o in openings:
        if o.get("stamped"): rows_by_face[o["face"]].append(o)
    def bay_positions(face, wd=1):
        os_ = sorted([o for o in rows_by_face[face] if o["type"] not in ("opening.rose", "opening.round", "portal", "door")], key=lambda o: o["a0"])
        bands = collections.defaultdict(list)
        for o in os_: bands[o["b0"] // 4].append(o)
        best = max(bands.values(), key=len) if bands else []
        if len(best) < 2: return [], None
        best.sort(key=lambda o: o["a0"]); pos = []
        for l, r in zip(best, best[1:]):
            gap0, gap1 = l["a0"] + l["w"], r["a0"]
            if gap1 - gap0 >= wd + 1: pos.append((gap0 + gap1 - wd) // 2)
        per = np.median([r["a0"] - l["a0"] for l, r in zip(best, best[1:])])
        for a in (best[0]["a0"] - int(per - best[0]["w"]) // 2 - wd, best[-1]["a0"] + best[-1]["w"] + int(per - best[-1]["w"]) // 2):
            pos.append(int(a))
        top = max(o["b0"] + o["h"] for o in best)
        return sorted(pos), top
    S_.at(STC.L_ARTIC, "wall")   # v2 bookkeeping for the procedural templates below
    fly = [p for p in plist if p["type"] == "flying_buttress"]
    butt = [p for p in plist if p["type"] in ("buttress",) + (() if "pilaster" in TV.enabled(_opts().stencil_templates) else ("pilaster",))]   # v2 pilaster template takes them
    want_pin = any(p["type"] == "pinnacle" for p in plist) or any("pinnacle" in ((p.get("notes") or "") + (p.get("where") or "")).lower() for p in fly + butt)
    for p in fly:
        capn = math.ceil(p["count"] * CAP); n = 0
        faces = [f for f in p.get("faces") or [] if f in FACES]
        per_face = math.ceil(p["count"] / max(1, len(faces)))
        for face in faces:
            F = S_.faces[face]; pos, _ = bay_positions(face)
            if not pos:   # no bay rhythm: even spacing over the columns that show the aisle/clerestory step
                stepc = [a for a in range(F.A) if S_.step_profile(F, a)]
                if stepc:
                    runs = np.split(np.array(stepc), np.nonzero(np.diff(stepc) > 1)[0] + 1); run = max(runs, key=len)
                    if len(run) >= 6:
                        k = min(per_face, max(1, len(run) // 5))
                        pos = [int(run[0] + (i + 0.5) * len(run) / k) for i in range(k)]
            for a in pos[:per_face + 1]:
                if n >= capn: break
                r = S_.flyer(F, a, p["id"], pinnacle=want_pin); proud_log[f"{p['id']}:{r}"] += 1
                if r == "ok": n += 1
        rep[f"proud:{p['id']}"] = n
    for p in butt:
        capn = math.ceil(p["count"] * CAP); n = 0
        for face in [f for f in p.get("faces") or [] if f in FACES]:
            F = S_.faces[face]; pos, top = bay_positions(face)
            if not pos: proud_log[f"{p['id']}:no_bays"] += 1; continue
            fi = infos[face]
            for a in pos:
                if n >= capn: break
                if not (0 <= a < F.A): continue
                r = S_.pier(F, a, fi.b_lo, min(F.B - 4, top + 1), p["id"], pinnacle=want_pin); proud_log[f"{p['id']}:{r}"] += 1
                if r == "ok": n += 1
        rep[f"proud:{p['id']}"] = n
    S_.at(STC.L_TRIM, "wall")
    for p in plist:
        if p["type"] in ("parapet.battlement", "parapet.balustrade"):
            rep[f"outline:{p['id']}"] = S_.parapet(p["id"], p["type"], math.ceil(p["count"] * CAP))
    gabled = set(); S_.at(STC.L_ARTIC, "wall")
    for p in plist:
        if p["type"] == "gable":
            S_.at(STC.L_ARTIC, "wall")
            mat = PL.material_of(p) or {}; coping = p["id"] if mat.get("name") else None
            body = p.get("parent") or p["id"]
            n = 0
            fl = [f for f in (p.get("faces") or []) if f in FACES]
            if not fl or set(fl) == set(FACES):   # no face: the pair of short sides (gable ends), at most one opposite pair
                wfb = S_.faces["front"].A; wlr = S_.faces["right"].A
                fl = ["front", "back"] if wfb <= wlr else ["right", "left"]
                if (P.get("symmetry") or "") not in ("bilateral", "near"): fl = fl[:1]
            else:
                fl = fl[:1] + ([{"front": "back", "back": "front", "right": "left", "left": "right"}[fl[0]]] if (P.get("symmetry") or "") == "bilateral" else [])
            bx = p.get("photo_box") or (byid.get(p.get("parent")) or {}).get("photo_box"); xr = None
            if isinstance(bx, (list, tuple)) and len(bx) == 4:
                mb = [q["photo_box"] for q in plist if q.get("kind") == "mass" and isinstance(q.get("photo_box"), (list, tuple)) and len(q["photo_box"]) == 4]
                X0, X1 = (min(b_[0] for b_ in mb), max(b_[2] for b_ in mb)) if mb else (0.0, 1.0)
                xs_ = np.nonzero(S_.occ.any(axis=(1, 2)))[0]; W0, W1 = (int(xs_.min()), int(xs_.max())) if len(xs_) else (0, S_.W - 1)
                f0 = (float(bx[0]) - X0) / max(1e-3, X1 - X0); f1 = (float(bx[2]) - X0) / max(1e-3, X1 - X0)
                xr = (W0 + f0 * (W1 - W0), W0 + f1 * (W1 - W0))
            for face in [f for f in fl if f not in gabled]:
                r = S_.gable(S_.faces[face], body, coping_part=coping, style="sloped" if "slop" in ((p.get("notes") or "").lower()) else "stepped", check_id=p["id"], xrange=xr if face == fl[0] else None)
                proud_log[f"{p['id']}:{r}"] += 1
                if r == "ok": n += 1; gabled.add(face)
            rep[f"outline:{p['id']}"] = n
        elif p["type"] == "balcony":
            S_.at(STC.L_ADDON, "deck")
            bx = p.get("photo_box") or (byid.get(p.get("parent")) or {}).get("photo_box")
            xf = None
            if isinstance(bx, (list, tuple)) and len(bx) == 4:
                mb = [q["photo_box"] for q in plist if q.get("kind") == "mass" and isinstance(q.get("photo_box"), (list, tuple)) and len(q["photo_box"]) == 4]
                X0, X1 = (min(b[0] for b in mb), max(b[2] for b in mb)) if mb else (0.0, 1.0)
                xf = min(1.0, max(0.0, ((float(bx[0]) + float(bx[2])) / 2.0 - X0) / max(1e-3, X1 - X0)))   # relative to the subject's span
            par = byid.get(p.get("parent")) or {}
            n, why = S_.balcony(p["id"], PL.level_of(p), p.get("faces"), count=p.get("count", 1), xfrac=xf, parent_is_tower=par.get("type") == "tower")
            proud_log[f"{p['id']}:{why}"] += 1; rep[f"proud:{p['id']}"] = n
    for p in plist:
        if p["type"] in ("pilaster", "string_course", "proud.box", "dormer") and not rep.get(f"proud:{p['id']}"):
            rep[f"not_built:{p['id']}:{p['type']}"] += 1
        if p["type"] in ("gable", "balcony") and not rep.get(f"outline:{p['id']}") and not rep.get(f"proud:{p['id']}"):
            rep[f"not_built:{p['id']}:{p['type']}"] += 1
    # stencil v2 Tier-1 templates (templates_v2.py)
    v2_cells = {}
    ctx = {"infos": infos, "b_wall": b_wall, "roof_ymin": int(0.5 * b_wall), "plist": plist, "P": P}
    opts = _opts(); on = TV.enabled(opts.stencil_templates)
    for name, fn in TV.REGISTRY.items():
        if name not in on: rep[f"v2_skipped:{name}"] += 1; continue
        full = _snapshot(S_); o0 = full["occ"]; snap = (full["shapes"], full["soft"], full["writer"], full["role"])
        n0 = int(S_.occ.sum()); r = fn(S_, ctx)
        ch = {tuple(int(c) for c in q) for q in np.argwhere(o0 != S_.occ)}
        for d0, d1 in zip(snap, (S_.shapes, S_.soft, S_.cv.writer, S_.cv.role)):
            ch |= {q for q, v in d1.items() if d0.get(q) != v}
        why = _guard(name, S_, o0, n0, ch, ctx, full["feats"]) if (opts.stencil_guard and ch) else None
        if why:   # runtime acceptance guard: a misfire is undone on this subject, not shipped
            _restore(S_, full); ch = set(); rep[f"v2_guard:{name}:{why.split(' ')[0]}"] += 1
            r = dict(r or {}, n=0, guard=why)
        if r and r.get("n"):
            rep[f"v2:{name}:{r.get('lod', '')}"] += int(r["n"]); rep[f"v2_docc:{name}"] += int(S_.occ.sum()) - n0
        v2_cells[name] = {"cells": [[*q, S_.cv.writer.get(q) or S_.own.get(q), S_.shapes.get(q) or S_.soft.get(q), bool(S_.occ[q])]
                                    for q in sorted(ch)], "tried": sorted(TV.tried(name, ctx, S_)), "hit": [] if why else list((r or {}).get("hit") or []),
                          "resolvable": (r or {}).get("resolvable"), "guard": why, "result": {k: v for k, v in (r or {}).items() if isinstance(v, (int, float, str))}}
    n_orph = drop_orphans(S_, occ_in)
    if n_orph: rep["v2_orphans_dropped"] += n_orph
    # legacy depth-1 cut for openings on curved walls (round towers): the previous behaviour, unowned
    occ2 = S_.occ; feats2 = list(others) + S_.feats
    if legacy:
        occ2, lrep, lfeats = SG.stamp(occ2, legacy, {}, log=lambda *a, **k: None)
        feats2 += [f for f in lfeats if f.get("rect")]
        for k, v in lrep["counts"].items(): rep[f"legacy:{k}"] += v
    counts = dict(rep); counts.update({f"proud_log:{k}": v for k, v in proud_log.items()})
    log("stamp_v2", json.dumps(counts))
    ops = [{k: o.get(k) for k in ("face", "a0", "b0", "w", "h", "type", "part", "src", "stamped", "path")} for o in openings]
    shapes_out = dict(S_.shapes)
    for p, sd in S_.soft.items():
        if p not in shapes_out and occ2[p]: shapes_out[p] = dict(sd, soft=True)   # soft: only where shape_fit left a full block
    return occ2, {"counts": counts, "parts": [], "checks": S_.checks, "openings": ops, "stencil_path": "v2",
                  "canvas": dict(S_.cv.log, breakdown=dict(S_.cv.clog.most_common(12))), "v2_cells": v2_cells}, feats2, S_.own, shapes_out, (dict(S_.cv.role))
