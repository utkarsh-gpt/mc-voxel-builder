"""Pipeline stages for one subject inside the active JobContext (all paths resolve under ctx.work_dir).

  parts    parts_list.ensure: vision-LLM parts list (types, levels, materials, size estimate) from the reference photo
  sheets   ortho views: four single-view nano-banana drawings assembled into a sheet (sheet_mode "views", default; a failed
           view is redrawn once) or one multi-panel sheet (+ a second only on framing failure), picked by framing / view
           integrity / aspect error / shade score (shading_check, ortho_verify; $0 checks)
  materials  structured fields + part materials for lists that lack them (one cached LLM call each, usually skipped)
  mesh     one image-to-3D mesh from the chosen views (Tripo by default); a mesh already in the work dir is reused
  paint    ortho_paint + tone_to_ref: colour the 48-grid mesh voxels from the drawings
  shape    shape_fit: primitive fit, scale rule, orientation (4-way yaw fit to the front drawing), repair-only symmetry -> art/N_shapefit.json
  carve    see-through (arch) cells from the drawings carved through the model (never cutting a piece loose)
  palette  palette_generic (auto_cfg materials from the photo)
  albedo   colour_albedo (de-shaded per-block colours) + noise_measure     } run in parallel
  features feature_detect (vision LLM grid reading, or image-only with no_llm) + parts filter }
  combined stamping (stamp_v2 templates when there is a parts list) + mc_map (window-only glass) + shade_gradient + audit

The research driver's per-subject stages (sails, squash, zones, grad tables) and its shared ledger were removed;
spend goes through fal_io / llm into the job's own ledger."""
import json
import os
import numpy as np
from scipy import ndimage
from .context import p as _p, PipelineError, settings
from . import fal_io, ortho_clean, ortho_verify, shading_check

STRONG = ("ABSOLUTE LIGHTING RULE (this sheet is checked by a program that rejects any shading): colour it like an UNLIT flat-colour game "
          "texture. Every face of one material is filled with ONE flat colour and the same lightness, whether it faces up, sideways or away; "
          "undersides, recesses, arch soffits, the inside of window reveals and the area under every roof edge are NOT darker. "
          "No cast shadows at all, no ambient occlusion, no gradients, no rim light, no specular highlights, no vignetting. "
          "Only genuinely dark materials (glass, dark slate, openings into a dark interior) are dark. Thin dark outlines are allowed.")

def split(n, tag):
    from . import ortho_gen
    ortho_gen.split_sheet(_p(f"ortho/{n}{tag}_sheet.png"), _p(f"ortho/{n}{tag}"))     # layout from ortho/N_TAG_sheet.json first
    for v in ortho_gen.views_of(n + tag): ortho_clean.clean(_p(f"ortho/{n}{tag}_{v}.png"))

def shade_score(r):   # lower = flatter
    return r["shadow_share"] + 0.02*r["gradient_std"] + 0.01*abs(r["top_vs_front_dL"] or 0)

def gen_sheet(n, tag, with_photo=None, aspect=None):
    """one nano-banana sheet. Inputs: the loose crop of the original photo (refs/N_crop.png, background intact) and the full
    photo as image 2 when the crop is a small part of it (with_photo=None: automatic; no per-subject exceptions).
    Layout from estimate_aspect (max(rembg box, loose crop) * 1.15) unless `aspect` is given; persisted in _sheet.json.
    sheet_mode "views": four single-view drawings assembled into the sheet instead (sheet_views.generate)."""
    if settings().sheet_mode == "views":
        from . import sheet_views
        sheet_views.generate(n, tag); return
    from . import ortho_gen, parts_list
    hint, spec = ortho_verify.get_spec(n)
    imgs = ortho_gen.input_images(n, with_photo)
    urls = [fal_io.upload(p) for p in imgs]
    block = parts_list.prompt_for(n)
    extra = " " + ortho_verify.COM + " " + spec + " " + STRONG + (("\n" + block) if block else "")
    aspect = aspect or ortho_gen.estimate_aspect(n); layout = ortho_gen.choose_layout(aspect)
    prompt = ortho_gen.make_prompt(hint, extra, layout, aspect, isolate=True)
    res = fal_io.call(settings().sheet_model, {"prompt": prompt, "image_urls": urls, "aspect_ratio": layout["canvas_aspect"], "output_format": "png", "num_images": 1}, f"sheet {n}{tag}")
    out = fal_io.download(res["images"][0]["url"], _p(f"ortho/{n}{tag}_sheet.png"))
    ortho_gen.save_sheet_json(out, layout, aspect_est=round(float(aspect), 3), inputs=[os.path.basename(p) for p in imgs])
    split(n, tag)
    os.makedirs(_p("out/v2"), exist_ok=True); open(_p(f"out/v2/{n}{tag}_prompt.txt"), "w").write(prompt)

def elevation_aspect(n, tag):
    """measured height:width of the drawn front elevation (ortho_carve.mask_of), None if unavailable"""
    from . import ortho_carve
    try:
        m, _ = ortho_carve.mask_of(_p(f"ortho/{n}{tag}_front.png")); return m.shape[0] / max(m.shape[1], 1)
    except Exception: return None

def stage_parts(n):
    """steps 1-2: look at the reference photo(s), write and verify meta/N_parts.json (cached / hand-written = $0)."""
    from . import parts_list
    P, cost = parts_list.ensure(n)                       # LLM spend is booked by llm.ask itself
    nparts = sum(1 for _ in parts_list.iter_parts(P))
    print(n, "parts", "organic" if P.get("organic") else f"{nparts} parts", "verified=" + str(bool(P.get("verified"))), f"usd={cost:.4f}")

def _sheet_key(tag, geo, shade):
    """pick by framing pass, then view integrity, then aspect error, then shade_score (lower is better).

    A sheet whose back panel is a second top plan, or that has to drop more views, loses to a
    slightly shadier sheet that still has a real rear elevation (this is what made mosque _s2
    the correct pick over _s1/_s1e).
    """
    fr = (geo or {}).get("framing") or {}
    issues = (geo or {}).get("issues") or []
    bad = set((geo or {}).get("bad_views") or [])
    dup = 1 if (geo or {}).get("back_is_top") or any("second top plan" in i for i in issues) else 0
    n_drop = len([v for v in bad if v != "front"])
    # aspect_error in 0.1 ln buckets: a 1-2% consistency difference must not outrank a flatter (better) sheet
    return (0 if fr.get("pass") else 1, dup, n_drop, round(float(fr.get("aspect_error") or 99.0), 1), shade_score(shade))

def sheet_tags():
    """(first, second) sheet tags: _w1 / _w2 for single-view sheets, _s1 / _s2 for multi-panel sheets (never shared files)"""
    return ("_w1", "_w2") if settings().sheet_mode == "views" else ("_s1", "_s2")

def stage_sheets(n, k=1, with_photo=None):
    """Generate sheet 1 first; only buy sheet 2 on framing failure (multi-panel sheets; single-view sheets redraw their own
    failed views). No paid de-shade edit: the albedo stage removes drawn shading from the colours using the geometry."""
    if not os.path.exists(_p(f"art/final/meta/{n}_parts.json")): stage_parts(n)
    T1, T2 = sheet_tags()
    if settings().sheet_mode == "views": k = 0
    rows, geo = {}, {}
    def ensure(tag, aspect=None):
        if not os.path.exists(_p(f"ortho/{n}{tag}_sheet.png")): gen_sheet(n, tag, with_photo, aspect)
        rows[tag] = shading_check.check(n, tag)
        geo[tag] = ortho_verify.geo_checks(n + tag)
        return tag
    ensure(T1)
    fr1 = geo[T1].get("framing") or {}
    if (not fr1.get("pass")) and k >= 1:
        a2 = None; iss = fr1.get("issues") or []
        tb = any("touches the top or bottom" in i for i in iss); lr = any("touches the left or right" in i for i in iss)
        if tb != lr:                                     # elevation cut off on one axis: size _s2's panels from what was drawn
            from . import ortho_gen
            am = elevation_aspect(n, T1); ae = ortho_gen.estimate_aspect(n)
            if am:
                a2 = max(am * 1.25, ae) if tb else min(am / 1.25, ae)       # taller panels for a top/bottom crop, wider for a side crop
                print(n, f"{T1} cropped ({'top/bottom' if tb else 'left/right'}): _s2 layout from elevation aspect {am:.2f} -> {a2:.2f}")
        ensure(T2, a2)
    from . import ortho_gen
    chosen = min(rows, key=lambda t: _sheet_key(t, geo[t], rows[t]))
    bad = [v for v in geo[chosen]["bad_views"] if v != "front"]
    used = [v for v in ortho_gen.views_of(n + chosen) if v not in bad]
    out = {"chosen": chosen, "views_used": used, "views_dropped": bad,
           "candidates": {t: {k_: rows[t][k_] for k_ in ("top_vs_front_dL", "shadow_share", "gradient_std", "shaded")} | {"score": round(shade_score(rows[t]), 4), "geo_issues": geo[t]["issues"], "framing": geo[t].get("framing")} for t in rows},
           "note": "sheet 1 first; sheet 2 only on framing failure; no de-shade edit (the albedo stage removes drawn shading); chosen by framing pass, then aspect error, then shade_score"}
    json.dump(out, open(_p(f"out/{n}_verify.json"), "w"), indent=1)
    os.makedirs(_p("art/final/meta"), exist_ok=True)
    json.dump({"chosen": chosen, "views_used": used, "views_dropped": bad, "note": out["note"]}, open(_p(f"art/final/meta/{n}_views.json"), "w"), indent=1)
    print(n, "chosen", chosen, json.dumps({k: out["candidates"][chosen][k] for k in out["candidates"][chosen] if k != "framing"}), "views", used)
    return out

def mesh_on_disk(n):
    """the mesh already bought for n in this work dir (meta, glb and voxel json all present), else None"""
    meta, glb, vox = _p(f"art/final/meta/{n}_mesh.json"), _p(f"out/{n}_lowpoly.glb"), _p(f"art/{n}_lowpoly.json")
    if not all(os.path.exists(q) for q in (meta, glb, vox)): return None
    try: return json.load(open(meta))
    except Exception: return None

def stage_mesh(n):
    """one image-to-3D mesh (settings.mesh_model); a resumed or retried job reuses the mesh it already bought"""
    old = mesh_on_disk(n)
    if old and old.get("sheet") == chosen_tag(n):
        print(f"{n}: reusing mesh {old.get('model')} from the work dir"); return
    if not fal_io.can_afford(settings().mesh_model): raise PipelineError("cost cap: not enough budget left for the mesh")
    from . import mesh_gen
    mesh_gen.generate(n)

def chosen_tag(n):
    return json.load(open(_p(f"art/final/meta/{n}_views.json")))["chosen"]

def stage_paint(n):
    from . import ortho_paint, tone_to_ref
    ortho_paint.paint(n, chosen_tag(n), model=f"{n}_lowpoly")
    tone_to_ref.tone(_p(f"art/{n}_lowpoly_rendered.json"), _p(f"refs/{n}.jpg"), _p(f"art/{n}_lowpoly_rendered_toned.json"))

def stage_shape(n):
    from . import shape_fit
    shape_fit.run(n, _p(f"out/{n}_lowpoly.glb"), sheet=chosen_tag(n), bpm=float(settings().blocks_per_metre))   # also deletes the stale art/N_shapefit_uncarved.json stage_carve would re-read

# ---------- explicit OPEN parts ----------
def carve_keep_connected(occ, remove, max_iter=12):
    """carving must not cut a piece loose (the arch inside a lantern's bail, drawn see-through, took the cells holding the
    bail's wires to the lid): while a component of the carved model floats (no cell on the ground layer, and it is not the
    largest piece), the carved cells touching it are put back. Openings that leave everything held stay open.
    -> (remove, restored cell count)"""
    st = np.ones((3, 3, 3), bool); restored = 0
    def floating(kept):
        lab, k = ndimage.label(kept, st)
        if k <= 1: return None
        sz = np.bincount(lab.ravel()); sz[0] = 0
        held = (set(np.unique(lab[:, 0, :])) - {0}) or {int(sz.argmax())}
        held.add(int(sz.argmax()))
        f = ~np.isin(lab, sorted(held)) & kept
        return f if f.any() else None
    pre = floating(occ); pre = pre if pre is not None else np.zeros_like(occ)   # pieces already floating before the carve
    for _ in range(max_iter):
        f = floating(occ & ~remove)
        if f is None: break
        f &= ~ndimage.binary_dilation(pre, st)                  # only pieces the carve created
        back = remove & occ & ndimage.binary_dilation(f, st)
        if not back.any(): break
        remove = remove & ~back; restored += int(back.sum())
    return remove, restored

def see_through(n, tag, occ, view, K=8):
    """block cells (row, col) of this view where the drawing shows white background INSIDE the structure's outline
    (arch passages): the outline is closed along the ground so arches standing on it count as enclosed"""
    from . import feature_detect as fd
    hit, xyz, _ = fd.view_maps(occ, view); al = fd.align(n, tag, view, hit, K)
    if al is None: return None
    r0, r1, c0, c1 = al["box"]; rgb = al["rgb"]; h, w = r1 - r0, c1 - c0
    nonwhite = (rgb.min(-1) < 232) | (np.ptp(rgb, -1) > 18)
    cell = nonwhite.reshape(h, K, w, K).mean((1, 3))              # share of drawn pixels per block cell
    drawn = cell >= 0.35
    closed = np.vstack([drawn, np.ones((1, w), bool)])             # close the outline along the ground
    inside = ndimage.binary_fill_holes(closed)[:-1] & ~drawn
    inside = ndimage.binary_opening(inside, np.ones((2, 1)))       # >= 2 blocks tall
    lab, k = ndimage.label(inside); keep = np.zeros_like(inside)
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        m = lab[sl] == i
        if m.sum() >= 3 and (sl[1].stop - sl[1].start) >= 1: keep[sl] |= m
    full = np.zeros(hit.shape, bool); full[r0:r1, c0:c1] = keep
    return {"cells": full, "xyz": xyz, "iou": al["iou"], "mirrored": al["mirrored"], "components": int(ndimage.label(keep)[1])}

def stage_carve(n):
    """remove the voxels of every see-through drawing cell through the full depth of the model (front and back must
    agree; for the right view the left view is its mirror). Writes art/NAME_shapefit.json in place (copy kept as _uncarved)."""
    tag = json.load(open(_p(f"art/final/meta/{n}_views.json")))["chosen"]; P = json.load(open(_p(f"art/final/meta/{n}_parts.json")))
    src = _p(f"art/{n}_shapefit.json"); keep = _p(f"art/{n}_shapefit_uncarved.json")
    if not os.path.exists(keep): os.rename(src, keep)
    d = json.load(open(keep)); W, H, D = d["size"]; occ = np.zeros((W, H, D), bool)
    for v in d["voxels"]: occ[v["x"], v["y"], v["z"]] = True
    rep = {"tag": tag, "axes": {}}; remove = np.zeros_like(occ)
    for axis, (va, vb) in {"z": ("front", "back"), "x": ("right", None)}.items():
        if axis not in P.get("carve_axes", ["z"]): continue
        A = see_through(n, tag, occ, va)
        if A is None: continue
        cells = A["cells"]
        if vb:
            B = see_through(n, tag, occ, vb)
            if B is not None: cells = cells & B["cells"][:, ::-1] if cells.shape == B["cells"].shape else cells
        rr, cc = np.nonzero(cells); n_cells = 0
        for r, c in zip(rr, cc):
            x, y, z = A["xyz"][r, c]
            if axis == "z": remove[x, y, :] = True
            else: remove[:, y, z] = True
            n_cells += 1
        rep["axes"][axis] = {"view": va, "cells": n_cells, "components": A["components"], "align_iou": A["iou"]}
    # never carve below the first layer that is fully open in the drawing's lowest row: passages start at ground level, keep y >= 0
    remove, rep["restored_for_connectivity"] = carve_keep_connected(occ, remove)
    gone = occ & remove; rep["voxels_removed"] = int(gone.sum())
    d["voxels"] = [v for v in d["voxels"] if not remove[v["x"], v["y"], v["z"]]]
    bg = P.get("bridge_gaps")   # a mesh shell that came back detached (e.g. a facade layer 1-2 blocks in front of the body): fill the gap
    if bg:
        ax = "xyz".index(bg["axis"]); A = np.moveaxis(occ & ~remove, ax, -1); add = np.zeros_like(A)
        for g in range(1, bg["max"] + 1):
            for s in range(A.shape[-1] - g - 1):
                gap = A[..., s] & A[..., s + g + 1] & ~A[..., s + 1:s + g + 1].any(-1)
                for t in range(1, g + 1): add[..., s + t] |= gap
        add = np.moveaxis(add, -1, ax); have = {(v["x"], v["y"], v["z"]) for v in d["voxels"]}; c0 = d["voxels"][0]["c"]
        for x, y, z in np.argwhere(add):
            if (x, y, z) not in have: d["voxels"].append({"x": int(x), "y": int(y), "z": int(z), "c": c0})
        rep["bridged"] = int(add.sum())
    d["carved_open"] = rep; json.dump(d, open(src, "w")); json.dump(rep, open(_p(f"out/v2/{n}_carve.json"), "w"), indent=1); print(n, "carve", json.dumps(rep))

def filter_features(n):
    """keep only feature kinds the parts list names, at most the listed count each (highest evidence first): the detector
    otherwise turns sail tips into spires, a pole into a door, tower tops into chimneys"""
    from . import parts_list
    P = json.load(open(_p(f"art/final/meta/{n}_parts.json"))); allow = P.get("feature_kinds")
    if allow is None: return
    p = _p(f"art/final/meta/{n}_features.json"); F = json.load(open(p)); keep, drop = [], {}
    faces = {q["id"]: set(q["faces"]) for q in parts_list.iter_parts(P) if len(q.get("faces") or []) < 4}   # a part listed on some faces only
    for f in sorted(F["features"], key=lambda f: -(f.get("evidence") or 0)):
        k = f["kind"]
        if k in faces and f.get("view") and f["view"] not in faces[k]: drop[k + "@" + f["view"]] = drop.get(k + "@" + f["view"], 0) + 1; continue
        if k in allow and sum(g["kind"] == k for g in keep) < allow[k]: keep.append(f)
        else: drop[k] = drop.get(k, 0) + 1
    for kk, ki in F.get("kits", {}).items():   # hand overrides from the parts list (e.g. a red-framed window, not the detector's "none")
        ov = P.get("kit_overrides", {}).get(ki.get("kind"))
        if ov: ki.update(ov); ki["overridden"] = sorted(ov)
    F["features"] = keep; F["parts_filter"] = {"allowed": allow, "dropped": drop}
    F["counts"] = {k: sum(f["kind"] == k for f in keep) for k in allow}; json.dump(F, open(p, "w"), indent=1); print(n, "features kept", F["counts"], "dropped", drop)

def ensure_annotations(n, tag=None):
    """structured fields (glazing / plan / extent) the templates read, and part materials for a list written without them:
    one cached LLM call each, skipped when the list already has them"""
    from . import parts_list
    P = parts_list.load(n)
    if not P or settings().no_llm: return P
    if parts_list.missing_struct(P):
        P, _ = parts_list.annotate(n, P)
        json.dump(P, open(parts_list.path_of(n), "w"), indent=1); print(n, "parts annotated", P.get("struct_annotated"))
    if parts_list.missing_materials(P):
        P, _ = parts_list.annotate_materials(n, P, tag)
        json.dump(P, open(parts_list.path_of(n), "w"), indent=1); print(n, "parts materials", P.get("materials_annotated"))
    return P

def stage_palette(n):
    from . import palette_generic
    palette_generic.run(n)

def stage_albedo(n):
    from . import colour_albedo, noise_measure
    colour_albedo.build(n, chosen_tag(n), mesh=_p(f"out/{n}_lowpoly.glb"), dark_rules=True)
    noise_measure.run(n)

def stage_features(n):
    """vision-LLM grid reading of the elevations (settings.no_llm: image-only detector, $0), then the parts-list filter"""
    from . import feature_detect as fd
    fd.detect(n, chosen_tag(n), llm=not settings().no_llm)
    filter_features(n)

def prefetch(n):
    """style read (LLM, cached) + auto_cfg.prep while the mesh is generated; failures are logged, not fatal"""
    from . import auto_cfg
    if not settings().no_llm:
        try:
            from . import feature_detect as fd
            fd.haiku_style(n, chosen_tag(n))
        except Exception as e:
            print("  haiku_style prefetch failed:", e)
    try:
        auto_cfg.prep(n)
    except Exception as e:
        print("  auto_cfg.prep failed:", e)

def stage_combined(n):
    from . import combined
    return combined.run(n)
