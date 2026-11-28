"""Acceptance checks for stencil-v2 templates (Opus q2 section D) on one combined run.

python accept_checks.py SUBJECT [...]  ->  out/combined/{n}_combined_accept.json + a table on stdout

Per template (from out/combined/{a}_v2_cells.json, written by run_combined):
  D3  net cell change vs the subject total (|docc| <= 3%)
  D4  facing conversions: stairs the template emitted whose final facing differs (< 1% of its surviving stairs)
  D5  hit rate: parts it was meant for (templates_v2.TRIGGERS) that own >= 1 of its cells (>= 80%); n/a when geometry-driven
  D6  mirror: on a subject whose own occupancy is mirror-symmetric (>= 0.9 on x or z, about its bbox centre), the template's
      cells' mirror mismatch (1-cell tolerance) minus the subject's own mismatch (<= 5 points); needs >= 100 cells
  D7  coverage: roof_skin (>= 70%), roof_revolve / dome (>= 80%) = share of the cells the refit targeted that end shaped
                (not a full cube in the final blocks, or a stair / slab / vslab model shape where the block family has
                no such variant: reported as material_limited)
                window_grid = glass cells / ring cells of each band row (>= 60%)
                opening_trim = stamped / matched openings (100%)
      opening_trim D6 baseline: max(subject, opening glass, the openings' sill / head / jamb lines'
      own mismatch, each line weighted by the share of trim cells lining it)
D8 (determinism + runtime) is measured by running the subject twice (tools in fd-work), not here."""
import collections, json, sys
import numpy as np

STAIR = "stairs"
def _blocks(a):
    d = json.load(open(f"art/final/{a}_mc_blocks.json")); pal = d["palette"]
    return d, {(v["x"], v["y"], v["z"]): pal[v["b"]] for v in d["voxels"]}

def _opening_edges(TF):
    """each detected window's rectangle edges as separate lines, one cell outside the glass in its face plane:
    {"sill": cells, "head": cells, "jamb": cells} plus the openings' (lo, hi, h-axis) boxes to classify trim cells by line"""
    E = {"sill": set(), "head": set(), "jamb": set()}; boxes = []
    for f in TF:
        g = f.get("glass_cells") or []
        if f.get("kind") != "window" or str(f.get("template", "")).startswith(("window_grid", "v2")) or not g: continue
        a = np.array(g); lo, hi = a.min(0), a.max(0)
        h = 0 if hi[0] - lo[0] >= hi[2] - lo[2] else 2; nrm = 2 - h; nv = int(round(a[:, nrm].mean()))
        def P(u, y): p = [0, y, 0]; p[h] = u; p[nrm] = nv; return tuple(p)
        for u in range(lo[h], hi[h] + 1): E["sill"].add(P(u, lo[1] - 1)); E["head"].add(P(u, hi[1] + 1))
        for y in range(lo[1], hi[1] + 1): E["jamb"].add(P(lo[h] - 1, y)); E["jamb"].add(P(hi[h] + 1, y))
        boxes.append((lo, hi, h))
    return E, boxes

def _line_of(p, boxes):
    """which edge line of the nearest opening a trim cell lines: below its glass = sill, above = head, beside = jamb"""
    best = None
    for lo, hi, h in boxes:
        du = max(lo[h] - p[h], 0, p[h] - hi[h]); dy = max(lo[1] - p[1], 0, p[1] - hi[1]); d = du + dy
        if best is None or d < best[0]: best = (d, "sill" if p[1] < lo[1] else "head" if p[1] > hi[1] else "jamb")
    return best[1] if best else "jamb"

def _sym(cells, size, ax, span=None):
    """share of cells whose mirror (about the subject's bounding-box centre on axis ax) is also a cell"""
    if not cells: return 1.0
    S = set(cells); m = span[ax] if span else size[ax] - 1
    mir = lambda p: tuple(m - c if i == ax else c for i, c in enumerate(p))
    near = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)]   # 1-cell tolerance: a thin course
    def hit(q): return any((q[0] + a, q[1] + b, q[2] + c) in S for a, b, c in near)       # one cell off is still its mirror
    return sum(hit(mir(p)) for p in S) / len(S)

def check(n):
    a = f"{n}_combined"
    rep = json.load(open(f"out/combined/{a}_report.json")); vc = json.load(open(f"out/combined/{a}_v2_cells.json"))
    d, B = _blocks(a); size = d["size"]; total = len(B)
    fp = f"art/final/meta/{a}_features.json"; import os
    TF = json.load(open(fp)).get("features", []) if os.path.exists(fp) else []
    TS = {(v["x"], v["y"], v["z"]): v.get("s") for v in json.load(open(f"art/final/{a}_voxels_textured.json"))["voxels"]}
    occ_cells = list(B)
    span = {i: min(p[i] for p in occ_cells) + max(p[i] for p in occ_cells) for i in (0, 2)}
    sy = {ax: _sym(occ_cells, size, ax, span) for ax in (0, 2)}; ax = max(sy, key=sy.get); symmetric = sy[ax] >= 0.9
    H = size[1]; top = {}
    for (x, y, z) in B: top[(x, z)] = max(top.get((x, z), -1), y)
    roof_ymin = int(0.5 * (rep.get("stamp") or {}).get("b_wall", 0)) if False else int(0.25 * H)
    out = {"subject": n, "blocks": total, "symmetry": {"x": round(sy[0], 3), "z": round(sy[2], 3)}, "templates": {}}
    for name, t in vc.items():
        cells = t["cells"]; r = {"cells": len(cells)}
        live = [c for c in cells if c[5]]
        docc = (rep.get("stamp") or {}).get(f"v2_docc:{name}", 0)
        r["D3_docc_pct"] = round(100 * abs(docc) / max(1, total), 2); r["D3"] = r["D3_docc_pct"] <= 3.0
        # D4
        st = [(tuple(c[:3]), c[4]) for c in live if isinstance(c[4], dict) and c[4].get("type") == "stairs" and c[4].get("facing")]
        # only stairs the template's shape actually reached the model with (a soft refit yields to shape_fit's own shape)
        surv = [(p, s) for p, s in st if p in B and B[p]["id"].endswith(STAIR) and isinstance(TS.get(p), dict)
                and TS[p].get("type") == "stairs" and TS[p].get("facing") == s["facing"]]
        conv = [p for p, s in surv if B[p]["props"].get("facing") != s["facing"]]
        r["D4_stairs"] = len(surv); r["D4_conversions"] = len(conv)
        r["D4"] = (len(conv) / len(surv) < 0.01) if surv else None
        # D5
        tried = set(t.get("tried") or [])
        if t.get("resolvable") is not None: r["D5_triggered"] = len(tried); tried &= set(t["resolvable"])   # D5: parts with a resolvable host
        owners = {c[3] for c in live if c[3]} | set(t.get("hit") or [])
        if tried:
            hit = tried & owners; r["D5_tried"] = len(tried); r["D5_hit"] = len(hit); r["D5"] = len(hit) / len(tried) >= 0.8
        else: r["D5"] = None
        # D6
        tc = [tuple(c[:3]) for c in live]; base = 1 - sy[ax]
        if name == "window_grid":   # photo-placed strips (one listed face) are not mirror-closed: rings / grids only
            sc = {tuple(c) for f in TF if f.get("template") == "window_grid" and f.get("lod") == "strip" for c in f.get("glass_cells") or []}
            tc = [p for p in tc if p not in sc and not any((p[0] + a, p[1], p[2] + b) in sc for a in (-1, 0, 1) for b in (-1, 0, 1))]
        if name == "opening_trim":  # trim follows the detected openings: their own mirror mismatch is the baseline
            oc = [tuple(c) for f in TF if f.get("kind") == "window" and not str(f.get("template", "")).startswith(("window_grid", "v2")) for c in f.get("glass_cells") or []]
            if len(oc) >= 20:   # like with like: the trim lines the openings' outlines, so the baseline is the outline's mismatch
                E, boxes = _opening_edges(TF); cls = collections.Counter(_line_of(p, boxes) for p in tc)
                eb = sum(cls[k] * (1 - _sym(sorted(E[k]), size, ax, span)) for k in cls) / max(1, sum(cls.values()))   # per line, weighted by the trim's use
                base = max(base, 1 - _sym(oc, size, ax, span), eb); r["D6_baseline_openings"] = round(100 * base, 1)
                r["D6_trim_lines"] = dict(cls)
        if symmetric and len(tc) >= 100:   # below ~100 cells one off-by-one cell is several points: not measurable
            r["D6_mismatch_pts"] = round(100 * ((1 - _sym(tc, size, ax, span)) - base), 1); r["D6"] = r["D6_mismatch_pts"] <= 5.0
        else: r["D6"] = None
        # D7
        if name in ("roof_skin", "roof_revolve", "dome"):
            # targets = the cells the refit emitted a stair / slab for. final: the block is not a full cube (stairs, slab, wall,
            # trapdoor, or a dropped 1/4 skin); model: the shape that reached mc_map is stairs / slab / vslab (a soft refit
            # yields to shape_fit's own shape); material-limited = model shaped but the block family has no such variant
            em = [tuple(c[:3]) for c in cells if isinstance(c[4], dict) and c[4].get("type") in ("stairs", "slab")]
            fin = lambda p: (p not in B) or B[p]["id"].endswith(("stairs", "slab", "_wall", "trapdoor")) or bool(B[p].get("props"))
            mod = lambda p: isinstance(TS.get(p), dict) and TS[p].get("type") in ("stairs", "slab", "vslab")
            f_ = [p for p in em if fin(p)]; m_ = [p for p in em if mod(p)]; lim = [p for p in m_ if not fin(p)]
            r["D7_targets"] = len(em); r["D7_cov_final"] = round(len(f_) / max(1, len(em)), 3)
            r["D7_cov"] = round(len(set(f_) | set(m_)) / max(1, len(em)), 3); r["D7_material_limited"] = len(lim)
            r["D7"] = (r["D7_cov"] >= (0.7 if name == "roof_skin" else 0.8)) if em else None
        elif name == "window_grid":
            rows = collections.defaultdict(list)
            for c in live:
                if B.get(tuple(c[:3]), {}).get("id", "").endswith(("pane", "glass")): rows[c[1]].append(tuple(c[:3]))
            covs = []
            for y, g in rows.items():
                ring = [(x, z) for (x, yy, z) in B if yy == y]
                xs = [p[0] for p in ring]; zs = [p[1] for p in ring]
                if not ring: continue
                per = {(x, z) for (x, z) in ring if any((x + dx, y, z + dz) not in B for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
                covs.append(len(g) / max(1, len(per)))
            band = [c for c in covs if c > 0.2]   # band rows (the strip rows are a few cells of a long perimeter)
            r["D7_band_rows"] = len(band); r["D7_cov"] = round(float(np.mean(band)), 3) if band else None
            r["D7"] = (r["D7_cov"] >= 0.6) if band else None
        elif name == "opening_trim":
            m = [o for o in rep.get("openings") or [] if o.get("part")]          # matched = openings tied to a listed part
            paths = collections.Counter(o.get("path") or ("v2" if o.get("stamped") else "?") for o in m)
            r["D7_openings"] = len(m); r["D7_paths"] = dict(paths)
            r["D7_stamped"] = paths.get("v2", 0) + paths.get("legacy", 0) + paths.get("overlap", 0)   # overlap: a duplicate box of a stamped one
            r["D7"] = (r["D7_stamped"] == len(m)) if m else None
        else: r["D7"] = None
        r["pass"] = all(r[k] in (True, None) for k in ("D3", "D4", "D5", "D6", "D7"))
        out["templates"][name] = r
    json.dump(out, open(f"out/combined/{a}_accept.json", "w"), indent=1)
    return out

if __name__ == "__main__":
    for n in sys.argv[1:]:
        o = check(n); print(f"== {n} blocks {o['blocks']} symmetry {o['symmetry']}")
        for name, r in o["templates"].items():
            print(f"  {name:13s} {'PASS' if r['pass'] else 'FAIL'} " + " ".join(f"{k}={v}" for k, v in r.items() if k not in ("pass",)))
