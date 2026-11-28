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
import stamp_generic as SG, stamp_templates as ST

FACES = ("front", "back", "right", "left")
AXIS = {"front": "z", "back": "z", "right": "x", "left": "x"}
OUT = {"front": (0, 0, 1), "back": (0, 0, -1), "right": (1, 0, 0), "left": (-1, 0, 0)}
INWARD = {"front": "north", "back": "south", "right": "west", "left": "east"}   # stairs facing = tall back toward the wall
OPENING_KINDS = ("window", "door", "arcade", "arch", "open_arch")
CAP = 1.25
CLAIM_MIN = -0.5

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

# ------------------------------------------------------------------ stamping helpers
class Stamper:
    def __init__(s, occ):
        s.occ = occ; s.W, s.H, s.D = occ.shape
        s.faces = {nm: SG.Face(occ, nm) for nm in FACES}
        s.own = {}; s.shapes = {}; s.checks = []; s.feats = []
        s.rep = collections.Counter()
    def owned_any(s, F, cells_abn):
        return any(F.xyz(a, b, n) in s.own for a, b, n in cells_abn)
    def set_cell(s, F, a, b, n, part):
        if not (0 <= a < F.A and 0 <= b < F.B and 0 <= n < F.N): return None
        p = tuple(int(c) for c in F.xyz(a, b, n))
        if not F.V[a, b, n]: F.V[a, b, n] = True
        s.own[p] = part; return p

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
        live = P >= 0; near = live & (np.abs(P - ref) <= 2)
        if near.sum() < 0.6 * max(1, live.sum()) or not all(S[a, b] >= 0 for a, b in cut): return None   # curved / broken: legacy
        if s.owned_any(F, [(a, b, n) for a, b in allc for n in range(max(0, ref - 4), min(F.N, ref + 3))]):
            s.rep["skipped:owned"] += 1; return False
        # flatten the patch to the local plane (DEPTH relative to a flat wall, not to mesh bumps)
        fm = np.zeros((F.A, F.B), bool); fm[pa0:pa1, pb0:pb1] = near
        F.flat(fm, ref)
        glass, door, cut_cells, add_cells = [], [], [], []
        dmax_g = max((st["cut"][k] for k in st["glass"]), default=None)
        door_d = max((st["cut"][k] for k in st["door"]), default=None)
        for (a, b), d in cut.items():
            keep_to = max(0, ref - d + 1)
            col = F.V[a, b]
            col[keep_to:] = False
            back = keep_to - 1
            if back >= 0:
                col[back] = True
                p = tuple(int(c) for c in F.xyz(a, b, back)); s.own[p] = part
            for n in range(keep_to, ref + 1): cut_cells.append(tuple(int(c) for c in F.xyz(a, b, n)))
        for (i, j) in st["glass"]:
            a, b = a0 + i, b0 + j; back = ref - st["cut"][(i, j)]
            if back >= 0: glass.append([int(c) for c in F.xyz(a, b, back)])
        for (i, j) in st["door"]:
            a, b = a0 + i, b0 + j; back = ref - st["cut"][(i, j)]
            if back >= 0: door.append((a, b, back))
        for (a, b), k in add.items():
            if S[a, b] < 0 and not F.V[a, b, max(0, ref)]: continue          # nothing to stand on
            for n in range(max(0, ref - 1), min(F.N, ref + k + 1)):
                q = s.set_cell(F, a, b, n, part)
                if q and n > ref: add_cells.append(q)
        s.checks.append({"part": part, "type": t, "face": o["face"], "cut": cut_cells, "add": add_cells, "lod": st["lod"]})
        ax = AXIS[o["face"]]
        def uv(a, b, n):
            x, y, z = F.xyz(a, b, n); return (x if ax == "z" else z), (z if ax == "z" else x)
        if glass:
            us = [uv(a0 + i, b0, 0)[0] for i in range(o["w"])]
            plane = uv(a0, b0, ref - dmax_g)[1]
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
        return True

# ------------------------------------------------------------------ proud / outline
    def step_profile(s, F, a, half=1):
        """aisle / clerestory step at face column a: (b_lo, b_step, n_out, n_in) or None"""
        S = F.surf()
        cols = [S[aa] for aa in range(max(0, a - half), min(F.A, a + half + 1))]
        p = np.median(np.array(cols, float), 0)
        live = np.nonzero(p >= 0)[0]
        if len(live) < 10: return None
        b_lo, b_hi = int(live.min()), int(live.max())
        s0 = b_lo + 3                                        # above a plinth / base course
        low = p[s0:s0 + max(3, (b_hi - b_lo) // 6)]; low = low[low >= 0]
        if not len(low): return None
        n_out = int(np.median(low)); b = s0
        while b + 1 <= b_hi and p[b + 1] >= n_out - 1: b += 1
        b_step = b
        above = p[b_step + 2:b_step + 2 + max(6, (b_hi - b_lo) // 3)]; above = above[above >= 0]
        if len(above) < 4: return None
        n_in = int(np.median(above))
        if n_out - n_in < 3 or b_step - b_lo < 4: return None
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

# ------------------------------------------------------------------ main
def stamp(occ, features, parts=None, log=print, glass_hex=None, door_hex=None):
    import parts_list as PL
    occ = occ.copy(); S_ = Stamper(occ); rep = S_.rep
    P = parts or {}; plist = list(PL.iter_parts(P)) if not P.get("organic") else []
    infos = {nm: FaceInfo(S_.faces[nm]) for nm in FACES}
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
    for o in dets:
        fi = infos[o["face"]]; o["bf"] = fi.hf(o["b0"])
    dets = _merge_dets(dets)
    for o in dets:
        fi = infos[o["face"]]; o["hf"] = fi.hf(o["b0"] + o["h"] / 2.0); o["bf"] = fi.hf(o["b0"])
        o["on_tower"] = fi.col_top(o["a0"], o["w"]) >= fi.b_lo + 1.12 * (b_wall - fi.b_lo)
    oparts = [p for p in plist if p["type"] in ST.OPENING_TYPES]
    cap = {p["id"]: math.ceil(p["count"] * CAP) for p in oparts}; used = collections.Counter()
    pairs = []
    for i, o in enumerate(dets):
        if o["w"] * o["h"] <= 2 and not (o["ring_dE"] >= 8 or o["arch"]): continue   # a 1-2 cell box needs contrast evidence
        for p in oparts:
            sc = compat(o, p, PL)
            if sc is not None and sc >= CLAIM_MIN: pairs.append((sc, i, p["id"]))
    claimed = {}
    tiny = lambda i: dets[i]["w"] * dets[i]["h"] <= 2
    for sc, i, pid in sorted(pairs, key=lambda x: (tiny(x[1]), -x[0])):   # tiny boxes only fill what real boxes left
        if i in claimed or used[pid] >= cap[pid]: continue
        claimed[i] = pid; used[pid] += 1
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
        if len(os_) < 2 or byid[pid]["type"] in ("opening.rose", "opening.round"): continue
        bands = collections.defaultdict(list)
        for o in os_: bands[min(bands, key=lambda b: abs(b - o["b0"])) if bands and min(abs(b - o["b0"]) for b in bands) <= 2 else o["b0"]].append(o)
        for _, row in bands.items():
            if len(row) < 2: continue
            w = int(np.median([o["w"] for o in row])); h = int(np.median([o["h"] for o in row])); b0 = int(np.median([o["b0"] for o in row]))
            for o in row:
                if abs(o["w"] - w) <= 2 and abs(o["h"] - h) <= 3:
                    o["a0"] += (o["w"] - w) // 2; o.update(w=w, h=h, b0=b0); rep["row_snapped"] += 1
            row.sort(key=lambda o: o["a0"]); cs = [o["a0"] + o["w"] / 2 for o in row]; dif = np.diff(cs)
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
                                openings.append(dict(row[0], a0=a0, src="row_fill", orig=None)); used[pid] += 1; rep["row_filled"] += 1
    # symmetry: right <-> left
    for p in oparts:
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
            openings.append(dict(o, face=weak, a0=a0, src="mirror", orig=None)); rep[f"mirrored:{p['id']}"] += 1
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
        if ok is None:
            if o.get("orig") is not None and o.get("part"): legacy.append(o["orig"]); rep["legacy_curved"] += 1   # a listed opening on a round wall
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
    fly = [p for p in plist if p["type"] == "flying_buttress"]
    butt = [p for p in plist if p["type"] in ("buttress", "pilaster")]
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
    for p in plist:
        if p["type"] in ("parapet.battlement", "parapet.balustrade"):
            rep[f"outline:{p['id']}"] = S_.parapet(p["id"], p["type"], math.ceil(p["count"] * CAP))
    for p in plist:
        if p["type"] in ("pilaster", "string_course", "balcony", "proud.box", "gable", "dormer") and not rep.get(f"proud:{p['id']}"):
            rep[f"not_built:{p['id']}:{p['type']}"] += 1
    # legacy depth-1 cut for openings on curved walls (round towers): the previous behaviour, unowned
    occ2 = S_.occ; feats2 = list(others) + S_.feats
    if legacy:
        occ2, lrep, lfeats = SG.stamp(occ2, legacy, {}, log=lambda *a, **k: None)
        feats2 += [f for f in lfeats if f.get("rect")]
        for k, v in lrep["counts"].items(): rep[f"legacy:{k}"] += v
    counts = dict(rep); counts.update({f"proud_log:{k}": v for k, v in proud_log.items()})
    log("stamp_v2", json.dumps(counts))
    ops = [{k: o.get(k) for k in ("face", "a0", "b0", "w", "h", "type", "part", "src", "stamped")} for o in openings]
    return occ2, {"counts": counts, "parts": [], "checks": S_.checks, "openings": ops}, feats2, S_.own, S_.shapes
