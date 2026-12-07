"""Tier-1 templates, second batch (Opus q2 spec 5, 9, 10, 14, 15, 16, 19, 20) on the stencil v2 canvas.

Refits act on what the legacy procedural pass built (or on the mesh where it built nothing) and only ever add trim, caps and
shapes; new templates (pilaster / quoin, column, dormer, balcony ring) build from the face / slice geometry. All of them
start FLAGGED in templates_v2 (settings.stencil_templates "all" or by name runs them) until they pass acceptance."""
import numpy as np
from . import stencil as STC
from scipy import ndimage

def _vt(p, *names):
    return p.get("vtype") in names or p.get("type") in names

def _faces(p):
    fl = [f for f in (p.get("faces") or []) if f in ("front", "back", "right", "left")]
    return fl or ["front", "back", "right", "left"]

def _owned(S_, ids):
    ids = set(ids); return [q for q, w in S_.own.items() if w in ids and S_.occ[q]]

def _cell(S_, q):
    return 0 <= q[0] < S_.W and 0 <= q[1] < S_.occ.shape[1] and 0 <= q[2] < S_.D

FACE_OUT = {"front": (0, 1), "back": (0, -1), "right": (1, 0), "left": (-1, 0)}
W4 = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}

# ------------------------------------------------------------------ 19. arcade refit: capitals on the springing row
def arcade_trim(S_, ctx, part=None):
    """every arcade the legacy stencil stamped on the v2 path: a top slab (role trim) at n=+1 on both pier columns at the
    springing row (the first row narrower than the widest), only where the pier is solid and n=+1 is air. No glass."""
    n = 0; hit = set()
    for o in S_.stamped:
        if o["type"] != "arcade" or not o["rows"]: continue
        F = S_.faces[o["face"]]; rows = o["rows"]; js = sorted(rows); wmax = max(len(rows[j]) for j in js)
        jsp = next((j for j in js if len(rows[j]) < wmax), js[-1])
        rc = o.get("refcol"); rf = (lambda a: rc.get(a, o["ref"])) if rc else (lambda a: o["ref"])
        st = STC.Stamp("face", o["part"], STC.L_TRIM, face=o["face"], a0=o["a0"], b0=o["b0"], ref=rf, type="arcade", lod="capital")
        for i in (-1, o["w"]):
            a, b = o["a0"] + i, o["b0"] + jsp
            if not (0 <= a < F.A and 0 <= b < F.B): continue
            r = rf(a)
            if r is None or not (0 <= r + 1 < F.N) or not F.V[a, b, r] or F.V[a, b, r + 1]: continue
            st.put(i, jsp, 1, STC.solid("slab", role="trim", half="top"))
        if st.cells:
            w = STC.apply(S_, st, guard=False)["written"]; n += w
            if w: hit.add(o["part"])
    return {"n": n, "lod": "capital", "hit": sorted(hit)}

# ------------------------------------------------------------------ 14. buttress refit: set-off caps as stairs
def buttress_caps(S_, ctx, part=None):
    """buttress / flying_buttress parts: every sky-exposed cell of the part's piers that has a solid cell of the same part one
    row up on one horizontal side (a set-off step) becomes stairs facing that side (high side toward the wall), role trim."""
    n = 0; hit = set()
    for p in [p for p in ctx["plist"] if _vt(p, "buttress", "flying_buttress")]:
        cells = set(_owned(S_, [p["id"]]))
        if not cells: continue
        st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="buttress", lod="setoff")
        for (x, y, z) in cells:
            if y + 1 >= S_.occ.shape[1] or S_.occ[x, y + 1, z] or (x, y, z) in S_.shapes: continue
            for (dx, dz), f in W4.items():
                q = (x + dx, y + 1, z + dz); s_ = (x + dx, y, z + dz)
                o_ = (x - dx, y, z - dz)
                if q in cells and _cell(S_, s_) and S_.occ[s_] and (not _cell(S_, o_) or not S_.occ[o_]):   # steps down away from q
                    st.cells[(x, y, z)] = STC.solid("stairs", role="trim", facing=f, half="bottom"); break
        if st.cells:
            w = STC.apply(S_, st, guard=False)["written"]; n += w
            if w: hit.add(p["id"])
    return {"n": n, "lod": "setoff", "hit": sorted(hit)}

# ------------------------------------------------------------------ 5. parapet refit: merlon caps / balustrade rail
def parapet_trim(S_, ctx, part=None):
    """parapet parts (the legacy rim pass built the merlons / rail): battlement merlons >= 2 wide get a bottom slab cap on top
    (role trim); a balustrade's top row becomes a wall-shape rail with a full pedestal every 5 cells and at the run ends."""
    n = 0; hit = set()
    for p in [p for p in ctx["plist"] if _vt(p, "parapet") or str(p.get("type", "")).startswith("parapet")]:
        cells = set(_owned(S_, [p["id"]]))
        if not cells: continue
        bal = "balustrade" in str(p.get("type")) or (p.get("style") or (p.get("fields") or {}).get("style")) == "balustrade"
        tops = {(x, z): y for (x, y, z) in cells if (x, y + 1, z) not in cells}
        st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="parapet", lod="balustrade" if bal else "battlement")
        m = np.zeros((S_.W, S_.D), bool)
        for (x, z) in tops: m[x, z] = True
        lab, k = ndimage.label(m, np.ones((3, 3)))
        for i in range(1, k + 1):
            run = [tuple(map(int, c)) for c in np.argwhere(lab == i)]
            if bal:
                run.sort()
                for j, (x, z) in enumerate(run):
                    y = tops[(x, z)]
                    if j % 5 and j != len(run) - 1: st.cells[(x, y, z)] = STC.solid("wall", role="trim")
                    else: st.cells[(x, y, z)] = STC.keep(role="trim")
            elif len(run) >= 2:
                for (x, z) in run:
                    y = tops[(x, z)] + 1
                    if y < S_.occ.shape[1] and not S_.occ[x, y, z]: st.cells[(x, y, z)] = STC.solid("slab", role="trim", half="bottom")
        if st.cells:
            w = STC.apply(S_, st, guard=False)["written"]; n += w
            if w: hit.add(p["id"])
    return {"n": n, "lod": "parapet", "hit": sorted(hit)}

# ------------------------------------------------------------------ 10. gable refit: rake trim + proud rake stairs
def _gable_run(F, S):
    """the face's peaked wall-top run: (a0, a1, apex_a, top[]) where the top rises >= 3 to an apex above both ends, else None"""
    has = (S >= 0).any(1)
    top = np.array([int(np.nonzero(S[a] >= 0)[0].max()) if has[a] else -1 for a in range(F.A)])
    best = None; a = 0
    while a < F.A:
        if top[a] < 0: a += 1; continue
        b = a
        while b + 1 < F.A and top[b + 1] >= 0 and abs(int(top[b + 1]) - int(top[b])) <= 3: b += 1   # a coping / finial step at the apex may jump
        if b - a + 1 >= 5:
            t = top[a:b + 1]; k = int(np.argmax(t))
            if 0 < k < len(t) - 1 and t[k] - max(t[0], t[-1]) >= 3 and (best is None or b - a > best[1] - best[0]): best = (a, b, a + k)
        a = b + 1
    return (best + (top,)) if best else None

def gable_trim(S_, ctx, part=None):
    """gable parts: on the listed face(s) the peaked wall-top run (legacy-built or meshed) gets its rake cells (the top cell of
    every column of the run below the apex) recoloured trim; at w >= 7 a stair course at n=+1 facing the peak where air."""
    n = 0; hit = set()
    for p in [p for p in ctx["plist"] if _vt(p, "gable")]:
        for face in _faces(p)[:2]:
            F = S_.faces[face]; S = F.surf(); g = _gable_run(F, S)
            if not g: continue
            a0, a1, ap, top = g; w = a1 - a0 + 1
            st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="gable", lod="rake_stairs" if w >= 7 else "rake")
            for a in range(a0, a1 + 1):
                b = int(top[a]); r = int(S[a, b]); q = tuple(int(c) for c in F.xyz(a, b, r))
                st.cells[q] = STC.keep(role="trim")
                if w >= 7 and a != ap and r + 1 < F.N and not F.V[a, b, r + 1] and b > 0 and F.V[a, b - 1, r]:
                    rel = "right" if a < ap else "left"
                    q2 = tuple(int(c) for c in F.xyz(a, b, r + 1))
                    st.cells[q2] = STC.solid("stairs", role="trim", facing=STC.world_facing(face, rel), half="bottom")
            w_ = STC.apply(S_, st, guard=False)["written"]; n += w_
            if w_: hit.add(p["id"])
    return {"n": n, "lod": "gable", "hit": sorted(hit)}

# ------------------------------------------------------------------ 15. balcony ring (round host)
def _round_slice(S_, y, near=None):
    from .templates_v2 import _roundish
    lab, k = ndimage.label(S_.occ[:, y, :]); best = None
    for i in range(1, k + 1):
        m = lab == i; c = _roundish(m) if m.sum() >= 9 else None
        if c is None and 4 <= m.sum() < 9: xs, zs = np.nonzero(m); c = (xs.mean() + 0.5, zs.mean() + 0.5)   # 2x2 / 3x3 shafts
        if c is None: continue
        d = 0 if near is None else abs(c[0] - near)
        if best is None or d < best[0]: best = (d, m, c)
    return best

def balcony_ring(S_, ctx, part=None):
    """balcony parts on a round parent (tower / minaret, or a round slice at the band): at z (the part's photo rows bottom, else
    the band middle) the ring of air cells around the shaft slice gets a top-slab deck (role deck), y = z + 1 a wall-shape rail
    on the same ring, y = z - 1 corbel stairs half=top facing the centre. A mesh bulge (slice > 1.3 x the shaft median) keeps
    its deck: only the rail goes on. Every added cell must stand on / hang from the shaft (0 detached)."""
    from .templates_v2 import photo_rows, photo_cols
    plist = ctx["plist"]; byid = {q["id"]: q for q in plist}; n = 0; hit = set(); res_ = set()
    for p in [p for p in plist if _vt(p, "balcony")]:
        par = byid.get(p.get("parent")) or {}
        rows = photo_rows(S_, plist, p.get("photo_box")); cols = photo_cols(S_, plist, p.get("photo_box") or par.get("photo_box"))
        if not rows: continue
        z = int(rows[0]); near = (cols[0] + cols[1]) / 2.0 if cols else None
        if not (1 <= z < S_.occ.shape[1] - 2): continue
        hs = _round_slice(S_, z, near)
        if hs is None or (hs[2][0] - near if near is not None else 0) ** 2 > 36: continue
        _, m, c = hs
        shaft = [int(_round_slice(S_, y, c[0])[1].sum()) for y in range(max(0, z - 6), z) if _round_slice(S_, y, c[0])]
        bulge = bool(shaft) and m.sum() > 1.3 * np.median(shaft)
        res_.add(p["id"])
        st = STC.Stamp("volume", p["id"], STC.L_ADDON, type="balcony", lod="ring_rail" if bulge else "ring")
        ring = ndimage.binary_dilation(m) & ~m
        add = []
        for x, zz in zip(*np.nonzero(m if bulge else ring)):
            x, zz = int(x), int(zz)
            if bulge and not ring[max(0, x - 1):x + 2, max(0, zz - 1):zz + 2].any(): continue   # rim of the bulge only
            if not bulge and not S_.occ[x, z, zz]:
                st.cells[(x, z, zz)] = STC.solid("slab", role="deck", half="top"); add.append((x, z, zz))
                dx, dz = x + 0.5 - c[0], zz + 0.5 - c[1]
                f = ("east" if dx > 0 else "west") if abs(dx) >= abs(dz) else ("south" if dz > 0 else "north")
                if not S_.occ[x, z - 1, zz]: st.cells[(x, z - 1, zz)] = STC.solid("stairs", role="trim", facing=STC.OPP[f], half="top")
            if not S_.occ[x, z + 1, zz]: st.cells[(x, z + 1, zz)] = STC.solid("wall", role="trim"); add.append((x, z + 1, zz))
        if st.cells:
            w = STC.apply(S_, st, guard=True)["written"]; n += w
            if w: hit.add(p["id"]); S_.checks.append({"part": p["id"], "type": "balcony", "face": "all", "cut": [], "add": add, "lod": st.lod})
    return {"n": n, "lod": "ring", "hit": sorted(hit), "resolvable": sorted(res_)}

# ------------------------------------------------------------------ 9. pilaster (+ quoin)
def _wall_rows(F, S, a):
    bs = np.nonzero(S[a] >= 0)[0]
    if len(bs) < 3: return None
    b = int(bs[0]); r = S[a, b]
    while b + 1 < F.B and S[a, b + 1] == r: b += 1
    return int(bs[0]), b, int(r)

def pilaster(S_, ctx, part=None):
    """pilaster parts: on each listed face, pilasters at the midpoints between stamped window column ranges plus one beyond each
    end (else `count` evenly over the face's wall run): rows wall base + 1 .. wall top - 1, n=+1 full block when the wall is >= 2
    thick, else a recolour at n=0 (role trim, layer 20). A pilaster over an opening's a-range shifts by one, else is dropped.
    quoin parts: the two outside-corner columns of each face, alternate 2-long / 1-long recolour runs (role accent, layer 40)."""
    n = 0; hit = set()
    for p in [p for p in ctx["plist"] if _vt(p, "pilaster", "quoin")]:
        quoin = _vt(p, "quoin")
        for face in _faces(p):
            F = S_.faces[face]; S = F.surf(); cols = [a for a in range(F.A) if _wall_rows(F, S, a)]
            if len(cols) < 3: continue
            ops = sorted((o["a0"], o["a0"] + o["w"] - 1) for o in S_.stamped if o["face"] == face)
            busy = {a for lo, hi in ops for a in range(lo, hi + 1)}
            if quoin:
                st = STC.Stamp("volume", p["id"], STC.L_TRIM, type="quoin", lod="alternate")
                for k_, a in enumerate((cols[0], cols[-1])):
                    b0, b1, r = _wall_rows(F, S, a)
                    for b in range(b0, b1 + 1):
                        if ((b - b0) // 2) % 2 == k_ % 2 or (b - b0) % 2 == 0:
                            q = tuple(int(c) for c in F.xyz(a, b, int(S[a, b])))
                            if q not in S_.own: st.cells[q] = STC.keep(role="accent", protect=True)
            else:
                if ops:
                    pos = [ops[0][0] - 2] + [(ops[i][1] + ops[i + 1][0]) // 2 for i in range(len(ops) - 1)] + [ops[-1][1] + 2]
                else:
                    k = max(2, int(p.get("count", 2))); pos = [int(round(cols[0] + i * (cols[-1] - cols[0]) / (k - 1))) for i in range(k)]
                st = STC.Stamp("volume", p["id"], STC.L_ARTIC, type="pilaster", lod="proud")
                for a in pos:
                    for a2 in (a, a + 1, a - 1):
                        if a2 in cols and a2 not in busy: break
                    else: continue
                    b0, b1, r = _wall_rows(F, S, a2)
                    proud = STC.wall_thickness(F, a2, (b0 + b1) // 2, r) >= 2 and r + 1 < F.N
                    for b in range(b0 + 1, b1):
                        if S[a2, b] != r: continue
                        if proud and not F.V[a2, b, r + 1]: st.cells[tuple(int(c) for c in F.xyz(a2, b, r + 1))] = STC.solid(role="trim")
                        elif not proud: st.cells[tuple(int(c) for c in F.xyz(a2, b, r))] = STC.keep(role="trim")
            if st.cells:
                w = STC.apply(S_, st, guard=False)["written"]; n += w
                if w: hit.add(p["id"])
    return {"n": n, "lod": "pilaster", "hit": sorted(hit)}

# ------------------------------------------------------------------ 16. column (porch / portico shafts)
def column(S_, ctx, part=None):
    """column parts: on each listed face the porch zone = the widest a-run (>= 3) whose surface is recessed >= 2 behind the face
    plane for rows 0..h-1 (h >= 3) under an overhang at the plane in row h. `count` shafts (default: one per 3 cells, ends on
    the run's corners) go at the face plane, rows 0..h-1: wall shape when the run is < 9 wide, full blocks otherwise (role trim,
    layer 20). Every shaft touches the ground and the overhang, so nothing detaches."""
    n = 0; hit = set(); res_ = set()
    for p in [p for p in ctx["plist"] if _vt(p, "column")]:
        for face in _faces(p):
            F = S_.faces[face]; S = F.surf(); live = S[S >= 0]
            if len(live) < 12: continue
            plane = int(np.bincount(live.astype(int)).argmax()); best = None
            for h in range(3, min(F.B - 1, 12)):
                ok = [a for a in range(F.A) if all(S[a, b] <= plane - 2 for b in range(h)) and S[a, h] >= plane]
                runs = np.split(np.array(ok), np.nonzero(np.diff(ok) > 1)[0] + 1) if ok else []
                for run in runs:
                    if len(run) >= 3 and (best is None or len(run) * h > len(best[0]) * best[1]): best = (list(map(int, run)), h)
            if not best: continue
            run, h = best; res_.add(p["id"]); k = int(p.get("count") or max(2, len(run) // 3 + 1))
            k = max(2, min(k, (len(run) + 1) // 2))
            pos = sorted({int(round(run[0] + i * (run[-1] - run[0]) / (k - 1))) for i in range(k)})
            st = STC.Stamp("volume", p["id"], STC.L_ARTIC, type="column", lod="shaft_wall" if len(run) < 9 else "shaft_full")
            for a in pos:
                for b in range(h):
                    if not F.V[a, b, plane]:
                        st.cells[tuple(int(c) for c in F.xyz(a, b, plane))] = STC.solid("wall" if len(run) < 9 else "full", role="trim")
            if st.cells:
                w = STC.apply(S_, st, guard=False)["written"]; n += w
                if w: hit.add(p["id"])
    return {"n": n, "lod": "column", "hit": sorted(hit), "resolvable": sorted(res_)}

# ------------------------------------------------------------------ 20. dormer
def dormer(S_, ctx, part=None):
    """dormer parts: on each listed face, the roof slope = rows above the face's wall top whose surface recedes (S drops by >= 3
    over >= 4 rows). `count` dormers (w = 3, spaced evenly and symmetric about the run centre) are boxes from the eave plane
    (wall plane - 1) back to the roof, rows eave+2 .. eave+3, a 1-cell window (registered glass) in the middle of the front,
    and a gablet: stairs facing the dormer's axis on the two side columns plus a full cap on the middle, at eave+4."""
    n = 0; hit = set(); res_ = set()
    from .templates_v2 import wall_top
    for p in [p for p in ctx["plist"] if _vt(p, "dormer")]:
        for face in _faces(p)[:1]:
            F = S_.faces[face]; S = F.surf(); zt = wall_top(F)
            if zt < 2 or zt + 5 >= F.B: continue
            live = S[:, :zt + 1][S[:, :zt + 1] >= 0]
            if not len(live): continue
            plane = int(np.bincount(live.astype(int)).argmax()); ef = plane - 1
            slope = [a for a in range(F.A) if all(S[a, b] >= 0 for b in range(zt, zt + 5)) and S[a, zt] - S[a, zt + 3] >= 3]
            if len(slope) < 5: continue
            runs = np.split(np.array(slope), np.nonzero(np.diff(slope) > 1)[0] + 1); run = list(map(int, max(runs, key=len)))
            k = max(1, int(p.get("count", 1))); 
            if len(run) < k * 5: k = max(1, len(run) // 5)
            res_.add(p["id"]); c0 = (run[0] + run[-1]) / 2.0
            cs = [int(round(c0 + (i - (k - 1) / 2.0) * len(run) / k)) for i in range(k)]
            st = STC.Stamp("volume", p["id"], STC.L_ARTIC, type="dormer", lod="box")
            glass = []
            for c in cs:
                if not (run[0] + 1 <= c <= run[-1] - 1): continue
                for a in (c - 1, c, c + 1):
                    for b in (zt + 2, zt + 3):                       # one row up the slope: the roof there is set back
                        for nn in range(int(S[a, b]) + 1, ef + 1):
                            q = tuple(int(x) for x in F.xyz(a, b, nn))
                            if a == c and b == zt + 2 and nn == ef: st.cells[q] = STC.solid(role="glass"); glass.append(q)
                            else: st.cells[q] = STC.solid(role="trim" if nn == ef else "wall")
                    b = zt + 4
                    for nn in range(int(S[a, b]) + 1 if S[a, b] >= 0 else ef, ef + 1):
                        q = tuple(int(x) for x in F.xyz(a, b, nn))
                        if a == c: st.cells[q] = STC.solid(role="trim")
                        else: st.cells[q] = STC.solid("stairs", role="trim", facing=STC.world_facing(face, "right" if a < c else "left"), half="bottom")
            if st.cells:
                r = STC.apply(S_, st, guard=True); n += r["written"]
                if r["written"]:
                    hit.add(p["id"])
                    g = [q for q in glass if S_.occ[q]]
                    if g: STC.register_glass_by_face(S_, g, p["id"], template="dormer", lod="window")
    return {"n": n, "lod": "dormer", "hit": sorted(hit), "resolvable": sorted(res_)}

REGISTRY_B = {"arcade_trim": arcade_trim, "buttress_caps": buttress_caps, "parapet_trim": parapet_trim, "gable_trim": gable_trim,
              "balcony_ring": balcony_ring, "pilaster": pilaster, "column": column, "dormer": dormer}
TRIGGERS_B = {"arcade_trim": None, "buttress_caps": lambda p: _vt(p, "buttress", "flying_buttress"),
              "parapet_trim": lambda p: _vt(p, "parapet") or str(p.get("type", "")).startswith("parapet"),
              "gable_trim": lambda p: _vt(p, "gable"), "balcony_ring": lambda p: _vt(p, "balcony"),
              "pilaster": lambda p: _vt(p, "pilaster", "quoin"), "column": lambda p: _vt(p, "column"), "dormer": lambda p: _vt(p, "dormer")}
