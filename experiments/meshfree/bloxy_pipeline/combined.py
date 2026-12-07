#!/usr/bin/env python3
"""Combined flow (final stage): generic geometry stamping (stamp_generic.py, after William Lam's stamp_parts.py) + colour
mapping (mc_map, window-only glass) + shadow sampling (shade_gradient: shaded ortho sheets + 3D AO/sun/eave, no photo projection).

    combined.run(n)

per subject N (writes the variant N_combined; N's own files are never touched):
  1. load art/final/N_voxels_textured.json + meta/N_texture_labels.json + meta/N_noise.json
  2. orient (orient.fit_yaw, 4-way yaw fit to the front drawing): verdict logged; applied only with orient_apply (a raw mesh;
     models built by shape_fit from the sheets are already front-on-+z, so here it is a consistency check of the final voxels)
  3. features: cached meta/N_features.json, else feature_detect.detect(N, llm=False) (image-only, $0); parts: meta/N_parts.json (legacy list or parts_list.py dict schema; organic / built_as / open read through parts_list.iter_parts)
  4. organic? (--organic, parts "organic", or auto: no wall openings + non-planar sides) -> no stamping
  5. stamp_generic.stamp -> new occupancy + per-feature recess masks (rect.plane moved to the recess back)
  6. alias files art/final/N_combined_voxels_textured.json, meta/N_combined_{texture_labels,noise,features}.json
     (cells exposed / added by a cut copy colour + label from the nearest original cell)
  7. mc_map N_combined with glass_windows (settings.glass) -> out/combined/N_combined_mapped.json (glass only in feature-pass openings)
  8. shade_gradient on that model, sampling N's own ortho sheets (sheet_subject=N), auto zones for uncurated materials
     -> art/final/N_combined_mc_blocks.json (+ schematics)
  9. audit: glass outside stamped openings, creaking_heart, stray 1x1 poles, detached ground scraps
Spend: $0 (no fal, no LLM: feature_detect runs with llm=False and only when no cached features exist).
"""
from .context import p as _p, current
import collections, json, os
import numpy as np
from scipy.spatial import cKDTree
from . import orient, stamp_generic as SG, stamp_v2 as SV

def load(n):
    T = json.load(open(_p(f"art/final/{n}_voxels_textured.json"))); L = json.load(open(_p(f"art/final/meta/{n}_texture_labels.json")))
    N = json.load(open(_p(f"art/final/meta/{n}_noise.json"))); return T, L, N

def occ_of(T):
    W, H, D = T["size"]; o = np.zeros((W, H, D), bool)
    for v in T["voxels"]: o[v["x"], v["y"], v["z"]] = True
    return o

def pick_tag(n, occ):
    vp = _p(f"art/final/meta/{n}_views.json")
    if os.path.exists(vp): return json.load(open(vp))["chosen"]
    import glob
    from . import feature_detect as fd
    tags = sorted({os.path.basename(p)[len(n):-len("_front.png")] for p in glob.glob(_p(f"ortho/{n}_*_front.png"))})
    best = None
    for t in tags:
        s = []
        for view in ("front", "right", "back"):
            al = fd.align(n, t, view, fd.view_maps(occ, view)[0], 2)
            if al: s.append(al["iou"])
        if s and (best is None or np.mean(s) > best[0]): best = (float(np.mean(s)), t)
    print(f"  sheet tag by IoU: {best}"); return best[1] if best else "_v1"

def _scale_record(n):
    """the shape_fit scale decision (branch, dims, Haiku size estimate, thinnest shaft) for the report"""
    try: sc = json.load(open(_p(f"art/{n}_shapefit.json"))).get("scale") or {}
    except Exception: return None
    return {k: sc.get(k) for k in ("branch", "length_m", "height_m", "size_estimate", "haiku_scales", "thinnest_part", "ceiling")}

def peak_material(L, T, hexc):
    """the subject material whose base colour is nearest the peak's drawn colour (slate cap -> roof slate, stone pinnacle -> stone)"""
    from . import mc_map as MM
    bases = L.get("bases") or {}
    cand = {m: h for m, h in bases.items() if m not in ("window_dark", "window_lit", "glass", "door", "frame")}
    if not cand or not hexc: return None
    t = MM.hex2lab(hexc); return min(cand, key=lambda m: MM.dE(t, MM.hex2lab(cand[m])))

def _owned_material(k, part, P, part_of, Lidx, bases):
    """material of a stamped cell: the part's own (parts list v2) material, else its parent's, else the most common wall-ish
    material among the original cells around it (never a window / accent colour copied from one neighbour)"""
    from . import parts_list as PL, stamp_templates as ST
    pp = (P.get("parts") or {}) if isinstance(P.get("parts"), dict) else {}
    own_t = PL.infer_type(part, pp.get(part) or {}) if part in pp else ""
    first = None if own_t in ST.OPENING_TYPES else part   # an opening's material is its glass / door; its stonework is the wall's
    for q in (first, (pp.get(part) or {}).get("parent")):
        m = part_of.get(q) if q else None
        if m and m in bases and not m.startswith("window"): return m
    cnt = collections.Counter()
    x, y, z = k
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            for dz in range(-2, 3):
                v = Lidx.get((x + dx, y + dy, z + dz))
                if v and not v["m"].startswith("window") and v["m"] not in ("glass", "door", "frame"): cnt[v["m"]] += 1
    return cnt.most_common(1)[0][0] if cnt else None

def write_alias(n, a, T, L, N, occ2, feats2, fj, rep, organic, override=None, shapes=None, own=None, P=None, part_of=None, sroles=None):
    o_xyz = np.array([[v["x"], v["y"], v["z"]] for v in T["voxels"]]); tree = cKDTree(o_xyz)
    idx = {(v["x"], v["y"], v["z"]): i for i, v in enumerate(T["voxels"])}
    W, H, D = occ2.shape; cells = list(zip(*np.nonzero(occ2)))
    pad = np.pad(occ2, 1); surf = lambda x, y, z: not all(pad[x + 1 + dx, y + 1 + dy, z + 1 + dz] for dx, dy, dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)))
    tv, lv, nv = [], [], []; Lidx = {(v["x"], v["y"], v["z"]): v for v in L["voxels"]}; Nidx = {(v["x"], v["y"], v["z"]): v for v in N["voxels"]}
    new = 0; override = override or {}
    tmpl = {}   # material -> its most common (colour key) surface voxel, the template for re-materialised peak cells
    for m in set(override.values()):
        vs = [v for v in L["voxels"] if v["m"] == m and v.get("surf")]
        if vs:
            cc = collections.Counter(T["voxels"][idx[(v["x"], v["y"], v["z"])]]["c"] for v in vs).most_common(1)[0][0]
            tmpl[m] = next((v["x"], v["y"], v["z"]) for v in vs if T["voxels"][idx[(v["x"], v["y"], v["z"])]]["c"] == cc)
    own = own or {}; bases = L.get("bases") or {}; part_of = part_of or {}
    hex2key = {h.lower(): kk for kk, h in T["palette"].items()}; pal2 = dict(T["palette"]); omat = {}
    def key_of(hx):
        hx = hx.lower()
        if hx not in hex2key: kk = f"own{len(hex2key)}"; hex2key[hx] = kk; pal2[kk] = hx
        return hex2key[hx]
    keep_dark = set()   # v2: window-dark paint is kept only inside a real opening (stamped or legacy feature cells)
    if own:
        for f in feats2 or []:
            if f.get("kind") in ("window", "door"):
                for c in (f.get("cells") or []) + ((f.get("stamp") or {}).get("plane_cells") or []): keep_dark.add(tuple(int(v) for v in c))
    relabel = 0
    for (x, y, z) in cells:
        k = (int(x), int(y), int(z))
        if k in override and override[k] in tmpl: src = tmpl[override[k]]; new += k not in idx
        elif k in idx: src = k
        else:
            _, j = tree.query(k); src = tuple(int(c) for c in o_xyz[j]); new += 1
        t = dict(T["voxels"][idx[src]], x=k[0], y=k[1], z=k[2])
        if src != k: t.pop("s", None)                          # a new (backing) cell is a full block
        if shapes and k in shapes:
            sd = shapes[k]
            if not sd.get("soft"): t["s"] = sd                 # peak slope (stairs), stamped shapes
            elif not t.get("s") and k not in own: t["s"] = {kk: vv for kk, vv in sd.items() if kk != "soft"}   # v2 skin: only on full blocks
        elif k in override: t.pop("s", None)
        l = dict(Lidx[src], x=k[0], y=k[1], z=k[2]); l["surf"] = bool(surf(*k))
        if k in own and k not in override:   # stamped cell: one clean material colour, no copied neighbour colour / shade
            m = _owned_material(k, own[k], P or {}, part_of, Lidx, bases)
            if m and m in bases:
                l["m"] = m; l["sh"] = 0; l.pop("blend", None); t["c"] = key_of(bases[m])
            l["own"] = own[k]
            if sroles and k in sroles:   # stencil v2 role -> label role (trim / shadow / smooth ramp block)
                from . import stencil; l["srole"] = stencil.ROLE_LABEL.get(sroles[k], "plain")
            if m: omat[m] = omat.get(m, 0) + 1
        elif own and l["m"].startswith("window") and k not in keep_dark:
            m = _owned_material(k, None, {}, {}, Lidx, bases)   # a shadow speck painted as a pane: back to the local wall material
            if m and m in bases: l["m"] = m; l.pop("blend", None); t["c"] = key_of(bases[m]); relabel += 1
        nz = dict(Nidx[src], x=k[0], y=k[1], z=k[2])
        tv.append(t); lv.append(l); nv.append(nz)
    T2 = dict(T, name=a, voxels=tv, size=list(occ2.shape), palette=pal2); T2["stamp"] = {"source": n, "organic": organic, "counts": rep.get("counts", {}), "new_cells": new}
    if own: rep["owned_materials"] = {str(k): v for k, v in omat.items()}; rep["dark_specks_relabelled"] = relabel
    json.dump(T2, open(_p(f"art/final/{a}_voxels_textured.json"), "w"))
    json.dump(dict(L, subject=a, voxels=lv, size=list(occ2.shape)), open(_p(f"art/final/meta/{a}_texture_labels.json"), "w"))
    json.dump(dict(N, subject=a, voxels=nv), open(_p(f"art/final/meta/{a}_noise.json"), "w"))
    if fj is not None:
        json.dump(dict(fj, subject=a, features=feats2, stamp={k: v for k, v in rep.items() if k not in ("parts", "checks")}), open(_p(f"art/final/meta/{a}_features.json"), "w"))
    elif os.path.exists(_p(f"art/final/meta/{a}_features.json")): os.remove(_p(f"art/final/meta/{a}_features.json"))
    return new

def drop_lone_posts(p):
    d = json.load(open(p)); occ = {(v["x"], v["y"], v["z"]) for v in d["voxels"]}; gone = set()
    for v in d["voxels"]:
        q = d["palette"][v["b"]]
        if (q["id"].endswith("_wall") or q["id"].endswith("_fence")) and q.get("material") != "spire":
            x, y, z = v["x"], v["y"], v["z"]
            if sum((x + a, y, z + b) in occ for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) <= 1: gone.add((x, y, z))
    if gone:
        d["voxels"] = [v for v in d["voxels"] if (v["x"], v["y"], v["z"]) not in gone]
        for q in d["palette"].values(): q["count"] = 0
        for v in d["voxels"]: d["palette"][v["b"]]["count"] += 1
        json.dump(d, open(p, "w"))
    return len(gone)

def _components(occ):
    """6-connected components, largest first. occ is an (x,y,z) set or a list of voxels."""
    cells = set(occ); seen = set(); comps = []
    for p in cells:
        if p in seen: continue
        stack = [p]; seen.add(p); comp = [p]
        while stack:
            x, y, z = stack.pop()
            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                n = (x + dx, y + dy, z + dz)
                if n in cells and n not in seen:
                    seen.add(n); stack.append(n); comp.append(n)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    return comps

def drop_detached_scraps(occ, ground_h=2):
    """Drop leftover terrain: a flat ground-level component disconnected from the main structure.
    Mid-air parts (hanging lanterns, flying buttresses) and the main body are kept."""
    cells = list(zip(*np.nonzero(occ)))
    comps = _components(cells)
    if len(comps) <= 1: return occ, 0
    keep, dropped = set(comps[0]), 0
    for comp in comps[1:]:
        ys = [p[1] for p in comp]
        if (max(ys) - min(ys) + 1) <= ground_h and min(ys) <= 1:
            dropped += len(comp); continue
        keep.update(comp)
    if not dropped: return occ, 0
    out = np.zeros_like(occ)
    for x, y, z in keep: out[x, y, z] = True
    return out, dropped

def bridge_mast_gaps(occ, max_gap=8, max_frac=0.05):
    """A small piece floating straight above the structure (a mast / spire tip thinner than a voxel for a few rows) is
    re-joined by a 1-wide vertical run down to the structure below it, if that is within max_gap rows. Pieces with
    nothing below them in reach (lanterns, flyers off the side) are left alone. Returns (occ, cells added)."""
    from scipy import ndimage
    lab, k = ndimage.label(occ)                                   # 6-connected, like _components
    if k <= 1: return occ, 0
    sz = np.bincount(lab.ravel()); sz[0] = 0; main = int(sz.argmax())
    out, added = occ.copy(), 0
    for c in range(1, k + 1):
        if c == main or sz[c] > max_frac * sz[main]: continue
        xs, ys, zs = np.nonzero(lab == c); y0 = ys.min(); best = None
        if ys.max() - y0 + 1 < 3 or xs.max() - xs.min() > 2 or zs.max() - zs.min() > 2: continue   # mast-like only: >= 3 tall, <= 3x3
        for x, z in {(int(a), int(b)) for a, b, yy in zip(xs, zs, ys) if yy == y0}:
            for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, zz = x + dx, z + dz
                if not (0 <= xx < occ.shape[0] and 0 <= zz < occ.shape[2]): continue
                for g in range(1, max_gap + 2):
                    y = y0 - g
                    if y < 0: break
                    if lab[xx, y, zz] == main:
                        if best is None or (g, abs(dx) + abs(dz)) < best[0]: best = ((g, abs(dx) + abs(dz)), x, z, xx, zz, y)
                        break
                    if lab[xx, y, zz]: break
        if best is None: continue
        _, x, z, xx, zz, y = best
        for yy in range(y + 1, y0): out[xx, yy, zz] = True; added += 1
        if (xx, zz) != (x, z): out[x, y0 - 1, z] = True; added += 1      # step back under the piece's own column
    return out, added

def _lonely_runs(occ, min_h=4):
    """Contiguous 1x1 vertical runs with no 4-neighbour in the xz plane, length >= min_h."""
    by_xz = collections.defaultdict(list)
    for x, y, z in occ: by_xz[(x, z)].append(y)
    dirs = ((1, 0), (-1, 0), (0, 1), (0, -1)); runs = []
    for (x, z), ys in by_xz.items():
        ys = sorted(ys); run = [ys[0]]
        for y in ys[1:]:
            if y == run[-1] + 1: run.append(y)
            else:
                runs.append((x, z, run)); run = [y]
        runs.append((x, z, run))
    out = []
    for x, z, run in runs:
        lonely = [y for y in run if sum(((x + dx, y, z + dz) in occ) for dx, dz in dirs) == 0]
        if not lonely: continue
        sub = [lonely[0]]; subs = []
        for y in lonely[1:]:
            if y == sub[-1] + 1: sub.append(y)
            else: subs.append(sub); sub = [y]
        subs.append(sub)
        for sub in subs:
            if len(sub) >= min_h: out.append((x, z, sub))
    return out

def _bridges(occ, x, z, sub):
    """a 1x1 stick whose bottom AND top both join other cells (3x3 slab below and above) is structure: a lantern's handle
    wire, a post under a canopy, a mast between two decks. Only free-ending sticks are stray."""
    touch = lambda y: any((x + dx, y, z + dz) in occ for dx in (-1, 0, 1) for dz in (-1, 0, 1))
    return touch(sub[0] - 1) and touch(sub[-1] + 1)

def drop_stray_poles(path, min_h=4):
    """Remove 1x1 vertical columns that hang in the air, run down to the ground, or are absurdly tall.
    A real finial / chimney sits on a roof (solid cell immediately below) and stays short."""
    d = json.load(open(path)); occ = {(v["x"], v["y"], v["z"]) for v in d["voxels"]}; gone = set()
    for x, z, sub in _lonely_runs(occ, min_h):
        h, y0 = len(sub), sub[0]
        if _bridges(occ, x, z, sub): continue
        below = (x, y0 - 1, z) in occ
        # hanging / ground-reaching poles, absurdly tall columns, or any 1x1 stick of 8+ (already reads as a pillar)
        if (y0 <= 1 and h >= min_h) or (not below and h >= min_h) or h >= 8:
            gone.update((x, y, z) for y in sub)
    if gone:
        d["voxels"] = [v for v in d["voxels"] if (v["x"], v["y"], v["z"]) not in gone]
        for q in d["palette"].values(): q["count"] = 0
        for v in d["voxels"]: d["palette"][v["b"]]["count"] += 1
        json.dump(d, open(path, "w"))
    return len(gone)

def _pole_and_scrap_metrics(d):
    occ = {(v["x"], v["y"], v["z"]) for v in d["voxels"]}
    poles = _lonely_runs(occ, 8)
    # a leftover pole: 1x1 run of height >= 8 that reaches the ground, hangs (no cell below), or is >= 16 tall
    bad = []
    for x, z, sub in poles:
        h, y0 = len(sub), sub[0]
        if _bridges(occ, x, z, sub): continue
        if (y0 <= 1 and h >= 8) or ((x, y0 - 1, z) not in occ and h >= 8) or h >= 8:
            bad.append((x, z, sub))
    comps = _components(occ); ground = []
    for comp in comps[1:]:
        ys = [p[1] for p in comp]
        if (max(ys) - min(ys) + 1) <= 2 and min(ys) <= 1: ground.append(comp)
    return {"stray_poles": len(bad), "stray_pole_blocks": sum(len(s) for _, _, s in bad),
            "ground_scraps": len(ground), "ground_scrap_blocks": sum(len(c) for c in ground)}

def audit(a, feats2):
    d = json.load(open(_p(f"art/final/{a}_mc_blocks.json"))); pal = d["palette"]
    ids = collections.Counter(pal[v["b"]]["id"] for v in d["voxels"])
    glass = [(v["x"], v["y"], v["z"]) for v in d["voxels"] if "pane" in pal[v["b"]]["id"] or "glass" in pal[v["b"]]["id"]]
    # allowed: inside a window / door opening's (u, y) footprint, within 3 of its (recessed) plane
    ok = set()
    for f in feats2 or []:
        r = f.get("rect")
        if not r or f["kind"] not in ("window", "door"): continue
        for u in range(r["u"][0], r["u"][1] + 1):
            for y in range(r["y"][0], r["y"][1] + 1):
                for k in range(-3, 4):
                    pl = r["plane"] + k; ok.add((u, y, pl) if r["axis"] == "z" else (pl, y, u))
    stray = [g for g in glass if g not in ok]
    extra = _pole_and_scrap_metrics(d)
    if extra["stray_poles"] or extra["ground_scraps"]:
        print("  AUDIT WARN stray poles/scraps", extra)
    return {"blocks": len(d["voxels"]), "glass": len(glass), "glass_ids": {k: c for k, c in ids.items() if "pane" in k or "glass" in k},
            "stray_glass": len(stray), "creaking_heart": ids.get("creaking_heart", 0), "shroomlight": ids.get("shroomlight", 0),
            **extra}

def part_checks(a, checks, thr=0.85):
    """per-part geometry check on the FINAL blocks: a stamp's cut cells must be air / glass / door / frame, its added cells
    solid. A stamp passes at >= thr of its cells; reported per part (and the failing stamps' types)."""
    if not checks: return {}
    d = json.load(open(_p(f"art/final/{a}_mc_blocks.json"))); pal = d["palette"]
    ids = {(v["x"], v["y"], v["z"]): pal[v["b"]]["id"] for v in d["voxels"]}
    open_ok = lambda b: b is None or any(w in b for w in ("pane", "glass", "door", "trapdoor"))
    out = {}
    for c in checks:
        cut = [ids.get(tuple(p)) for p in c["cut"]]; add = [ids.get(tuple(p)) for p in c["add"]]
        good = sum(open_ok(b) for b in cut) + sum(b is not None for b in add); tot = len(cut) + len(add)
        sc = good / tot if tot else 1.0
        r = out.setdefault(c["part"], {"stamps": 0, "passed": 0, "score_sum": 0.0, "types": collections.Counter(), "failed_types": collections.Counter()})
        r["stamps"] += 1; r["score_sum"] += sc; r["types"][c["type"] + ":" + c.get("lod", "")] += 1
        if sc >= thr: r["passed"] += 1
        else: r["failed_types"][c["type"]] += 1
    for r in out.values():
        r["mean_score"] = round(r.pop("score_sum") / max(1, r["stamps"]), 3); r["types"] = dict(r["types"]); r["failed_types"] = dict(r["failed_types"])
        r["pass"] = r["passed"] >= 0.85 * r["stamps"]
    return out

def run(n, organic_flag=False, orient_apply=False, detect=False, no_peaks=None):
    if no_peaks is None: no_peaks = not current().settings.peaks
    a = f"{n}_combined"; print(f"== {n} -> {a}")
    T, L, N = load(n); occ = occ_of(T)
    fp = _p(f"art/final/meta/{n}_features.json"); pp = _p(f"art/final/meta/{n}_parts.json")
    P = json.load(open(pp)) if os.path.exists(pp) else {}
    tag = pick_tag(n, occ)
    side = {v: _p(f"ortho/{n}{tag}_{v}.png") for v in ("right", "back", "left")}
    from . import shape_fit
    drop = shape_fit.views_dropped(n)
    side = {v: q for v, q in side.items() if v not in drop and os.path.exists(q)}
    front = _p(f"ortho/{n}{tag}_front.png")
    ori = orient.fit_yaw(occ, front if os.path.exists(front) else None, side)
    yaw = ori["yaw"]
    if yaw and orient_apply:
        occ = orient.rotate_occ(occ, yaw).copy()
        for d in (T, L, N): orient.rotate_voxel_dict(d, yaw)
        detect = True                                  # cached features are in the old frame
    fj = json.load(open(fp)) if os.path.exists(fp) and not detect else None
    organic, why = (True, {"reason": "--organic"}) if organic_flag else SG.is_organic(occ, (fj or {}).get("features", []), P)
    if fj is None and not organic:
        from . import feature_detect as fd
        had = os.path.exists(fp)
        try:
            fd.detect(n, tag, llm=False); fj = json.load(open(fp)) if os.path.exists(fp) else None   # image-only, $0
        except Exception as e: print("  feature_detect (llm=False) failed:", e)
        if not had and os.path.exists(fp): os.remove(fp)        # the detection belongs to the variant, not to N
        organic, why = SG.is_organic(occ, (fj or {}).get("features", []), P)
    if organic: fj = None                                         # no openings / chimneys / spires on a creature or a tree
    feats = (fj or {}).get("features", [])
    print(f"  organic={organic} {why}")
    use_v2 = False
    if not organic:
        occ, n_br = bridge_mast_gaps(occ)
        if n_br: print(f"  bridged {n_br} cells under floating mast pieces")
    else: n_br = 0
    if organic:
        occ2, rep, feats2 = occ, {"counts": {"organic_bypass": 1}}, feats
    else:
        from . import parts_list
        use_v2 = bool(list(parts_list.iter_parts(P)))
        if use_v2:   # parts list present: block-native templates + ownership (stamp_v2); otherwise the generic stamper
            res = SV.stamp(occ, feats, P); occ2, rep, feats2, own, sshapes = res[:5]
            sroles = res[5] if len(res) > 5 else {}
        else:
            occ2, rep, feats2 = SG.stamp(occ, feats, P)
    if organic or not use_v2: own, sshapes, sroles = {}, {}, {}
    override = {}
    if not organic and not no_peaks:   # tower caps / turrets / spires / chimneys the mesh clipped (drawn above the mesh top)
        from . import feature_detect as fd
        peaks = fd.above_mesh_peaks(n, tag, occ)
        occ2, prep, owner, pshapes = SG.stamp_peaks(occ2, peaks)
        mats = [peak_material(L, T, p.get("colour")) for p in peaks]
        rowm = [{int(y): peak_material(L, T, h) for y, h in (p.get("row_colours") or {}).items()} for p in peaks]
        override = {c: (rowm[k].get(c[1]) or mats[k]) for c, k in owner.items() if (rowm[k].get(c[1]) or mats[k])}
        for pr, m, rm in zip(prep, mats, rowm): pr["material"] = m; pr["row_materials"] = {str(y): v for y, v in sorted(rm.items())}
        rep["peaks"] = prep; rep["counts"]["peaks"] = len(prep)
        rep["peaks_cells"] = {f"{c[0]},{c[1]},{c[2]}": k for c, k in owner.items()}
    if n_br: rep.setdefault("counts", {})["mast_gap_bridged"] = n_br
    occ2, n_scrap = drop_detached_scraps(occ2)
    if n_scrap: print(f"  dropped {n_scrap} detached ground-scrap voxels"); rep.setdefault("counts", {})["ground_scraps_dropped"] = n_scrap
    shp = dict(sshapes); shp.update(pshapes if not organic and not no_peaks else {})
    try:
        from . import auto_cfg; part_of = (auto_cfg.load(n) or {}).get("part_of") or {}
    except Exception: part_of = {}
    own = {c: p for c, p in own.items() if occ2[c]}
    new = write_alias(n, a, T, L, N, occ2, feats2, fj, rep, organic, override, shp or None, own=own, P=P, part_of=part_of, sroles=sroles)
    print(f"  occupancy {int(occ.sum())} -> {int(occ2.sum())} (new cells {new})")
    os.makedirs(_p("out/combined"), exist_ok=True); mapped = _p(f"out/combined/{a}_mapped.json")
    from . import mc_map as MM
    MM.run(a, out=mapped, glass_windows=current().settings.glass)
    if P.get("drop_lone_posts"): print("  lone posts dropped", drop_lone_posts(mapped))
    n_poles = drop_stray_poles(mapped)
    if n_poles: print(f"  dropped {n_poles} stray 1x1 pole voxels")
    from . import shade_gradient
    shade_gradient.run(a, a, 0.5, 0.5, model=mapped, sheet_subject=n, sheet_tag=tag, auto=True)
    au = audit(a, feats2 if not organic else None)
    pc = part_checks(a, rep.get("checks") or [])
    info = {"subject": n, "alias": a, "sheet_tag": tag, "orient_yaw_deg": yaw, "orient": ori, "orient_flip_verdict": bool(yaw), "orient_applied": bool(yaw and orient_apply),
            "organic": organic, "organic_why": why, "scale": _scale_record(n), "stamp": rep.get("counts"), "peaks": rep.get("peaks", []), "occupancy": [int(occ.sum()), int(occ2.sum())], "audit": au,
            "stamper": "v2" if (not organic and use_v2) else ("v1" if not organic else "none"), "stencil_path": rep.get("stencil_path"), "canvas": rep.get("canvas"), "owned_cells": len(own),
            "owned_materials": rep.get("owned_materials"), "openings": rep.get("openings"), "part_checks": pc}
    json.dump(info, open(_p(f"out/combined/{a}_report.json"), "w"), indent=1); print("  audit", au)
    return info
