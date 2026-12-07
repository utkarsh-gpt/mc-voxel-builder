#!/usr/bin/env python3
"""Tier-1 templates on the stencil v2 canvas (template catalog, build order). General geometry rules only: every template
finds its host on the voxel grid (occ) plus the parts list's type / faces / level, never per subject.

Each template is a function T(S_, ctx, part=None) -> {"n": cells_or_items, "lod": str, ...}; ctx carries the Stamper's
face infos and the typical wall top. Soft shapes (S_.soft) are shape refits for mesh cells: write_alias applies them only
where shape_fit left a full block, and they never change ownership / material."""
import re
import numpy as np
from scipy import ndimage
from . import stencil as STC

DIRS = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
OPP = {"east": "west", "west": "east", "north": "south", "south": "north"}

def shift(a, dx=0, dy=0, dz=0):
    """b[x, y, z] = a[x + dx, y + dy, z + dz] (False outside)"""
    out = np.zeros_like(a); W, H, D = a.shape
    xs = slice(max(0, -dx), min(W, W - dx)); ys = slice(max(0, -dy), min(H, H - dy)); zs = slice(max(0, -dz), min(D, D - dz))
    xd = slice(max(0, dx), min(W, W + dx)); yd = slice(max(0, dy), min(H, H + dy)); zd = slice(max(0, dz), min(D, D + dz))
    out[xs, ys, zs] = a[xd, yd, zd]; return out

SYM_MIN = 0.9   # building mirror share (1-cell tolerance) for a symmetric massing (stamp_v2 openings, roof_revolve twins)
def mirror_axis(occ, thr=SYM_MIN, prefer=None):
    """the building's own mirror plane: (axis 0 = x / 2 = z, m, share) where a cell c mirrors to m - c (m = min + max of the
    occupied coordinates, i.e. about the bounding-box centre, the same plane accept_checks D6 measures), share = cells whose
    mirror lands within one cell of a cell. None when neither axis reaches thr."""
    from scipy import ndimage
    idx = np.argwhere(occ)
    if not len(idx): return None
    dil = ndimage.binary_dilation(occ, np.ones((3, 3, 3), bool)); best = None
    for ax in (0, 2):
        m = int(idx[:, ax].min() + idx[:, ax].max()); q = idx.copy(); q[:, ax] = m - q[:, ax]
        ok = (q[:, ax] >= 0) & (q[:, ax] < occ.shape[ax]); hit = np.zeros(len(q), bool)
        hit[ok] = dil[q[ok, 0], q[ok, 1], q[ok, 2]]; share = float(hit.mean())
        if prefer == ax and share >= thr: return (ax, m, share)   # e.g. left-right (x) first: the parts list's "bilateral"
        if best is None or share > best[2] + 1e-9: best = (ax, m, share)
    return best if best[2] >= thr else None

def column_top(occ):
    """True on the highest solid cell of every (x, z) column"""
    H = occ.shape[1]; has = occ.any(1); ytop = H - 1 - np.argmax(occ[:, ::-1, :], 1)
    out = np.zeros_like(occ); xs, zs = np.nonzero(has); out[xs, ytop[xs, zs], zs] = True; return out
def column_bottom(occ):
    """True on the lowest solid cell of every (x, z) column above y = 0 (an overhang's underside)"""
    has = occ.any(1); yb = np.argmax(occ, 1)
    out = np.zeros_like(occ); xs, zs = np.nonzero(has & (yb > 0)); out[xs, yb[xs, zs], zs] = True; return out

# ------------------------------------------------------------------ 1. roof skin (refit)
def roof_skin(S_, ctx, part=None):
    """stepped (voxel-staircase) surfaces -> stairs / slabs. A top cell whose side neighbour d is air, whose (d, y-1) neighbour is
    solid and whose (-d, y+1) neighbour is solid sits on a 1:1 slope descending toward d -> stairs facing -d (half bottom).
    A 2:1 slope (next step up two cells in) -> a bottom slab on the outer cell. The same rule upside down (air below, slope
    rising outward) -> stairs half=top on overhang / flared undersides. Only above half the typical wall top (no ground
    mounds), never on owned / already-shaped cells; 1-wide fins and ridges stay full blocks."""
    occ = S_.occ; H = occ.shape[1]
    ymin = int(ctx.get("roof_ymin", 0))
    ymask = np.zeros_like(occ); ymask[:, ymin:, :] = True
    top = occ & column_top(occ) & ymask; bot = occ & column_bottom(occ) & ymask   # open to the sky / to the ground only
    n = {"stairs": 0, "slab": 0, "under": 0, "left_to_revolve": 0}; taken = set(S_.own) | set(S_.shapes) | set(S_.soft)
    # round roofs (domes, cones, helms) are roof.revolve's whether or not it runs: its target annuli, plus cells of revolve-type parts
    rev = {p for p, _, _ in _revolve_targets(occ, ymin)[0]} | revolve_owned(S_, ctx)
    rev |= {tuple(int(c) for c in q) for q in np.argwhere(_revolve_zone(occ, ymin))}
    for d, (dx, dz) in DIRS.items():
        side_air = ~shift(occ, dx, 0, dz); back = shift(occ, -dx, 0, -dz)
        st = top & side_air & back & shift(occ, dx, -1, dz) & shift(occ, -dx, 1, -dz)
        sl = top & side_air & back & shift(occ, dx, -1, dz) & ~shift(occ, -dx, 1, -dz) & shift(occ, -2 * dx, 1, -2 * dz) & shift(occ, -dx, 0, -dz)
        un = bot & side_air & back & shift(occ, dx, 1, dz) & shift(occ, -dx, -1, -dz)
        for arr, kind in ((st, "stairs"), (sl, "slab"), (un, "under")):
            for p in map(tuple, np.argwhere(arr)):
                p = tuple(int(c) for c in p)
                if p in taken: continue
                if p in rev: n["left_to_revolve"] += 1; taken.add(p); continue
                if kind == "slab": sd = {"type": "slab", "align": "bottom", "size": 0.5}
                else: sd = {"type": "stairs", "facing": OPP[d], "half": "top" if kind == "under" else "bottom", "shape": "auto"}
                S_.soft[p] = sd; taken.add(p); n[kind] += 1
    return {"n": n["stairs"] + n["slab"] + n["under"], "lod": "skin", **n}

# ------------------------------------------------------------------ 2. roof.revolve (cone / helm / dome / tapering round mass)
def _disc_iou(m, xs, zs):
    """IoU of a 2-D mask with the equal-area disc at its centroid: a pixelated disc ~0.95, a square or a box with a bump ~0.83"""
    cx, cz = xs.mean() + 0.5, zs.mean() + 0.5; r2 = len(xs) / np.pi
    X, Z = np.meshgrid(np.arange(m.shape[0]) + 0.5, np.arange(m.shape[1]) + 0.5, indexing="ij")
    disc = (X - cx) ** 2 + (Z - cz) ** 2 <= r2
    return float((disc & m).sum()) / max(1, int((disc | m).sum()))

ROUND_ELLIPSE_IOU = 0.9   # vs the equal-area ellipse of the slice's own aspect: discs / ellipses / octagons >= 0.93, a square ~0.83,
                          # a notched square 0.77-0.85, a cross ~0.6 (tests/test_shape_predicates.py)
def _ellipse_iou(m, xs, zs):
    """IoU of a 2-D mask with the equal-area ellipse of its own bbox aspect, centred on its centroid"""
    w = xs.max() - xs.min() + 1.0; d = zs.max() - zs.min() + 1.0; A = len(xs)
    f = np.sqrt(4.0 * A / (np.pi * w * d)); a, b = f * w / 2.0, f * d / 2.0
    cx, cz = xs.mean() + 0.5, zs.mean() + 0.5
    X, Z = np.meshgrid(np.arange(m.shape[0]) + 0.5, np.arange(m.shape[1]) + 0.5, indexing="ij")
    ell = ((X - cx) / a) ** 2 + ((Z - cz) / b) ** 2 <= 1.0
    return float((ell & m).sum()) / max(1, int((ell | m).sum()))

def _roundish(m, strict=False):
    """centroid of a round-ish 2-D mask (fill 0.55-0.95 of its box, aspect <= 1.35; strict = Opus 0.4: fill 0.70-0.86,
    |w - d| <= 1, w >= 5, and IoU >= 0.9 with the equal-area disc), else None. Fill and aspect are measured with one-cell
    notches closed, so a square tower whose slice is cut by windows still reads as square; and the closed slice must overlap
    the equal-area ellipse of its own aspect (IoU >= ROUND_ELLIPSE_IOU), so squares, notched squares and crosses are not round."""
    xs, zs = np.nonzero(m)
    if len(xs) < 9: return None
    # window / slit cuts notch a square tower's slice down into the round fill range: measure the slice with 1-cell notches closed
    mc = ndimage.binary_closing(np.pad(m, 2), np.ones((3, 3), bool))[2:-2, 2:-2] | m
    cx_, cz_ = np.nonzero(mc); A = len(cx_)
    w = cx_.max() - cx_.min() + 1; d = cz_.max() - cz_.min() + 1
    fill = A / float(w * d)
    if strict and (abs(w - d) > 1 or w < 5 or not (0.70 <= fill <= 0.86) or _disc_iou(m, xs, zs) < 0.9): return None
    if max(w, d) > 1.35 * min(w, d) or not (0.55 <= fill <= 0.95): return None   # 0.95: a radius-4 pixel disc fills 0.94 of its box
    if _ellipse_iou(mc, cx_, cz_) < ROUND_ELLIPSE_IOU: return None   # squares / notched squares / crosses pass fill + aspect, not this
    return xs.mean() + 0.5, zs.mean() + 0.5

def _revolve_targets(occ, ymin):
    """the cells roof.revolve refits, as [(x, y, z), kind, facing]: on every round horizontal slice (_roundish) whose slice above
    is smaller, the exposed annulus (air above, top of its column); kind "stairs" (touching the next ring up, facing the axis)
    or "slab" (outer cells of a wider annulus). Shared with roof_skin, which leaves these round roofs to revolve."""
    from scipy import ndimage
    W, H, D = occ.shape; ctop = column_top(occ); out = []; rings = 0
    for y in range(max(0, ymin), H - 1):
        sl = occ[:, y, :]
        if not sl.any(): continue
        up = occ[:, y + 1, :]
        lab, k = ndimage.label(sl)
        for i in range(1, k + 1):
            m = lab == i; c = _roundish(m)
            if c is None: continue
            ann = m & ~up & ctop[:, y, :]
            if not ann.any() or not (up & m).any(): continue          # a flat top (nothing above) is not a ring step
            if ann.sum() > 0.8 * m.sum(): continue                     # almost all exposed: a floor / terrace, not a roof ring
            rings += 1
            inner = ndimage.binary_dilation(up & m)                    # annulus cells touching the next ring up
            for x, z in zip(*np.nonzero(ann)):
                dx, dz = x + 0.5 - c[0], z + 0.5 - c[1]
                if inner[x, z]:
                    f = ("west" if dx > 0 else "east") if abs(dx) >= abs(dz) else ("north" if dz > 0 else "south")
                    out.append(((int(x), y, int(z)), "stairs", f))
                else: out.append(((int(x), y, int(z)), "slab", None))
    return out, rings

def _revolve_zone(occ, ymin):
    """3-D mask of round roofs: above every round slice (_roundish) whose slice above is smaller (the base of a dome / cone /
    helm), every cell inside that slice's footprint. Crown slices too square for _roundish (a small dome's top rings) and
    drums of the same footprint stay inside the zone, so a revolved roof is read from its base ring, not slice by slice."""
    from scipy import ndimage
    W, H, D = occ.shape; zone = np.zeros_like(occ)
    for y in range(max(0, ymin), H - 1):
        sl = occ[:, y, :]
        if not sl.any(): continue
        up = occ[:, y + 1, :]; lab, k = ndimage.label(sl)
        for i in range(1, k + 1):
            m = lab == i
            if not (up & m).any() or not (m & ~up).any() or _roundish(m) is None: continue
            zone[:, y:, :] |= m[:, None, :]
    return zone & occ

REVOLVE_PART_T = ("dome", "roof.revolve", "roof.cone", "roof.conical", "roof.helm", "roof.onion", "spire")
def revolve_owned(S_, ctx):
    """cells owned by a part whose shape is a surface of revolution (dome / round roof types in the parts list)"""
    ids = {p["id"] for p in ctx.get("plist") or [] if p.get("vtype") in ("dome", "spire") or p.get("type") in REVOLVE_PART_T
           or str(p.get("type", "")).startswith("roof.") and str(p.get("style", "")) in ("cone", "conical", "helm", "onion", "dome", "revolve")}
    if not ids: return set()
    return {q for q, w in list(S_.own.items()) + list(S_.cv.writer.items()) if w in ids}

PAIR_TOL = {"base": 2, "height": 2, "R": 1.0, "centre": 1.5}   # twin towers: base row, height, base radius, centre (cells)
PAIR_MIN_COVER = 0.8                                              # share of the master's pattern that lands on the partner

def _towers(occ, ymin, tg):
    """round roofs as towers: the revolve zone's 3-D components (26-connected); per tower the base row, height, base-slice
    centre / radius and its revolve targets. Sorted by (base, x, z) so the order is deterministic."""
    from scipy import ndimage
    zone = _revolve_zone(occ, ymin); lab, k = ndimage.label(zone, np.ones((3, 3, 3), bool)); out = []
    by = {}
    for p, kind, f in tg:
        i = int(lab[p]) if zone[p] else 0
        if i: by.setdefault(i, []).append((p, kind, f))
    for i in range(1, k + 1):
        idx = np.argwhere(lab == i); y0 = int(idx[:, 1].min()); base = idx[idx[:, 1] == y0]
        cx, cz = base[:, 0].mean() + 0.5, base[:, 2].mean() + 0.5; R = float(np.sqrt(len(base) / np.pi))
        out.append({"id": i, "y0": y0, "h": int(idx[:, 1].max()) - y0 + 1, "cx": cx, "cz": cz, "R": R, "cells": {tuple(int(c) for c in q) for q in idx},
                    "tg": sorted(by.get(i, []))})
    return sorted(out, key=lambda t: (t["y0"], round(t["cx"], 3), round(t["cz"], 3)))

MIRROR_FACING = {0: {"east": "west", "west": "east"}, 2: {"north": "south", "south": "north"}}
def _pair_map(a, b, mx, dy=None):
    """cell map from tower a onto tower b: ("mirror", f) about the building's mirror plane when b's centre is a's mirror,
    else ("shift", f) by the rounded centre / base offset (dy: the vertical offset, default the base rows'); None when the
    towers do not match (PAIR_TOL)"""
    T = PAIR_TOL
    if abs(a["y0"] - b["y0"]) > T["base"] or abs(a["h"] - b["h"]) > T["height"] or abs(a["R"] - b["R"]) > T["R"]: return None
    dy = b["y0"] - a["y0"] if dy is None else dy
    if mx is not None:
        ax, m, _ = mx; ca = [a["cx"], a["cz"]]; cb = [b["cx"], b["cz"]]; i = 0 if ax == 0 else 1
        mc = list(ca); mc[i] = (m + 1) - ca[i]                     # cell centres: c + 0.5 mirrors to (m + 1) - (c + 0.5)
        if abs(mc[0] - cb[0]) <= T["centre"] and abs(mc[1] - cb[1]) <= T["centre"] and abs(ca[i] - cb[i]) > T["centre"]:
            fm = MIRROR_FACING[ax]
            def f(p, face):
                q = list(p); q[ax] = m - q[ax]; q[1] += dy
                return tuple(q), (fm.get(face, face) if face else face)
            return "mirror", f
    dx, dz = int(round(b["cx"] - a["cx"])), int(round(b["cz"] - a["cz"]))
    return "shift", (lambda p, face: ((p[0] + dx, p[1] + dy, p[2] + dz), face))

UNIFY_MIN_IOU = 0.5     # twin round roofs: zones must already overlap this well (after the mirror / shift) to be unified
UNIFY_MAX_CHANGE = 0.6  # ... and the cells added + removed stay under this share of the partner's zone
def _revolve_owner(ctx):
    ids = sorted(p["id"] for p in ctx.get("plist") or [] if p.get("vtype") == "spire" or p.get("type") in REVOLVE_PART_T)
    return ids[0] if ids else "roof_revolve"

def _unify_twins(S_, ctx, towers, mx, n):
    """matched tower pairs (_pair_map) whose ring patterns do not overlap: rebuild the partner's revolve zone as the master's
    image (mirror / shift, vertical offset chosen by zone IoU) at the refit layer, owned by the spire / round-roof part, with the
    connectivity guard; both roofs (master and rebuilt partner) are written by the one stencil (keep cells, role roof), so they
    take the same part material and role; owned cells are never touched. Returns the cells the stencil wrote (empty: none)."""
    occ = S_.occ; ctop = column_top(occ); done = set(); changed = set(); owner = _revolve_owner(ctx)
    inside = lambda q: all(0 <= c < sz for c, sz in zip(q, occ.shape))
    for i, a in enumerate(towers):
        if a["id"] in done or not a["tg"]: continue
        for b in towers[i + 1:]:
            if b["id"] in done or not b["tg"] or _pair_map(a, b, mx) is None: continue
            m_, s_ = (a, b) if (len(a["cells"]), -a["id"]) >= (len(b["cells"]), -b["id"]) else (b, a)
            done |= {a["id"], b["id"]}
            _, f = _pair_map(m_, s_, mx)
            cover = sum(1 for p, _, _ in m_["tg"] for q in [f(p, None)[0]] if inside(q) and occ[q] and ctop[q]) / max(1, len(m_["tg"]))
            if cover >= PAIR_MIN_COVER: break                         # rings already line up: the shared pattern needs no rebuild
            best = None
            for dy in range(-PAIR_TOL["base"], PAIR_TOL["base"] + 1):
                _, g = _pair_map(m_, s_, mx, dy=dy + (s_["y0"] - m_["y0"]))
                img = {g(p, None)[0] for p in m_["cells"]}; img = {q for q in img if inside(q)}
                iou = len(img & s_["cells"]) / max(1, len(img | s_["cells"]))
                if best is None or iou > best[0] + 1e-9: best = (iou, img)
            iou, img = best
            add = sorted(q for q in img if not occ[q] and q not in S_.own); rem = sorted(q for q in s_["cells"] - img if q not in S_.own)
            if iou < UNIFY_MIN_IOU or len(add) + len(rem) > UNIFY_MAX_CHANGE * len(s_["cells"]): break
            st = STC.Stamp("volume", owner, STC.L_REFIT, type="roof_revolve", lod="twin")
            for q in add: st.cells[q] = STC.solid(role="roof")
            for q in rem: st.cells[q] = STC.air()
            for q in sorted(m_["cells"] | img):                          # one stencil owns both roofs: same part, same role, both sides
                if q not in st.cells and q not in S_.own and occ[q]: st.cells[q] = STC.keep(role="roof")
            w = STC.apply(S_, st, guard=True)["written"]
            if w: n["unified"] += 1; n["unify_cells"] += len(add) + len(rem); changed |= set(st.cells)
            break
    return changed

REVOLVE_STYLES = ("cone", "conical", "helm", "onion", "dome", "revolve", "pyramid")
def revolve_listed(ctx):
    """the parts list names a surface of revolution: a dome / spire / cone-type roof, or a mass whose plan is round / oval"""
    for p in ctx.get("plist") or []:
        if p.get("vtype") in ("dome", "spire") or p.get("type") in REVOLVE_PART_T or p.get("plan") in ("round", "oval"): return True
        if str(p.get("type", "")).startswith("roof.") and str(p.get("style") or p["type"].split(".", 1)[1]) in REVOLVE_STYLES: return True
    return False

def roof_revolve(S_, ctx, part=None):
    """round horizontal slices (fill 0.55-0.93 of their box, aspect <= 1.35) whose slice above is smaller: the exposed annulus
    (air above) gets per-ring stairs facing the axis (dominant axis of the radial vector; mc_map's corner pass turns the
    diagonals into outer corners), 1-wide annulus -> stairs, the outer cells of a wider annulus -> bottom slabs (flatter
    pitch: domes near the crown, cone eaves). Above half the typical wall top; never owned / shaped cells.
    Twin towers: matching round roofs (same base row, height and radius within PAIR_TOL) are stamped from one shared stencil,
    the master's rings mirrored about the building's mirror plane (or translated) onto the partner, together or not at all:
    when the partner's mesh steps at different rows (< PAIR_MIN_COVER of the master's rings land on it), the shared stencil is
    the tower itself: the partner's round roof is rebuilt as the master's image (_unify_twins) when the two zones already overlap
    (IoU >= UNIFY_MIN_IOU at the best vertical offset) and the change stays small; otherwise neither tower is refit."""
    if not revolve_listed(ctx): return {"n": 0, "lod": "revolve", "no_round_part": 1}   # two signals: the list must name something round
    occ = S_.occ; ymin = int(ctx.get("roof_ymin", 0)); n = {"stairs": 0, "slab": 0, "rings": 0, "pairs": 0, "pairs_skipped": 0, "unified": 0, "unify_cells": 0}
    tg, _ = _revolve_targets(occ, ymin); towers = _towers(occ, ymin, tg); mx = mirror_axis(occ)
    mine = _unify_twins(S_, ctx, towers, mx, n)                      # partners rebuilt as the master's image: re-read the rings
    if mine: occ = S_.occ; tg, _ = _revolve_targets(occ, ymin); towers = _towers(occ, ymin, tg); mx = mirror_axis(occ) or mx
    n["rings"] = len({p[1] for p, _, _ in tg})
    taken = (set(S_.own) - mine) | set(S_.shapes) | set(S_.soft)        # the twin stencil's own cells still take their rings
    ctop = column_top(occ); plan = {}; done = set()
    def ok(p): return all(0 <= c < s for c, s in zip(p, occ.shape)) and bool(occ[p]) and bool(ctop[p])
    for i, a in enumerate(towers):                                  # pair each tower with its best unpaired match
        if a["id"] in done or not a["tg"]: continue
        for b in towers[i + 1:]:
            if b["id"] in done or not b["tg"]: continue
            mp = _pair_map(a, b, mx)
            if mp is None: continue
            kind_, f = mp
            m_, s_ = (a, b) if (len(a["tg"]), -a["id"]) >= (len(b["tg"]), -b["id"]) else (b, a)
            if s_ is a: mp = _pair_map(b, a, mx); kind_, f = mp
            pat = [(p, k, fc, *f(p, fc)) for p, k, fc in m_["tg"]]
            cover = sum(ok(q) for *_, q, _ in pat) / max(1, len(pat))
            done |= {a["id"], b["id"]}
            if cover < PAIR_MIN_COVER:
                n["pairs_skipped"] += 1
                for p, *_ in m_["tg"] + s_["tg"]: plan[p] = None
                break
            n["pairs"] += 1
            for p, k, fc, q, fq in pat:
                if not ok(q) or p in taken or q in taken: plan[p] = None; plan[q] = None; continue   # both or neither
                plan[p] = (k, fc); plan[q] = (k, fq)
            for p, *_ in s_["tg"]: plan.setdefault(p, None)              # partner rings off the shared pattern stay shape_fit's
            break
    for p, k, fc in tg: plan.setdefault(p, (k, fc))
    for p in sorted(plan):
        v = plan[p]
        if v is None or p in taken: continue
        k, fc = v
        sd = {"type": "stairs", "facing": fc, "half": "bottom", "shape": "auto"} if k == "stairs" else {"type": "slab", "align": "bottom", "size": 0.5}
        # the twin stencil owns its roofs (combined applies soft refits to unowned cells only): its shared rings are hard shapes
        (S_.shapes if p in mine else S_.soft)[p] = sd; n["stairs" if k == "stairs" else "slab"] += 1
        taken.add(p)
    return {"n": n["stairs"] + n["slab"], "lod": "revolve", **n}

# ------------------------------------------------------------------ 6/7/8. window.rect / window.arch / door (refits of the stamped openings)
WINDOW_T = ("opening.rect", "opening.lancet", "belfry_opening", "niche")
DOOR_T = ("door", "portal")

def opening_trim(S_, ctx, part=None):
    """trim around every opening the legacy stencils stamped (S_.stamped), on the stencil v2 canvas:
    window.rect / window.arch: a sill (top slab at b0-1, n=+1, role trim; one wider each side when w >= 3, only where the wall
    below is solid and the cell is air) and a lintel row (b0+h, n=0, role trim) over flat heads; arched heads (rows narrower
    than the widest row) get head stairs half=top on the jamb cells at n=0, facing away from the opening axis.
    door / portal: a lintel row over flat heads. Niches and belfries get no sill (no glass)."""
    n = {"sill": 0, "lintel": 0, "head": 0, "openings": 0}
    for o in S_.stamped:
        t = o["type"]
        if t not in WINDOW_T + DOOR_T or not o["rows"]: continue
        F = S_.faces[o["face"]]; ref = o["ref"]; rc = o.get("refcol")
        rf = (lambda a: rc.get(a, ref)) if rc else (lambda a: ref)
        rows = o["rows"]; js = sorted(rows); wmax = max(len(rows[j]) for j in js); jtop = js[-1]
        st = STC.Stamp("face", o["part"], STC.L_TRIM, face=o["face"], a0=o["a0"], b0=o["b0"], ref=rf, type="trim:" + t)
        if t in WINDOW_T and t not in ("niche", "belfry_opening") and o["w"] >= 2 and js[0] == 0:
            lo, hi = (-1, o["w"]) if o["w"] >= 3 else (0, o["w"] - 1)
            for i in range(lo, hi + 1):
                a, b = o["a0"] + i, o["b0"] - 1
                if not (0 <= a < F.A and 0 <= b < F.B): continue
                r = rf(a); 
                if r is None or not (0 <= r + 1 < F.N) or not F.V[a, b, r] or F.V[a, b, r + 1]: continue
                st.put(i, -1, 1, STC.solid("slab", role="trim", half="top")); n["sill"] += 1
        flat = len(rows[jtop]) == wmax
        if flat:
            for i in range(o["w"]):
                a, b = o["a0"] + i, o["b0"] + jtop + 1
                if 0 <= a < F.A and 0 <= b < F.B and rf(a) is not None and F.V[a, b, rf(a)]:
                    st.put(i, jtop + 1, 0, STC.keep(role="trim")); n["lintel"] += 1
        else:
            for j in js:
                cols = rows[j]
                if len(cols) >= wmax: continue
                for i, rel in ((cols[0] - 1, "left"), (cols[-1] + 1, "right")):
                    a, b = o["a0"] + i, o["b0"] + j
                    if not (0 <= a < F.A and 0 <= b < F.B) or rf(a) is None or not F.V[a, b, rf(a)]: continue
                    if b + 1 < F.B and not F.V[a, b + 1, rf(a)]: continue   # needs the wall above it
                    st.put(i, j, 0, STC.solid("stairs", role="frame", facing=rel, half="top", sshape="straight")); n["head"] += 1
        if st.cells:
            r = STC.apply(S_, st, guard=False)
            if r["written"]: n["openings"] += 1
    return {"n": n["sill"] + n["lintel"] + n["head"], "lod": "trim", **n}

# ------------------------------------------------------------------ 0. round_mass (massing refit: round parts the mesh made blocky)
ROUND_WORDS = ("round", "circular", "cylindr", "drum", "disc", "disk", "saucer", "rotunda")
ROUND_SKIP_T = ("roof.", "spire")      # pitched / conical roofs and spires: roof_revolve's rings. A dome's (or pod's) footprint is ours.
def round_part(p):
    """a mass part the parts list describes as round (notes / id / style), not a roof / spire; slices that are already round are
    left alone by round_mass itself, so a well-meshed dome is untouched"""
    if p.get("kind") != "mass" or str(p.get("type", "")).startswith(ROUND_SKIP_T) or p.get("vtype") == "spire": return False
    if p.get("plan"): return p["plan"] in ("round", "oval")            # the structured field wins over the notes
    txt = ((p.get("notes") or "") + " " + p["id"] + " " + str(p.get("style") or "")).lower()
    txt = re.sub(r"round[- ](headed|arched|topped)", "", txt)       # an arch head is not a round mass
    return any(w in txt for w in ROUND_WORDS)

ROUND_MIN_FILL = 0.85    # a slice this box-like (cells / bbox) is a blocky stand-in, not a shaped outline
ROUND_IN_COLS = 0.8      # share of a slice component's cells inside the part's photo columns (+-2) for it to be that part ...
ROUND_COL_SLACK = 4      # ... and it may be at most this many columns wider than them
ROUND_MIN_AREA = 12
def round_mass(S_, ctx, part=None):
    """round parts (round_part) whose slices the low-poly mesh squared off: inside the part's photo height band (and its photo
    columns, 2-cell margin), every slice component that is box-like (fill >= ROUND_MIN_FILL, aspect <= 1.35) and not already
    round (disc IoU < 0.9) becomes the equal-area ellipse of its own aspect, centred on its bbox: the volume is kept (net cell
    change ~0) and the outline turns round. Owned cells (stamped openings) are never touched; connectivity guard on."""
    plist = ctx.get("plist") or []; ps = [p for p in plist if round_part(p)]
    if not ps: return {"n": 0, "resolvable": []}
    occ = S_.occ; n = {"slices": 0, "added": 0, "removed": 0}; res = set(); hit = set()
    X, Z = np.meshgrid(np.arange(S_.W) + 0.5, np.arange(S_.D) + 0.5, indexing="ij")
    for p in sorted(ps, key=lambda q: q["id"]):
        rows = photo_rows(S_, plist, p.get("photo_box")); cols = photo_cols(S_, plist, p.get("photo_box"))
        if not rows: continue
        y0, y1 = sorted(rows); c0, c1 = sorted(cols) if cols else (0, S_.W - 1)
        st = STC.Stamp("volume", p["id"], STC.L_REFIT, type="round_mass", lod="ellipse")
        for y in range(max(0, y0), min(occ.shape[1], y1 + 1)):
            lab, k = ndimage.label(occ[:, y, :])
            for i in range(1, k + 1):
                m = lab == i; xs, zs = np.nonzero(m); A = len(xs)
                if A < ROUND_MIN_AREA or xs.max() < c0 - 2 or xs.min() > c1 + 2: continue
                w = xs.max() - xs.min() + 1; d = zs.max() - zs.min() + 1
                # scope: the component must BE the part, not a bigger mass its photo band crosses (a hall under a dome)
                if np.mean((xs >= c0 - 2) & (xs <= c1 + 2)) < ROUND_IN_COLS or w > (c1 - c0 + 1) + ROUND_COL_SLACK: continue
                if max(w, d) > 1.35 * min(w, d) or A / float(w * d) < ROUND_MIN_FILL or _disc_iou(m, xs, zs) >= 0.9: continue
                res.add(p["id"])                                          # D5 host: a part with a blocky slice to re-round
                cx, cz = (xs.min() + xs.max() + 1) / 2.0, (zs.min() + zs.max() + 1) / 2.0
                f = np.sqrt(4.0 * A / (np.pi * w * d)); a, b = f * w / 2.0, f * d / 2.0      # equal-area ellipse, the slice's aspect
                ell = ((X - cx) / a) ** 2 + ((Z - cz) / b) ** 2 <= 1.0
                n["slices"] += 1
                for x, z in zip(*np.nonzero(m & ~ell)):
                    q = (int(x), y, int(z))
                    if q not in S_.own: st.cells[q] = STC.air()
                for x, z in zip(*np.nonzero(ell & ~occ[:, y, :])):
                    q = (int(x), y, int(z))
                    if q not in S_.own: st.cells[q] = STC.solid(role="wall")
        if st.cells:
            r = STC.apply(S_, st, guard=True)
            if r["written"]:
                hit.add(p["id"]); n["removed"] += sum(1 for c in st.cells.values() if c.op == "air"); n["added"] += sum(1 for c in st.cells.values() if c.op == "solid")
    return {"n": n["added"] + n["removed"], "lod": "round", "hit": sorted(hit), "resolvable": sorted(res), **n}

# ------------------------------------------------------------------ 0b. roof_rebuild (massing: listed roofs the low-poly mesh smeared)
REBUILD_STYLES = ("gable", "hip", "pyramid")
REBUILD_MAX_OVER = 2       # the photo ridge may sit at most this many rows above the mesh's top in the part's columns
REBUILD_MIN_WALL = 0.5     # share of the part's columns with a wall under the eave (the second signal: a host below)
REBUILD_WALL_FILL = 0.9    # a row whose footprint is still this full is wall, not roof: the rebuilt roof starts above it
REBUILD_LEFTOVER_REACH = 2  # floating leftovers of the replaced roof: within this many columns of the rebuilt footprint ...
REBUILD_LEFTOVER_MIN, REBUILD_LEFTOVER_SHARE = 32, 0.15   # ... and at most max(32 cells, 15% of the rebuild) are removed with it
def rebuild_part(p):
    t = str(p.get("type", "")); st = str(p.get("style") or (t.split(".", 1)[1] if t.startswith("roof.") else ""))
    return t.startswith("roof.") and st in REBUILD_STYLES and isinstance(p.get("photo_box"), (list, tuple)) and len(p["photo_box"]) == 4

def _roof_field(p, c0, c1, z0, z1, ye, yr):
    """{(x, z): top row} of one roof: a gable rises from its two side eaves to a ridge running front-to-back (a gable seen as a
    triangle in the front photo faces the front); a hip / pyramid from all four eaves, capped at the ridge row"""
    st = str(p.get("style") or str(p["type"]).split(".", 1)[1]); out = {}
    hx = (c1 - c0 + 1) / 2.0; xc = (c0 + c1 + 1) / 2.0; zc = (z0 + z1 + 1) / 2.0; slope = (yr - ye) / max(0.5, hx)
    for x in range(c0, c1 + 1):
        dx = hx - abs(x + 0.5 - xc)                                      # distance to the nearer side eave
        for z in range(z0, z1 + 1):
            dz = (z1 - z0 + 1) / 2.0 - abs(z + 0.5 - zc)
            d = dx if st == "gable" else min(dx, dz)
            out[(x, z)] = int(min(yr, ye + np.floor(slope * d + 0.5)))
    return out

def _wall_under(S_, plist, cc):
    """the wall / tower mass a roof stands on: the non-roof mass whose photo columns overlap the roof's columns cc the most
    (ties by id); None when no mass overlaps"""
    best = None
    for q in sorted(plist, key=lambda r: r["id"]):
        if q.get("kind") != "mass" or str(q.get("type", "")).startswith("roof.") or q.get("vtype") in ("roof", "dome", "spire", "plinth"): continue
        cols = photo_cols(S_, plist, q.get("photo_box")) if isinstance(q.get("photo_box"), (list, tuple)) and len(q["photo_box"]) == 4 else None
        if not cols: continue
        ov = min(cols[1], cc[1]) - max(cols[0], cc[0]) + 1
        if ov > 0 and (best is None or ov > best[0]): best = (ov, q["id"])
    return None if best is None else best[1]

def roof_rebuild(S_, ctx, part=None):
    """listed gable / hip / pyramid roofs with a photo box: inside each part's columns (photo_cols) and the depth its walls span under
    the eave, the roof is rebuilt from the photo's eave and ridge rows (photo_rows): filled up to its height field and everything the mesh
    had above it in that footprint cleared (the smeared roof it replaces). Overlapping roofs take the higher one. Two signals: walls under the eave in >= REBUILD_MIN_WALL of
    the columns, and the photo ridge no more than REBUILD_MAX_OVER rows above the mesh's top there. Owned cells are never touched."""
    plist = ctx.get("plist") or []; ps = sorted((p for p in plist if rebuild_part(p)), key=lambda q: q["id"])
    if not ps: return {"n": 0, "resolvable": []}
    occ = S_.occ; H = occ.shape[1]; field = {}; floor = {}; ceil = {}; winner = {}; res = set(); n = {"roofs": 0, "added": 0, "removed": 0}
    for p in ps:
        rows = photo_rows(S_, plist, p["photo_box"]); cols = photo_cols(S_, plist, p["photo_box"])
        if not rows or not cols: continue
        ye, yr = sorted(rows); c0, c1 = max(0, cols[0]), min(S_.W - 1, cols[1])
        if yr - ye < 2 or c1 - c0 < 2 or ye < 1: continue
        wall = occ[c0:c1 + 1, ye - 1, :]
        if wall.any(axis=1).mean() < REBUILD_MIN_WALL: continue           # no host under this eave
        zs = np.nonzero(wall.any(axis=0))[0]; z0, z1 = int(zs.min()), int(zs.max())
        # never cut into walls: the roof starts at the higher of the photo eave and the measured wall top (the highest row where
        # the footprint under the eave is still >= REBUILD_WALL_FILL full)
        # measured over the building's full width (a smeared roof wider than this part's columns would look like wall inside them)
        foot = occ[:, ye - 1, z0:z1 + 1]; nf = max(1, int(foot.sum())); y = ye
        while y < H - 1 and (occ[:, y, z0:z1 + 1] & foot).sum() >= REBUILD_WALL_FILL * nf: y += 1
        if y > ye: n["eave_raised"] = n.get("eave_raised", 0) + 1; ye = y
        if yr - ye < 2: continue
        top = np.nonzero(occ[c0:c1 + 1, :, z0:z1 + 1].any(axis=(0, 2)))[0]
        if not len(top) or yr > top.max() + REBUILD_MAX_OVER: continue    # the photo would build above anything the mesh shows
        res.add(p["id"]); n["roofs"] += 1
        face_z = z1 if p.get("face") not in ("back",) else z0                # the gable end the photo shows (front = +z face)
        for q, h in _roof_field(p, c0, c1, z0, z1, ye, yr).items():
            if h > field.get(q, -1): field[q] = h; winner[q] = (p, face_z, (c0, c1))
            floor[q] = min(floor.get(q, ye), ye); ceil[q] = max(ceil.get(q, yr), yr)
    if not field: return {"n": 0, "resolvable": sorted(res)}
    st = STC.Stamp("volume", "roof_rebuild", STC.L_REFIT, type="roof_rebuild", lod="roof")
    for (x, z), h in sorted(field.items()):
        for y in range(floor[(x, z)], H):                                # the smeared mesh roof above the new one goes, to the top
            q = (x, y, z)
            if q in S_.own: continue
            if y <= h and not occ[q]: st.cells[q] = STC.solid(role="roof")
            elif y > h and occ[q]: st.cells[q] = STC.air()
    # leftovers of the smeared roof (eave overhang just outside the footprints) that the rebuild would leave floating go with it,
    # when small and next to the rebuilt footprint; anything bigger or further away still trips the connectivity guard
    sim = occ.copy()
    for q, c in st.cells.items(): sim[q] = c.op != "air"
    lab, k = ndimage.label(sim); ground = set(np.unique(lab[:, 0, :])) - {0}
    fl = [i for i in range(1, k + 1) if i not in ground]
    if fl:
        cells = [tuple(int(c) for c in q) for q in np.argwhere(np.isin(lab, fl))]
        reg = np.zeros((S_.W, S_.D), bool)
        for (x, z) in field: reg[x, z] = True
        near = ndimage.binary_dilation(reg, iterations=REBUILD_LEFTOVER_REACH)
        if len(cells) <= max(REBUILD_LEFTOVER_MIN, REBUILD_LEFTOVER_SHARE * len(st.cells)) and all(near[x, z] and (x, y, z) not in S_.own for x, y, z in cells):
            for q in cells: st.cells[q] = STC.air()
            n["leftovers"] = len(cells)
    res = {winner[(q[0], q[2])][0]["id"] for q in st.cells if (q[0], q[2]) in winner}   # D5 hosts: roofs the rebuild actually changes
    hit = set()
    if st.cells:
        r = STC.apply(S_, st, guard=True)
        if r["written"] and not r.get("rolled_back"):
            hit = set(res); n["added"] = sum(1 for c in st.cells.values() if c.op == "solid"); n["removed"] = sum(1 for c in st.cells.values() if c.op == "air")
            # materials: a roof cell belongs to the roof part that won its column (its shingle / slate); a gable's end face stays
            # unowned so it takes the colour of the wall it continues (a part's listed hex can differ from the painted wall)
            walls = {}
            for (x, z), h in field.items():                              # every roof cell the rebuild kept or added, not just new ones
                p, face_z, cc = winner[(x, z)]; st_ = str(p.get("style") or str(p["type"]).split(".", 1)[1])
                if cc not in walls: walls[cc] = _wall_under(S_, plist, cc)
                for y in range(floor[(x, z)], min(H, h + 1)):
                    q = (x, y, z)
                    if not occ[q] or S_.own.get(q) not in (None, "roof_rebuild"): continue   # stamped openings keep their owner
                    if st_ == "gable" and z == face_z: S_.own.pop(q, None)    # the gable end: unowned, coloured like the wall it continues
                    else: S_.own[q] = p["id"]
    return {"n": n["added"] + n["removed"], "lod": "roof", "hit": sorted(hit), "resolvable": sorted(res), **n}

# ------------------------------------------------------------------ shared: photo_box -> voxel rows / columns
def _union_box(plist):
    mb = [q["photo_box"] for q in plist if isinstance(q.get("photo_box"), (list, tuple)) and len(q["photo_box"]) == 4]
    if not mb: return None
    return min(b[0] for b in mb), min(b[1] for b in mb), max(b[2] for b in mb), max(b[3] for b in mb)

def photo_rows(S_, plist, box):
    """photo_box y-range -> voxel rows (y_lo, y_hi), against the union of all parts' boxes = the subject's height"""
    U = _union_box(plist)
    if not U or not box: return None
    ys = np.nonzero(S_.occ.any(axis=(0, 2)))[0]
    if not len(ys): return None
    H0, H1 = int(ys.min()), int(ys.max()); span = max(1e-3, U[3] - U[1])
    y = lambda f: H0 + (1.0 - (f - U[1]) / span) * (H1 - H0)
    return int(round(y(box[3]))), int(round(y(box[1])))

def photo_cols(S_, plist, box):
    U = _union_box(plist)
    if not U or not box: return None
    xs = np.nonzero(S_.occ.any(axis=(1, 2)))[0]; W0, W1 = int(xs.min()), int(xs.max()); span = max(1e-3, U[2] - U[0])
    x = lambda f: W0 + (f - U[0]) / span * (W1 - W0)
    return int(round(x(box[0]))), int(round(x(box[2])))

# ------------------------------------------------------------------ 17. window_grid (+ pod ring, + vertical strip)
GRID_WORDS = ("ring", "continuous", "band", "ribbon", "grid", "curtain", "glazed", "glazing", "strip")
COUNT_WORDS = ("ring",)   # an arrangement word: "a ring of 10 small windows" is 10 discrete openings, a glazing ring is one item
ADJ_WORDS = ("glazed", "glazing")   # every window is glazed: on its own this word is no band
def grid_worded(p):
    """a window part that is continuous glazing (window_grid's host): the parts list's structured field glazing == "band" when it is
    given; otherwise (older lists) a band word (band / ribbon / continuous / grid / curtain / strip), "ring" only when the part counts
    at most two items, and never "glazed" alone"""
    if p.get("glazing") in ("band", "discrete"): return p["glazing"] == "band"
    txt = ((p.get("notes") or "") + " " + (p.get("where") or "") + " " + p["id"]).lower()
    ws = [w for w in GRID_WORDS if re.search(r"\b" + w, txt) and w not in ADJ_WORDS]
    return any(w not in COUNT_WORDS for w in ws) or (bool(ws) and int(p.get("count", 1) or 1) <= 2)

def _ring_cells(m):
    """boundary cells of a 2-D mask (a 4-neighbour is outside)"""
    p = np.pad(m, 1)
    inner = p[2:, 1:-1] & p[:-2, 1:-1] & p[1:-1, 2:] & p[1:-1, :-2]
    return m & ~inner

def window_grid(S_, ctx, part=None):
    """glazed hosts the detector cannot box (a continuous ring, a ribbon, a strip, a curtain wall). Triggered by vtype
    window_grid, or by an opening part (window / opening.rect) whose notes say ring / continuous / band / ribbon / grid / strip
    and that no detected opening claimed. Branches:
      pod ring (round host rows): band = k rows directly below the widest row of the parent's photo rows (k = the part's photo
        rows, 2..6); per row the outer ring becomes air and the cell behind it glass (set back 1), every 3rd ring cell (by angle)
        stays as a frame mullion.
      strip (notes say strip / vertical, narrow photo box): a 1-2 wide vertical glass strip on the listed face, set back 1.
      flat grid (vtype window_grid on a flat face): glass at n=-1 except mullion columns (every 3) and spandrel rows (every 4).
    Every glass cell is registered as a template window (one feature per facing plane); the connectivity guard applies."""
    plist = ctx["plist"]; byid = {q["id"]: q for q in plist}; claimed = {o["part"] for o in S_.stamped}
    n = {"glass": 0, "bands": 0, "strips": 0, "grids": 0}
    for p in plist:
        k0 = len(S_.feats); _window_grid_part(S_, p, plist, byid, claimed, n)
        g = [c for f in S_.feats[k0:] if f.get("template") == "window_grid" for c in f["glass_cells"]]
        if g:   # template windows are part-checked like stamped openings (the panes must survive to the final blocks)
            S_.checks.append({"part": p["id"], "type": "window_grid", "face": "all", "cut": [tuple(c) for c in g], "add": [],
                              "lod": S_.feats[-1].get("lod", "grid")})
    return {"n": n["glass"], "lod": "grid", **n}

def _window_grid_part(S_, p, plist, byid, claimed, n):
    """one window_grid candidate part (band / strip / flat grid); returns nothing, counts into n"""
    txt = ((p.get("notes") or "") + " " + (p.get("where") or "") + " " + p["id"]).lower()
    grid = p.get("vtype") == "window_grid" or p["type"] == "window_grid"
    if not grid and not (p["type"] in ("opening.rect", "opening.lancet") and grid_worded(p)): return
    if p["id"] in claimed: return
    par = byid.get(p.get("parent")) or {}
    prow = photo_rows(S_, plist, p.get("photo_box")); parrow = photo_rows(S_, plist, par.get("photo_box"))
    if re.search(r"\b(strip|strips|vertical)\b", txt) and prow:     # whole words: "a thin red stripe" is not a glazing strip
        n["glass"] += _strip(S_, p, plist, prow); n["strips"] += 1; return
    rows = parrow or prow
    if rows and _round_rows(S_, rows):
        g = _pod_ring(S_, p, rows, prow)
        if g: n["glass"] += g; n["bands"] += 1; return
    if grid or rows:
        n["glass"] += _flat_grid(S_, p, prow); n["grids"] += 1

def _round_rows(S_, rows):
    """the widest slice inside the rows is round (fill / aspect test of roof.revolve)"""
    from scipy import ndimage
    best = None
    for y in range(max(0, rows[0]), min(S_.occ.shape[1], rows[1] + 1)):
        lab, k = ndimage.label(S_.occ[:, y, :])
        if not k: continue
        c = np.bincount(lab.ravel()); c[0] = 0; i = int(np.argmax(c))
        if best is None or c[i] > best[0]: best = (c[i], lab == i)
    return best is not None and _roundish(best[1]) is not None

POD_RECESS_MIN_R = 10   # pod radius (blocks) from which the glazing band is set back one cell behind its mullions
def _pod_ring(S_, p, rows, prow):
    from scipy import ndimage
    occ = S_.occ; lo, hi = max(1, rows[0]), min(occ.shape[1] - 2, rows[1])
    if hi <= lo: return 0
    areas = []
    for y in range(lo, hi + 1):
        lab, k = ndimage.label(occ[:, y, :])
        areas.append(max(np.bincount(lab.ravel())[1:]) if k else 0)
    amax = max(areas); run = [lo + i for i, a in enumerate(areas) if a >= 0.9 * amax]
    top = run[-1]; i = len(run) - 1
    while i > 0 and run[i - 1] == run[i] - 1: i -= 1
    bot = run[i]                                                       # the contiguous widest run ending at the top-most widest row
    k = int(np.clip((prow[1] - prow[0] + 1) if prow else 3, 2, 6))
    if top - bot >= 2: band = list(range(max(bot, top - k), top))       # under the rim (the run's top row stays)
    else: band = [y for y in range(bot - k, bot) if y >= 1]            # a thin rim: the k rows directly below it
    st = STC.Stamp("volume", p["id"], STC.L_OPEN, type="window_grid", lod="pod")
    for y in band:
        lab, kk = ndimage.label(occ[:, y, :])
        if not kk: continue
        big = 1 + int(np.argmax(np.bincount(lab.ravel())[1:])); m = lab == big
        xs, zs = np.nonzero(m)
        if len(xs) < 9: continue
        cx, cz = xs.mean() + 0.5, zs.mean() + 0.5
        ring = _ring_cells(m); inner = _ring_cells(m & ~ring)
        rc = list(zip(*np.nonzero(ring))); ang = sorted(rc, key=lambda q: np.arctan2(q[1] + 0.5 - cz, q[0] + 0.5 - cx))
        recess = np.sqrt(len(xs) / np.pi) >= POD_RECESS_MIN_R      # a small pod: flush glazing (a 1-cell recess would eat the pod)
        for i, (x, z) in enumerate(ang):
            frame = i % (3 if recess else 4) == 0 and len(ang) >= 12   # flush glazing: slimmer mullion rhythm (every 4th cell)
            st.cells[(int(x), y, int(z))] = STC.solid(role="frame") if frame else (STC.air() if recess else STC.solid(role="glass"))
        if recess:
            for x, z in zip(*np.nonzero(inner)): st.cells[(int(x), y, int(z))] = STC.solid(role="glass")
    if not st.cells: return 0
    r = STC.apply(S_, st)
    if r["rolled_back"]: return 0
    g = [c for c in r["glass"] if any(not S_.occ[c[0] + dx, c[1], c[2] + dz] for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                      if 0 <= c[0] + dx < S_.W and 0 <= c[2] + dz < S_.D)]
    STC.register_glass_by_face(S_, g, p["id"], (p.get("material") or {}).get("hex"), template="window_grid", lod="pod")
    return len(g)

def _strip(S_, p, plist, prow):
    cols = photo_cols(S_, plist, p.get("photo_box"))
    face = (p.get("faces") or ["front"])[0]
    if face not in S_.faces or not cols: return 0
    F = S_.faces[face]; S = F.surf()
    xs = range(cols[0], cols[1] + 1)
    a_of = (lambda x: x) if face == "front" else ((lambda x: F.A - 1 - x) if face == "back" else None)
    if a_of is None: return 0
    acols = sorted({a_of(x) for x in xs if 0 <= a_of(x) < F.A})
    if len(acols) > 2: c = acols[len(acols) // 2]; acols = [c - 1, c] if len(acols) >= 4 else [c]
    st = STC.Stamp("face", p["id"], STC.L_OPEN, face=face, a0=0, b0=0, ref=0, type="window_grid", lod="strip")
    cells = []
    for a in acols:
        for b in range(max(1, prow[0]), min(F.B - 1, prow[1]) + 1):
            r = int(S[a, b])
            if r < 2 or not F.V[a, b, r - 1]: continue
            cells.append((a, b, r))
    if not cells: return 0
    st.ref = {}   # per-cell planes: write world cells through a volume stamp instead
    vs = STC.Stamp("volume", p["id"], STC.L_OPEN, type="window_grid", lod="strip")
    for a, b, r in cells:
        vs.cells[tuple(int(c) for c in F.xyz(a, b, r))] = STC.air()
        vs.cells[tuple(int(c) for c in F.xyz(a, b, r - 1))] = STC.solid(role="glass")
    res = STC.apply(S_, vs)
    if res["rolled_back"]: return 0
    STC.register_glass_by_face(S_, res["glass"], p["id"], (p.get("material") or {}).get("hex"), template="window_grid", lod="strip")
    return len(res["glass"])

def _flat_grid(S_, p, prow, bay=3, storey=4):
    total = 0
    for face in [f for f in (p.get("faces") or ["front"]) if f in S_.faces]:
        F = S_.faces[face]; S = F.surf()
        ys = np.nonzero((S >= 0).any(0))[0]
        if not len(ys): continue
        b0, b1 = (max(1, prow[0]), prow[1]) if prow else (int(ys.min()) + 2, int(ys.max()) - 2)
        ref = int(np.median(S[S >= 0]))
        cols = [a for a in range(F.A) if (S[a, b0:b1 + 1] == ref).mean() > 0.8] if b1 > b0 else []
        if len(cols) < 4: continue
        a_lo, a_hi = cols[0] + 1, cols[-1] - 1                        # corner columns stay solid
        vs = STC.Stamp("volume", p["id"], STC.L_OPEN, type="window_grid", lod="grid")
        for a in range(a_lo, a_hi + 1):
            if a not in cols: continue
            for b in range(b0, b1 + 1):
                if S[a, b] != ref or ref < 2: continue
                q0 = tuple(int(c) for c in F.xyz(a, b, ref)); q1 = tuple(int(c) for c in F.xyz(a, b, ref - 1))
                if (a - a_lo) % bay == 0: vs.cells[q0] = STC.keep(role="frame")
                elif (b - b0) % storey == 0: vs.cells[q0] = STC.keep(role="shadow")
                else: vs.cells[q0] = STC.air(); vs.cells[q1] = STC.solid(role="glass")
        res = STC.apply(S_, vs)
        if res["rolled_back"]: continue
        STC.register_glass_by_face(S_, res["glass"], p["id"], (p.get("material") or {}).get("hex"), template="window_grid", lod="grid")
        total += len(res["glass"])
    return total

# ------------------------------------------------------------------ caps (apex-down stacks of round slices): domes, cones, spires, masts
def caps(S_, ymin=0, min_h=3):
    """every local apex (a column-top cell no 8-neighbour column rises above) above ymin, descended while its slice component
    stays round (or tiny) and grows by <= 2.5x per row: {apex, base_y, R, cx, cz, h}. Sorted by R desc."""
    from scipy import ndimage
    occ = S_.occ; H = occ.shape[1]; has = occ.any(1); ytop = np.where(has, H - 1 - np.argmax(occ[:, ::-1, :], 1), -1)
    mx = ndimage.maximum_filter(ytop, size=3, mode="constant", cval=-1)
    out, seen, LC = [], set(), {}
    def L(yy):
        if yy not in LC:
            lab, _ = ndimage.label(occ[:, yy, :]); LC[yy] = (lab, np.bincount(lab.ravel()))
        return LC[yy]
    for x, z in zip(*np.nonzero((ytop == mx) & (ytop >= max(ymin, 1)))):
        y = int(ytop[x, z])
        if (x, z) in seen: continue
        lab, cnt = L(y); a0 = cnt[lab[x, z]]
        if a0 > 9:                                                       # a flat top / ridge is not an apex: it must narrow upward
            if y < 3: continue
            lb3, cn3 = L(y - 3)
            if not lb3[x, z] or a0 > 0.6 * cn3[lb3[x, z]]: continue
        prev = 0; base = y; c = (x + 0.5, z + 0.5); area = 0; flat = 0; ctop = None
        for yy in range(y, -1, -1):
            lab, cnt = L(yy)
            if not lab[x, z]: break
            a = int(cnt[lab[x, z]])
            if prev and a > 2.5 * prev + 12: break
            if a >= 16: rr = _roundish(lab == lab[x, z])
            else: xs_, zs_ = np.nonzero(lab == lab[x, z]); rr = (xs_.mean() + 0.5, zs_.mean() + 0.5)   # small rows: no shape test
            if rr is None: break
            flat = flat + 1 if (prev and a <= 1.05 * prev and a >= 16) else 0   # thin masts are not drums
            if flat >= 3: break                                          # a vertical drum / shaft below the cap
            if ctop is None: ctop = rr
            prev, base, c, area = a, yy, rr, a
        if flat >= 3: base += 2
        h = y - base + 1
        if h < min_h: continue
        R = float(np.sqrt(area / np.pi))
        for xx in range(int(c[0] - R) - 1, int(c[0] + R) + 2):
            for zz in range(int(c[1] - R) - 1, int(c[1] + R) + 2): seen.add((xx, zz))
        ax_, az_ = (int(ctop[0]), int(ctop[1])) if ctop is not None else (int(x), int(z))
        if not occ[ax_, y, az_]: ax_, az_ = int(x), int(z)
        out.append({"apex": (ax_, y, az_), "base_y": base, "R": R, "cx": c[0], "cz": c[1], "h": h})
    return sorted(out, key=lambda d: -d["R"])

# ------------------------------------------------------------------ 13. dome (ribs + crown slot; the ring stairs come from roof.revolve)
def dome(S_, ctx, part=None):
    """for every dome part: the largest caps with R >= 2 and h <= 1.8 R (a dome, not a spire) get meridian ribs on their
    sky-exposed surface (8 meridians, 12 when R >= 8; role trim, owned by the dome part) when R >= 4, and a finial slot at
    apex + 1 (template 12). The profile itself stays the mesh's; roof.revolve puts the ring stairs on it."""
    domes = [p for p in ctx["plist"] if p.get("vtype") == "dome" or p["type"] == "dome"]
    if not domes: return {"n": 0, "resolvable": []}
    cs = [c for c in caps(S_, ctx.get("roof_ymin", 0)) if c["R"] >= 2 and c["h"] <= 1.8 * c["R"] + 1]
    n = {"ribs": 0, "domes": 0}; ctop = column_top(S_.occ); hit = set()
    for p, c in zip(sorted(domes, key=lambda q: -q.get("count", 1)) * 4, cs[:sum(q.get("count", 1) for q in domes)]):
        S_.finial_slots.append({"at": (c["apex"][0], c["apex"][1] + 1, c["apex"][2]), "R": c["R"], "part": p["id"]})
        n["domes"] += 1; hit.add(p["id"])
        if c["R"] < 4: continue
        k = 12 if c["R"] >= 8 else 8
        st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="dome", lod=f"ribs{k}")
        R = int(np.ceil(c["R"])) + 1
        for x in range(int(c["cx"]) - R, int(c["cx"]) + R + 1):
            for z in range(int(c["cz"]) - R, int(c["cz"]) + R + 1):
                if not (0 <= x < S_.W and 0 <= z < S_.D): continue
                ys = np.nonzero(ctop[x, c["base_y"]:c["apex"][1] + 1, z])[0]
                if not len(ys): continue
                y = c["base_y"] + int(ys[0]); dx, dz = x + 0.5 - c["cx"], z + 0.5 - c["cz"]; r = np.hypot(dx, dz)
                if r < 1.0: continue
                ang = np.arctan2(dz, dx) * k / (2 * np.pi); off = abs(ang - round(ang)) * 2 * np.pi * r / k   # arc distance to a meridian
                if off < 0.5: st.cells[(x, y, z)] = STC.keep(role="trim")
        r_ = STC.apply(S_, st, guard=False); n["ribs"] += r_["written"]
    return {"n": n["ribs"] + n["domes"], "lod": "dome", "hit": sorted(hit), "resolvable": sorted(hit), **n}

# ------------------------------------------------------------------ 12. finial (rod / cross on slots and apexes; mast banding)
def finial(S_, ctx, part=None):
    """finial parts (vtype finial / pinnacle key, or a spire part): a 1x1 rod (wall shape, role accent) of h = 2 (R < 4) or
    3 on every finial slot (domes) or, when there are no slots, on the apex of the tallest caps (count of the part); a cross
    when the notes say cross (arms at 2h/3 along x). A spire part whose cap is a thin mast (R <= 2.5, h >= 12) gets bands:
    every 4th row of the mast recoloured (role trim). Rods only stand on solid cells and stay inside the grid."""
    fins = [p for p in ctx["plist"] if p.get("vtype") == "finial" or p["type"] == "pinnacle"]
    spires = [p for p in ctx["plist"] if p.get("vtype") == "spire" or p["type"] == "spire"]
    if not fins and not spires: return {"n": 0, "resolvable": []}
    n = {"rods": 0, "bands": 0}; cs = caps(S_, ctx.get("roof_ymin", 0))
    for p in spires:
        for c in [c for c in cs if c["R"] <= 2.5 and c["h"] >= 12][:max(1, p.get("count", 1))]:
            st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="finial", lod="mast_bands")
            x, y0, z = c["apex"]
            for y in range(c["base_y"], y0 + 1):
                if (y - c["base_y"]) % 4 == 3:
                    for dx in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            q = (x + dx, y, z + dz)
                            if 0 <= q[0] < S_.W and 0 <= q[2] < S_.D and S_.occ[q]: st.cells[q] = STC.keep(role="trim")
            n["bands"] += STC.apply(S_, st, guard=False)["written"]
    used = set(); hit = set(p["id"] for p in spires if n["bands"]); res_ = set(hit)
    Hh = S_.occ.shape[1]
    def buildable(q):   # a rod needs headroom under the world / grid top and a solid cell to stand on
        x, y, z = q; return 0 <= x < S_.W and 0 <= z < S_.D and 0 < y < Hh - 1 and bool(S_.occ[x, y - 1, z])
    for p in fins:   # each slot / apex goes to one finial part (a second part takes the next free ones, not the same apexes)
        k_ = max(1, p.get("count", 1))
        free = [d["at"] for d in sorted(S_.finial_slots, key=lambda d: -d["R"]) if d["at"] not in used]
        if not free: free = [(c["apex"][0], c["apex"][1] + 1, c["apex"][2]) for c in cs if c["R"] >= 1.5]
        free = [q for q in free if q not in used] or [(c["apex"][0], c["apex"][1] + 1, c["apex"][2]) for c in cs if c["R"] < 1.5]   # then small pinnacle caps
        slots = [q for q in free if q not in used][:k_]; used |= set(slots)
        if any(buildable(q) for q in slots): res_.add(p["id"])   # D5 host: a slot a rod can stand on (headroom, solid below)
        cross = "cross" in ((p.get("notes") or "") + p["id"]).lower()
        for (x, y, z) in slots:
            if not (0 < y < S_.occ.shape[1] - 1) or not S_.occ[x, y - 1, z]: continue
            h = min(3, S_.occ.shape[1] - 1 - y)
            st = STC.Stamp("volume", p["id"], STC.L_ADDON, type="finial", lod="cross" if cross else "rod")
            for k in range(h): st.cells[(x, y + k, z)] = STC.solid("wall", role="accent")
            if cross and h >= 3:
                for dx in (-1, 1):
                    if 0 <= x + dx < S_.W: st.cells[(x + dx, y + 2 * h // 3, z)] = STC.solid("wall", role="accent")
            w_ = STC.apply(S_, st, guard=False)["written"]
            if w_: n["rods"] += 1; hit.add(p["id"])
    return {"n": n["rods"] + n["bands"], "lod": "finial", "hit": sorted(hit), "resolvable": sorted(res_), **n}

# ------------------------------------------------------------------ face helpers for courses (plinth / cornice / string course)
def _faces_of(p):
    fl = [f for f in (p.get("faces") or []) if f in ("front", "back", "right", "left")]
    return fl or ["front", "back", "right", "left"]

def _course(S_, p, face, rows, layer, lod, skip_a=()):
    """a horizontal course on a face: rows {b: (k, Cell)}; only on columns whose surface is flat within one cell over the rows
    and where the course cells are air (no overhang there already); ref = the most proud surface of the column over the rows
    (rows one cell back are filled up to the course, so a noisy wall base gets a continuous course)"""
    F = S_.faces[face]; S = F.surf(); st = STC.Stamp("volume", p["id"], layer, type=lod.split(":")[0], lod=lod)
    bs = sorted(rows)
    for a in range(F.A):
        if a in skip_a or not all(0 <= b < F.B for b in bs): continue
        sv = [int(S[a, b]) for b in bs]
        if min(sv) < 0 or max(sv) - min(sv) > 1: continue          # flat within one cell (mesh noise at a wall base)
        r = max(sv)                                                  # the course runs at the most proud surface ...
        ok = True; cells = {}
        for b, (k, cell) in rows.items():
            n_ = r + k
            if not (0 <= n_ < F.N): ok = False; break
            if k > 0 and F.V[a, b, n_]: ok = False; break
            cells[tuple(int(c) for c in F.xyz(a, b, n_))] = cell
            if k > 0:                                                # ... and a row one cell back is filled up to it
                for m in range(int(S[a, b]) + 1, n_):
                    cells[tuple(int(c) for c in F.xyz(a, b, m))] = STC.solid(role=cell.role)
        if ok: st.cells.update(cells)
    if not st.cells: return 0
    return STC.apply(S_, st, guard=False)["written"]

def wall_top(F):
    """the face's wall top: per column the top of the contiguous run (from the lowest occupied row) at the column's base plane;
    the median over columns (the roof / setbacks above it step in)"""
    S = F.surf(); zs = []
    for a in range(F.A):
        col = S[a]; bs = np.nonzero(col >= 0)[0]
        if len(bs) < 3: continue
        b = int(bs[0]); r = col[b]
        while b + 1 < F.B and col[b + 1] == r: b += 1
        zs.append(b)
    return int(np.median(zs)) if zs else 0

def _door_cols(S_, face):
    out = set()
    for o in S_.stamped:
        if o["face"] == face and o["type"] in ("door", "portal"):
            out |= set(range(o["a0"] - 1, o["a0"] + o["w"] + 1))
    return out

# ------------------------------------------------------------------ 3. plinth (proud base course + water table)
def plinth(S_, ctx, part=None):
    """plinth parts: on every listed face, rows 0..h-1 get a proud course at n=+1 (role shadow) and row h a water table
    (stairs half=bottom facing in, role trim) at n=+1; h = clamp(round(H/12), 1, 3); proud only when the wall is >= 8 tall,
    otherwise a darker flush course (recolour n=0). Door columns are skipped."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "plinth" or p["type"] == "plinth"]
    if not ps: return {"n": 0}
    Hb = ctx.get("b_wall", 8); h = int(np.clip(round(Hb / 12.0), 1, 3)); n = 0
    from scipy import ndimage
    lab, k = ndimage.label(S_.occ[:, 0, :])
    if k:
        big = lab == 1 + int(np.argmax(np.bincount(lab.ravel())[1:])); c = _roundish(big, strict=True)
        if c is not None and Hb >= 8:                                  # round host: a ring course + a water table facing the axis
            p = ps[0]; st = STC.Stamp("volume", p["id"], STC.L_ARTIC, type="plinth", lod=f"ring:h{h}")
            ring = ndimage.binary_dilation(big) & ~big
            for x, z in zip(*np.nonzero(ring)):
                for y in range(h): st.cells[(int(x), y, int(z))] = STC.solid(role="shadow")
                dx, dz = x + 0.5 - c[0], z + 0.5 - c[1]
                f = ("west" if dx > 0 else "east") if abs(dx) >= abs(dz) else ("north" if dz > 0 else "south")
                if h < S_.occ.shape[1] and not S_.occ[x, h, z]: st.cells[(int(x), h, int(z))] = STC.solid("stairs", role="trim", facing=f, half="bottom")
            return {"n": STC.apply(S_, st, guard=False)["written"], "lod": f"ring:h{h}"}
    p = ps[0]; P = ctx.get("P") or {}
    hull, sym, fa = plinth_hull(S_.occ, h, symmetric=_part_symmetric(p, P))
    cols = plinth_columns(S_, ctx, p)
    if cols is not None:                                               # a base under one block: only that block's columns
        c0, c1 = cols; keep = np.zeros_like(hull); keep[max(0, c0):c1 + 1, :] = True; hull = hull & keep; sym = False; fa = None
    if not hull.any(): return {"n": 0}
    st = STC.Stamp("volume", p["id"], STC.L_ARTIC, type="plinth", lod=f"outline:h{h}{':sym' if sym else ''}")
    doors = _door_cells(S_, fa)
    W, H, D = S_.occ.shape; N4 = ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north"))
    ring = ndimage.binary_dilation(hull, ndimage.generate_binary_structure(2, 1)) & ~hull
    for x, z in sorted(zip(*np.nonzero(ring | hull))):
        x, z = int(x), int(z)
        if (x, z) in doors: continue
        on_ring = bool(ring[x, z])
        if Hb >= 8:
            for y in range(h):                                         # proud course; notches in the hull filled up to it
                if (on_ring or hull[x, z]) and not S_.occ[x, y, z]: st.cells[(x, y, z)] = STC.solid(role="shadow")
            if on_ring and h < H and not S_.occ[x, h, z]:              # water table: stairs facing the building
                f = next((nm for dx, dz, nm in N4 if 0 <= x + dx < W and 0 <= z + dz < D and hull[x + dx, z + dz]), None)
                if f is None:                                          # outer corner: the diagonal's x side (mc_map turns it)
                    f = next((nm for dx, dz, nm in N4 for sz in (-1, 1) if dz == 0 and 0 <= x + dx < W and 0 <= z + sz < D and hull[x + dx, z + sz]), None)
                if f: st.cells[(x, h, z)] = STC.solid("stairs", role="trim", facing=f, half="bottom")
        elif not on_ring:                                              # low wall: a darker flush course on the outline cells
            edge = any(not (0 <= x + dx < W and 0 <= z + dz < D) or not hull[x + dx, z + dz] for dx, dz, _ in N4)
            for y in range(h):
                if edge and S_.occ[x, y, z]: st.cells[(x, y, z)] = STC.keep(role="shadow")
    if not st.cells: return {"n": 0}
    return {"n": STC.apply(S_, st, guard=False)["written"], "lod": st.lod}

PLINTH_PART_SHARE = 0.6   # a plinth part whose photo box spans less of the subject's width than this is a block's base
def plinth_columns(S_, ctx, p):
    """the x-columns a plinth part covers when it belongs to one block (structured extent == "part", or no extent given and its
    photo box spans < PLINTH_PART_SHARE of the subject); None for a whole-building plinth"""
    if p.get("extent") == "whole": return None
    cols = photo_cols(S_, ctx.get("plist") or [], p.get("photo_box"))
    if not cols: return None
    xs = np.nonzero(S_.occ.any(axis=(1, 2)))[0]; span = xs.max() - xs.min() + 1
    if p.get("extent") == "part" or (cols[1] - cols[0] + 1) < PLINTH_PART_SHARE * span: return (cols[0] - 1, cols[1] + 1)
    return None

def _part_symmetric(p, P):
    lay = p.get("layout") or {}
    for v in (lay.get("symmetric"), p.get("symmetric")):
        if v is not None: return bool(v)
    return P.get("symmetry") in ("bilateral", "near")

PLINTH_SYM_MIN = 0.75   # a part the parts list marks symmetric: the hull is mirrored when the massing mirrors at least this well
def plinth_hull(occ, h, symmetric=False):
    """the plinth's footprint: ground components (>= 5% of the largest) over rows 0..h, one closing step (1-cell mesh notches);
    when the part is marked symmetric and the massing mirrors (>= PLINTH_SYM_MIN about its bbox centre), the union with its mirror
    image about the footprint's own mirror line (footprint_axis), so a one-sided minaret / wing gets a matching plinth bump on
    the other side. Returns (mask, sym, axis)."""
    base = occ[:, :h + 1, :].any(1)
    lab, k = ndimage.label(base)
    if not k: return base, False, None
    sz = np.bincount(lab.ravel()); sz[0] = 0; base = sz[lab] >= max(4, 0.05 * sz.max())
    base = ndimage.binary_closing(np.pad(base, 1), ndimage.generate_binary_structure(2, 1))[1:-1, 1:-1] | base
    if not symmetric: return base, False, None
    fa = footprint_axis(base, axes=(0,))   # the parts list's symmetry is left-right in the photo (front = +z): a mirror across x
    if fa is None: return base, False, None
    i, m, _ = fa
    xs, zs = np.nonzero(base); q = [xs.copy(), zs.copy()]; q[i] = m - q[i]
    ok = (q[i] >= 0) & (q[i] < base.shape[i]); out = base.copy(); out[q[0][ok], q[1][ok]] = True
    return out, True, fa

def footprint_axis(base, thr=PLINTH_SYM_MIN, axes=(0, 1)):
    """the footprint's own mirror line (2-D): (i = 0 for x / 1 for z, m, share) maximising the share of cells whose mirror
    (c -> m - c) lands on the footprint (exact, then within one cell), over every candidate plane on both axes; ties -> the
    bbox centre, then the smaller m; the threshold applies to the one-cell-tolerant share. A one-sided minaret or wing skews the bounding box but not the main mass's axis. None below thr."""
    xs, zs = np.nonzero(base)
    if not len(xs): return None
    dil = ndimage.binary_dilation(base, np.ones((3, 3), bool)); best = None
    for i, c in ((0, xs), (1, zs)):
        if i not in axes: continue
        o = zs if i == 0 else xs; mb = int(c.min() + c.max())
        for m in range(int(2 * c.min()), int(2 * c.max()) + 1):
            q = m - c; ok = (q >= 0) & (q < base.shape[i]); hit = np.zeros(len(c), bool); ex = np.zeros(len(c), bool)
            hit[ok] = dil[q[ok], o[ok]] if i == 0 else dil[o[ok], q[ok]]
            ex[ok] = base[q[ok], o[ok]] if i == 0 else base[o[ok], q[ok]]
            sc = (round(float(ex.mean()), 6), round(float(hit.mean()), 6), -abs(m - mb), -m)   # exact first: the tolerant share plateaus
            if best is None or sc > best[0]: best = (sc, i, m)
    sc, i, m = best
    return (i, m, sc[1]) if sc[1] >= thr else None

def _door_cells(S_, fa):
    """ground (x, z) cells in front of stamped doors / portals (one column wider each side); mirrored too about a symmetric hull's axis fa"""
    out = set()
    for o in S_.stamped:
        if o["type"] not in ("door", "portal") or o["b0"] > 1: continue
        F = S_.faces[o["face"]]; r = F.surf()
        for a in range(o["a0"] - 1, o["a0"] + o["w"] + 1):
            if not (0 <= a < F.A): continue
            n0 = int(r[a, o["b0"]]) if r[a, o["b0"]] >= 0 else 0
            for dn in (0, 1, 2):
                x, _, z = F.xyz(a, 0, n0 + dn); out.add((int(x), int(z)))
    if fa is not None and out:
        i, m, _ = fa; out |= {((m - x) if i == 0 else x, z if i == 0 else (m - z)) for x, z in out}
    return out

def _face_cell(c, face):
    """face-relative facings resolved for a volume stamp"""
    if c.shape in ("stairs", "trapdoor") and c.state.get("facing") in ("in", "out", "left", "right"):
        st = dict(c.state, facing=STC.world_facing(face, c.state["facing"])); c2 = STC.Cell(c.op, c.shape, c.role, c.through, c.protect, **st); return c2
    return c

# ------------------------------------------------------------------ 4. cornice (+ string course)
def cornice(S_, ctx, part=None):
    """cornice parts: at the wall top z (the typical wall top) on every listed face, row z at n=+1 a full block and row z-1
    at n=+1 stairs half=top facing in (role trim), when the wall is >= 12 tall; 6..11: one top slab at row z, n=+1.
    String courses (type string_course / role string): a top slab at n=+1 on each storey line (one under each stamped
    window row above the ground floor; else at mid-height). Only on flat columns where nothing already overhangs."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "cornice" or p["type"] in ("cornice", "string_course")]
    if not ps: return {"n": 0}
    n = {"cornice": 0, "string": 0}
    for p in ps:
        string = p["type"] == "string_course" or (p.get("fields") or {}).get("role") == "string" or p.get("role") == "string"
        for face in _faces_of(p):
            z = wall_top(S_.faces[face])
            if string:
                lines = sorted({o["b0"] - 1 for o in S_.stamped if o["face"] == face and o["type"] in WINDOW_T and o["b0"] > 3}) or [z // 2]
                skip = set()
                for o in S_.stamped:
                    if o["face"] == face: skip |= set(range(o["a0"] - 1, o["a0"] + o["w"] + 1))
                for b in lines[:4]:
                    n["string"] += _course(S_, p, face, {b: (1, STC.solid("slab", role="trim", half="top"))}, STC.L_TRIM, "string", skip_a=skip)
            elif z >= 12:
                rows = {z: (1, STC.solid(role="trim")), z - 1: (1, _face_cell(STC.solid("stairs", role="trim", facing="in", half="top"), face))}
                n["cornice"] += _course(S_, p, face, rows, STC.L_TRIM, "cornice:2row")
            elif z >= 6:
                n["cornice"] += _course(S_, p, face, {z: (1, STC.solid("slab", role="trim", half="top"))}, STC.L_TRIM, "cornice:slab")
    return {"n": n["cornice"] + n["string"], "lod": "cornice", **n}

# ------------------------------------------------------------------ 11. chimney (cap on mesh stacks)
def chimney(S_, ctx, part=None):
    """chimney parts: mesh stacks = caps with R <= 2, 2 <= h, standing above the wall top (not the tallest mast); each gets a
    cap: a top-half slab ring one cell wider at the top row (laterally attached, role trim) and the top centre cell role
    shadow (the flue). No mesh stack -> journalled, nothing invented."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "chimney" or p["type"] == "chimney"]
    if not ps: return {"n": 0}
    want = sum(p.get("count", 1) for p in ps); z = int(ctx.get("b_wall", 8))
    cs = [c for c in caps(S_, z, min_h=2) if c["R"] <= 2.0 and c["h"] <= 12][:want]
    n = 0
    for i, c in enumerate(cs):
        p = ps[min(i, len(ps) - 1)]; x0, y, z0 = c["apex"]
        st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="chimney", lod="cap")
        top = [(x, z) for x in range(S_.W) for z in range(S_.D) if abs(x + 0.5 - c["cx"]) <= c["R"] + 0.5 and abs(z + 0.5 - c["cz"]) <= c["R"] + 0.5 and S_.occ[x, y, z]]
        ring = {(x + dx, z + dz) for x, z in top for dx in (-1, 0, 1) for dz in (-1, 0, 1)} - set(top)
        for x, z in ring:
            if 0 <= x < S_.W and 0 <= z < S_.D and not S_.occ[x, y, z]: st.cells[(x, y, z)] = STC.solid("slab", role="trim", half="top")
        st.cells[(x0, y, z0)] = STC.keep(role="shadow")
        n += STC.apply(S_, st, guard=False)["written"]
    return {"n": n, "lod": "cap", "stacks": len(cs)}

# ------------------------------------------------------------------ 18. wall_pattern (banding / timber frame), recolour only
def wall_pattern(S_, ctx, part=None):
    """wall_pattern parts (style field, else the notes: timber / half-timber / log -> timber, else banding): recolour the
    surface cells (n = surf) of flat columns on the listed faces, protect, never an owned cell (openings keep theirs), net
    cell change 0. banding: every 4th row (2 when the notes say stripes / ablaq / alternating) role accent. timber: posts at
    every 3rd column + the last (log, axis y), beams on the bottom row, the wall top and each stamped window row's sill and
    lintel line (log, axis u), role accent."""
    ps = [p for p in ctx["plist"] if p.get("vtype") == "wall_pattern" or p["type"] == "wall_pattern"]
    n = 0
    for p in ps:
        txt = ((p.get("notes") or "") + " " + p["id"]).lower(); style = p.get("style") or (p.get("fields") or {}).get("style")
        if not style: style = "timber" if any(w in txt for w in ("timber", "fachwerk", "beam", "log")) else "banding"
        period = 2 if any(w in txt for w in ("stripe", "ablaq", "alternat")) else 4
        for face in _faces_of(p):
            F = S_.faces[face]; S = F.surf(); z = wall_top(F)
            st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="wall_pattern", lod=style)
            ys = np.nonzero((S >= 0).any(0))[0]
            if not len(ys): continue
            b_lo = int(ys.min()); cols = [a for a in range(F.A) if (S[a, b_lo:z + 1] >= 0).all()]
            if len(cols) < 3: continue
            lines = {b_lo, z} | {o["b0"] - 1 for o in S_.stamped if o["face"] == face} | {o["b0"] + o["h"] for o in S_.stamped if o["face"] == face}
            for a in cols:
                post = style == "timber" and ((a - cols[0]) % 3 == 0 or a == cols[-1])
                for b in range(b_lo, z + 1):
                    r = int(S[a, b]); q = tuple(int(c) for c in F.xyz(a, b, r))
                    if r < 0 or q in S_.own: continue
                    if style == "timber":
                        if b in lines: st.cells[q] = STC.keep("log", role="accent", protect=True, axis="u")
                        elif post: st.cells[q] = STC.keep("log", role="accent", protect=True, axis="y")
                    elif (b - b_lo) % period == period - 1:
                        st.cells[q] = STC.keep(role="accent", protect=True)
            if st.cells:
                for q, c in list(st.cells.items()):
                    if c.shape == "log": c.state["axis"] = STC.world_axis(face, c.state["axis"])
                n += STC.apply(S_, st, guard=False)["written"]
    return {"n": n, "lod": "pattern"}

# run order: round_mass (massing refit, before anything is laid on the outline), openings-derived (layer 30/40), then the soft refits
REGISTRY = {"round_mass": round_mass, "roof_rebuild": roof_rebuild, "window_grid": window_grid, "opening_trim": opening_trim, "plinth": plinth, "cornice": cornice, "chimney": chimney,
            "wall_pattern": wall_pattern,
            "dome": dome, "finial": finial, "roof_revolve": roof_revolve, "roof_skin": roof_skin}

# ------------------------------------------------------------------ default / flagged (acceptance criteria D, accept_checks.py)
# DEFAULT runs unless settings.stencil_templates says otherwise; FLAGGED only with "all" or by name.
from . import templates_v2b as TVB
REGISTRY.update(TVB.REGISTRY_B)
# Opus q4/q5 (fd-work/templates-impl/opus): finial passes D3-D8 on all four subjects -> default; plinth (mosque D6 17.0),
# roof_revolve (rapunzel D6 19.2, cathedral 11.0) and opening_trim (cathedral D6 +19 over its per-line opening baseline) and
# the whole second batch (too little evidence / D5 misses) stay flagged until they pass on every subject. cornice, chimney and
# wall_pattern never trigger on the four regression subjects (Opus q3: FLAG pending D5 / D7 numbers): flagged too.
# Opus q6: with roof_revolve flagged, roof_skin takes the mosque's round roofs and fails D6 (8.9): flagged too until it
# leaves revolve-candidate (round-footprint) roofs alone whether or not revolve runs.
# Round 5 (2026-11-28, new regression meshes; docs/HANDOFF-stamping-v2.md): symmetric opening layouts (opening_trim), outline /
# symmetric-hull plinth, twin round roofs from one stencil (roof_revolve) and roof_skin leaving round roofs to revolve: all four
# pass D3-D8 on cathedral_l96, mosque, rapunzel_tower_v2 and cn_tower -> default.
FLAGGED = set(TVB.REGISTRY_B) | {"cornice", "chimney", "wall_pattern", "roof_rebuild"}   # roof_rebuild: new (2026-11-29), until D3-D8   # round_mass (2026-11-28): passes D3-D8 where it fires (CN pod) -> default
def enabled(which="default"):
    """template names to run: "default" (everything not FLAGGED), "all", or a comma list ("default" may be one item)"""
    v = (which or "default").strip()
    if v == "default": return [n for n in REGISTRY if n not in FLAGGED]
    if v == "all": return list(REGISTRY)
    want = set(v.split(","))
    return [n for n in REGISTRY if n in want or ("default" in want and n not in FLAGGED)]

def _vt(p, *names):
    return p.get("vtype") in names or p.get("type") in names

TRIGGERS = {   # parts a template is meant to act on (hit rate D5); geometry-driven templates (roof_skin / revolve) have none
    "window_grid": lambda p: _vt(p, "window_grid") or (p.get("type") in ("opening.rect", "opening.lancet") and grid_worded(p)),
    "plinth": lambda p: _vt(p, "plinth"), "cornice": lambda p: _vt(p, "cornice", "string_course"),
    "chimney": lambda p: _vt(p, "chimney"), "wall_pattern": lambda p: _vt(p, "wall_pattern"), "dome": lambda p: _vt(p, "dome"),
    "finial": lambda p: _vt(p, "finial", "pinnacle", "spire"),
    "round_mass": round_part,
    "roof_rebuild": rebuild_part,
}
D3_LIMIT = {"roof_rebuild": 8.0}   # massing rebuilds change more than a surface refit: per-template net-change limit (%), default 3
TRIGGERS.update({k: v for k, v in TVB.TRIGGERS_B.items() if v})
def tried(name, ctx, S_):
    if name == "opening_trim": return {o["part"] for o in S_.stamped if o.get("part") and o["type"] in WINDOW_T + DOOR_T and o["rows"]}
    if name == "arcade_trim": return {o["part"] for o in S_.stamped if o.get("part") and o["type"] == "arcade" and o["rows"]}
    f = TRIGGERS.get(name)
    return {p["id"] for p in ctx["plist"] if f(p)} if f else set()
