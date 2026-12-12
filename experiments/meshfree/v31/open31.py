"""round 31 H1' OPEN (switch N31_OPEN, default ON since 2026-12-12 by the owner; N31_OPEN=0 off): doors, openings/arches and windows cut through the 2-block
shell into the hollow that v8 hollow_shell already makes. Rules written 2026-12-12 BEFORE any OPEN build was looked at.

Today: relief19.recess pushes a listed door / opening / window one block into the wall (the niche), then v8 hollow_shell keeps
every solid cell within 2 blocks (26-connected) of outside air and empties the rest. The niche counts as outside, so 2 blocks of
stone stay behind each door and window and the hollow inside is sealed.

O1 record (wrapping relief19.recess, after it ran): for every listed feature job that is not skipped, of kind door, opening or
   window (relief19.NO_RELIEF kinds excluded), its cells (own == job): the cell, the step INTO the wall (relief19.STEP of its
   panel), its kind and whether the job was recessed.
O2 open (wrapping v8 hollow_shell, after it ran, so the shell is the existing 2-block one):
   from each recorded cell c walk c + dx, c + 2dx, ... over at most WALK = 3 cells that are still solid; if the next cell is one
   hollow_shell emptied (the inside), the walk reached the inside:
     door / opening:            c and the walked cells become air (an open doorway / arch into the building);
     window, recessed:          c stays (the glass pane or the window's own block), the walked cells become air (it looks inside);
     window, not recessed:      unchanged (a flat painted window is not an opening).
   A walk that does not reach the inside within WALK cells (thick or solid part) changes nothing.
O3 outlines: after O2, any front / side / top outline pixel that lost every block is given back the cleared cells on its ray
   (the outline never changes, the same guard as relief19).
O4 nothing else changes: the hollow, the floor (the bottom rows are shell because the grid edge counts as outside), the colours.
   The inside stays empty (owner 2026-12-12: no floors). CTX["open31"] reports cells cleared per kind, walks reached / blocked,
   cells given back by O3; also written to v31/cache/open31_log.json.
AMENDMENT 1 (owner 2026-12-12, after the first OPEN cycle O31): windows are NOT opened any more (the cathedral rose window lost
   its dark look when it became see-through glass); doors stay open doorways (no door block); openings / arches open. KINDS below.
AMENDMENT 2 (H2, written with v31/kind31.py before any call): when kind31 is installed (N31_KIND=1) and its answer for the
   build is "solid", OPEN does nothing on that build (statues, pyramids, walls, rock carvings stay closed).
Proof (round 31): all 20 builds before/after with the cut-away views (compare30 --cut); numbers: blocks, pieces, cells cleared,
and the share of the inside air that is reachable from outside (0 today)."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = ("door", "opening"); WALK = 3     # amendment 1: "window" dropped (owner 2026-12-12)

def on(): return os.environ.get("N31_OPEN", "1").strip().lower() not in ("", "0", "false", "off", "no")   # default ON since 2026-12-12 (owner)

def install(mass18):
    import relief19
    B8, CTX = mass18.B8, mass18.CTX
    if getattr(B8, "_open31", False) or not on(): return
    B8._open31 = True; rc0 = relief19.recess; hs0 = B8.hollow_shell; sc0 = mass18.score
    NAME = {}
    def score(name, *a, **k): NAME["s"] = name; return sc0(name, *a, **k)     # (CTX is reset inside score, so the name is kept here)
    mass18.score = score
    def recess(B, blk, own, jobs, feats, ctx):
        rc0(B, blk, own, jobs, feats, ctx); rec = []
        for j in jobs:
            f = feats[j["i"]]; kind = f.get("kind")
            if j.get("skip") or kind not in KINDS or kind in relief19.NO_RELIEF: continue
            dx = relief19.STEP.get(j["view"])
            if dx is None: continue
            for c in np.argwhere(own == j["k"]): rec.append((tuple(int(a) for a in c), dx, kind, bool(j.get("recessed"))))
        CTX["open31_rec"] = rec
    def hollow_shell(B, shell=2):
        Bh, inner = hs0(B, shell); rec = CTX.pop("open31_rec", None) or []
        k31 = sys.modules.get("kind31")
        if k31 is not None and k31.LAST.get("type") == "solid": CTX["open31"] = dict(skipped="kind31 solid"); print("OPEN31 skipped: kind31 solid", flush=True); return Bh, inner
        if not rec: CTX["open31"] = dict(recorded=0); return Bh, inner
        W, H, D = Bh.shape; ins = lambda q: 0 <= q[0] < W and 0 <= q[1] < H and 0 <= q[2] < D
        Bo = Bh.copy(); cleared = {}; n = dict(reached=0, blocked=0, flat_windows=0)
        for c, dx, kind, recd in rec:
            if kind == "window" and not recd: n["flat_windows"] += 1; continue
            walk = []; q = c; ok = False
            for _ in range(WALK + 1):
                q = (q[0] + dx[0], q[1] + dx[1], q[2] + dx[2])
                if not ins(q): break
                if inner[q]: ok = True; break
                if not Bo[q]: break                        # outside air or an already-opened cell: not the inside
                walk.append(q)
                if len(walk) > WALK: break
            if not ok or len(walk) > WALK: n["blocked"] += 1; continue
            n["reached"] += 1
            cut = walk + ([c] if kind in ("door", "opening") and Bo[c] else [])
            for p in cut:
                if Bo[p]: Bh[p] = False; cleared[p] = kind
        back = 0                                            # O3: outlines unchanged
        for ax in range(3):
            lost = Bo.any(ax) & ~Bh.any(ax)
            if lost.any():
                for p in list(cleared):
                    r = tuple(v for i, v in enumerate(p) if i != ax)
                    if lost[r]: Bh[p] = True; del cleared[p]; back += 1
        if "shape" in CTX:
            for p in cleared: CTX["shape"].pop(p, None)
        kinds = {k: sum(1 for v in cleared.values() if v == k) for k in KINDS}
        CTX["open31"] = dict(recorded=len(rec), cleared=len(cleared), by_kind=kinds, given_back=back, **n)
        print("OPEN31", CTX["open31"], flush=True)
        lp = f"{HERE}/cache/open31_log.json"; os.makedirs(os.path.dirname(lp), exist_ok=True)
        L = json.load(open(lp)) if os.path.exists(lp) else {}; L[NAME.get("s", str(len(L)))] = CTX["open31"]; json.dump(L, open(lp, "w"), indent=1)
        return Bh, inner
    relief19.recess = recess; B8.hollow_shell = hollow_shell
