#!/usr/bin/env python3
"""Block-native stencils for the stamping redesign (DESIGN.md P3). Pure functions, no I/O, no subject knowledge.

A stencil is drawn on a face in its own cell grid: i = 0..w-1 left->right (face a), j = 0..h-1 bottom->top (face b).
    {"type", "lod", "w", "h",
     "cut":   {(i, j): depth}   cells recessed `depth` blocks behind the local wall plane (1 = the face block removed),
     "add":   {(i, j): k}       cells standing k blocks proud of the plane (j may exceed h-1: a gable over a portal),
     "glass": {(i, j), ...}     cut cells whose recess floor takes glass (window-only glass),
     "door":  [(i, j), ...]     cut cells that take the door leaves (innermost step of a portal),
     "open":  {(i, j), ...}     reserved: through-cut cells (not used: open parts are recessed deep, see DESIGN.md)}
Every type degrades to a smaller-size fallback (LOD) so a 1-2 block opening never turns into a smeared blob:
    lancet   w>=3 pointed head (stepped), odd w>=5 a central mullion at depth 1; w<=2 a plain slot
    rect     plain recess, glass on the floor
    round    r<1.5 square; r<3 disc d2; r<4.5 disc d3 + 4 spokes + hub (tracery at depth 1)
    rose     as round; r>=4.5 rim proud +1, glass d3, hub + 8 (r<7) or 12 spokes at depth 1
    portal   1-3 stepped pointed archivolts (by width), door at the innermost step, a proud gable over 2+ steps
    arcade   n lights (width 2 or 1, gap 1) recessed d3, no glass
    belfry   lancet d3 with louvre slats (depth 1) every other row when h>=4, no glass
    niche    pointed d1, no glass
"""
import math

def _pointed_rows(w, h):
    """per row j: (lo, hi) inclusive cell range of a pointed (gothic) opening of width w, height h; stepped head"""
    hh = max(0, (w + 1) // 2 - 1) if w >= 3 else 0
    hh = min(hh, max(0, h - 2))
    rows = {}
    for j in range(h):
        r = h - 1 - j                       # 0 = top row
        inset = (hh - r) if r < hh else 0
        inset = max(0, inset)
        if r < hh: inset = hh - r          # top row narrowest
        lo, hi = inset, w - 1 - inset
        if lo > hi: lo = hi = (w - 1) // 2
        rows[j] = (lo, hi)
    return rows, hh

def _new(t, lod, w, h):
    return {"type": t, "lod": lod, "w": int(w), "h": int(h), "cut": {}, "add": {}, "glass": set(), "door": [], "open": set()}

def lancet(w, h, depth=2, glass=True, mullion=True):
    w, h = max(1, int(w)), max(1, int(h))
    if w <= 2 or h < 5:          # a pointed head needs >= 3x5 (Opus Q3); a 2-wide pointed type is narrowed to a 1-wide slot
        w = 1 if w <= 2 else w
        s = _new("opening.lancet", "slot", w, h)
        for i in range(w):
            for j in range(h): s["cut"][(i, j)] = depth; glass and s["glass"].add((i, j))
        return s
    rows, hh = _pointed_rows(w, h)
    s = _new("opening.lancet", "pointed" + ("+mullion" if (mullion and w % 2 == 1 and w >= 5) else ""), w, h)
    mc = w // 2 if (mullion and w % 2 == 1 and w >= 5) else None
    for j, (lo, hi) in rows.items():
        for i in range(lo, hi + 1):
            if mc is not None and i == mc and j < h - hh:   # mullion up to the springing line
                s["cut"][(i, j)] = 1; continue
            s["cut"][(i, j)] = depth
            if glass: s["glass"].add((i, j))
    return s

def rect(w, h, depth=2, glass=True):
    s = _new("opening.rect", "rect", w, h)
    for i in range(int(w)):
        for j in range(int(h)):
            s["cut"][(i, j)] = depth
            if glass: s["glass"].add((i, j))
    return s

def round_window(w, h, rose=False):
    d = max(1, min(int(w), int(h))); r = d / 2.0; t = "opening.rose" if rose else "opening.round"
    if r < 1.5:
        s = rect(d, d, 2); s["type"] = t; s["lod"] = "square"; return s
    c = (d - 1) / 2.0
    dist = {(i, j): math.hypot(i - c, j - c) for i in range(d) for j in range(d)}
    if r < 3:
        s = _new(t, "disc", d, d)
        for k, dd in dist.items():
            if dd <= r - 0.25: s["cut"][k] = 2; s["glass"].add(k)
        return s
    if r < 4.5 or not rose:
        s = _new(t, "disc+cross", d, d)
        for (i, j), dd in dist.items():
            if dd > r - 0.25: continue
            spoke = abs(i - c) < 0.6 or abs(j - c) < 0.6
            if spoke or dd <= 0.8: s["cut"][(i, j)] = 1
            else: s["cut"][(i, j)] = 3; s["glass"].add((i, j))
        return s
    n = 8 if r < 7 else 12
    s = _new(t, f"rose{n}", d, d)
    for (i, j), dd in dist.items():
        if dd > r - 0.25: continue
        if dd > r - 1.25: s["add"][(i, j)] = 1; continue          # proud rim
        if dd <= 1.2: s["cut"][(i, j)] = 1; continue                # hub
        ang = math.atan2(j - c, i - c); step = 2 * math.pi / n
        off = abs(((ang + step / 2) % step) - step / 2) * dd       # distance (cells) to the nearest spoke line
        if off < 0.55: s["cut"][(i, j)] = 1
        else: s["cut"][(i, j)] = 3; s["glass"].add((i, j))
    return s

def portal(w, h, gable=True):
    w, h = max(1, int(w)), max(2, int(h))
    steps = 1 if w < 5 else (2 if w < 7 else 3)
    s = _new("portal", f"archivolt{steps}", w, h)
    for st in range(steps):
        iw, ih = w - 2 * st, h - st
        if iw < 1 or ih < 2: steps = st; break
        rows, _ = _pointed_rows(iw, ih)
        for j, (lo, hi) in rows.items():
            for i in range(lo, hi + 1): s["cut"][(i + st, j)] = min(4, st + 2)
    inner = steps - 1; iw = w - 2 * inner
    dw = 2 if (iw >= 2 and iw % 2 == 0) else 1; i0 = inner + (iw - dw) // 2   # centred: a double door only in an even width
    s["door"] = [(i, j) for i in range(i0, i0 + dw) for j in range(2)]
    s["lod"] = f"archivolt{steps}"
    if gable and steps >= 2:                                        # wimperg: a proud triangle over the arch
        c = (w - 1) / 2.0; half = w // 2
        for t in range(half + 1):
            hw = half - t
            for i in range(w):
                if abs(i - c) <= hw + 0.01 and (i, h + t) not in s["cut"]: s["add"][(i, h + t)] = 1
    return s

def arcade(w, h, lights=None, depth=3):
    w, h = max(1, int(w)), max(1, int(h))
    n = int(lights) if lights else max(1, (w + 1) // 3)
    lw = 2 if 3 * n - 1 <= w else 1
    while n > 1 and n * lw + (n - 1) > w: n -= 1
    span = n * lw + (n - 1); off = (w - span) // 2
    s = _new("arcade", f"{n}x{lw}", w, h)
    for k in range(n):
        sub = lancet(lw, h, depth, glass=False, mullion=False)
        for (i, j), d in sub["cut"].items(): s["cut"][(off + k * (lw + 1) + i, j)] = d
    return s

def belfry(w, h):
    s = lancet(w, h, 3, glass=False, mullion=False); s["type"] = "belfry_opening"
    if h >= 4:
        rows, hh = _pointed_rows(max(1, int(w)), int(h))
        for (i, j) in list(s["cut"]):
            if 1 <= j < h - max(hh, 1) and j % 2 == 1: s["cut"][(i, j)] = 1   # louvre slat
        s["lod"] += "+louvres"
    return s

def niche(w, h):
    s = lancet(w, h, 1, glass=False, mullion=False); s["type"] = "niche"; return s

OPENING_TYPES = ("opening.rect", "opening.lancet", "opening.round", "opening.rose", "portal", "door", "arcade", "belfry_opening", "niche")

def for_type(t, w, h, lights=None, arch=False):
    """stencil for a parts-list type at a detected size (w, h in blocks)"""
    if t == "opening.rose": return round_window(w, h, rose=True)
    if t == "opening.round": return round_window(w, h, rose=False)
    if t in ("portal", "door"): return portal(w, h, gable=(t == "portal"))
    if t == "arcade": return arcade(w, h, lights)
    if t == "belfry_opening": return belfry(w, h)
    if t == "niche": return niche(w, h)
    if t == "opening.lancet" or (t == "opening.rect" and arch): return lancet(w, h)
    return rect(w, h)

def cells(s):
    """all (i, j) the stencil touches (cut + add)"""
    return set(s["cut"]) | set(s["add"])
