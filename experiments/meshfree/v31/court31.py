"""round 31 COURT (switch N31_COURT, default ON since 2026-12-14 by the owner; N31_COURT=0 off): the courtyard rule H3 left out. Rules written 2026-12-14 BEFORE
any build with them, after ONE baseline build of the new test subject (castel_del_monte, owner: "go ahead with new for courtyard").

What the baseline shows (v29/runs/W_court, all defaults; kind31 answered "courtyard"): the pipeline ALREADY opens the courtyard:
the top plan's octagonal yard is a hole straight through the build (1,176 enclosed empty columns, walls 48-52 high around it),
and hollow_shell treats it as outside air (walls get their 2-block skin). What is wrong: the yard has NO ground: every one of
its columns is empty down to y = 0, so from above it is a hole to the void (the Colosseum arena had the same fault: BOWL
amendment 1). University College's two courtyards (kind "hollow") have the same hole.

C1 yard: footprint F = top-view occupancy of the finished build (at export); yard = F with its holes filled, minus F, i.e. the
   columns enclosed by the build that hold no block at all; only components of at least 9 columns (3 x 3) count (smaller
   gaps are light wells / noise, untouched).
C2 when: kind31's answer is "courtyard" or "hollow" (a building with an enclosed open yard; "bowl" has BOWL, "solid" is
   untouched).
C3 floor: every yard column gets its ground-row cell (y = 0) filled with the most common block among the ground-row cells
   within 2 columns of that yard component (its walls' footing); colours of everything else unchanged.
C4 no yard: no change (reported). Nothing is cut: where the drawings show no yard, the build has no yard (no top plan -> no rule).
C5 report CTX["court31"] + v31/cache/court31_log.json: yards, columns, floor cells added, block used.
Proof plan: 21 builds (the 20 + castel_del_monte) with N31_COURT=1 vs without: byte-identical except builds with a yard;
before/after top-down + angled renders; owner judges. Default off unless the owner picks it."""
import os, sys, json
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
MIN_COLS = 9


def on(): return os.environ.get("N31_COURT", "1").strip().lower() not in ("", "0", "false", "off", "no")


def floor(B, blk):
    """C1 + C3 on the export grids (in place) -> report"""
    fp = B.any(1); yard = ndimage.binary_fill_holes(fp) & ~fp
    lb, n = ndimage.label(yard); rep = dict(yards=0, columns=0, floor_added=0, blocks=[])
    for i in range(1, n + 1):
        m = lb == i; k = int(m.sum())
        if k < MIN_COLS: continue
        ring = ndimage.binary_dilation(m, iterations=2) & ~m & B[:, 0, :]
        if not ring.any(): continue
        v, c = np.unique(blk[:, 0, :][ring], return_counts=True); b0 = v[c.argmax()]
        B[:, 0, :] |= m; blk[:, 0, :][m] = b0
        rep["yards"] += 1; rep["columns"] += k; rep["floor_added"] += k; rep["blocks"].append(int(b0))
    return rep


def install(mass18):
    lib, CTX = mass18.lib, mass18.CTX
    if getattr(mass18, "_court31", False) or not on(): return
    mass18._court31 = True; tm0 = lib.to_model_json; sc0 = mass18.score; NAME = {}
    def score(name, *a, **k): NAME["s"] = name; return sc0(name, *a, **k)
    mass18.score = score
    def to_model_json(B, blk, ids, name):
        k31 = sys.modules.get("kind31"); kind = k31.LAST.get("type") if k31 else None
        if kind not in ("courtyard", "hollow"): return tm0(B, blk, ids, name)
        rep = floor(B, blk); rep["kind"] = kind; rep["blocks"] = [ids[b] for b in rep["blocks"]]
        CTX["court31"] = rep
        if rep["yards"]:
            print("COURT31", rep, flush=True)
            os.makedirs(f"{HERE}/cache", exist_ok=True); lp = f"{HERE}/cache/court31_log.json"; L = json.load(open(lp)) if os.path.exists(lp) else {}
            L[NAME.get("s", name)] = rep; json.dump(L, open(lp, "w"), indent=1)
        return tm0(B, blk, ids, name)
    lib.to_model_json = to_model_json
