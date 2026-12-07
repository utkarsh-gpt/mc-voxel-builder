#!/usr/bin/env python3
"""v6 pass renders: per-subject filmstrips, overview grid, castle step-by-step walkthrough, test-results table."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, f"{MFROOT}/scripts")
import lib
from compare import load, render
E = f"{MFROOT}"; V6 = f"{E}/v8"; OUT = f"{V6}/passes"
SUBJ = ["fox", "panda", "castle", "tavern", "clock_tower", "bus", "cottage"]
F = lambda n, b=False: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", n)
GREY = (190, 190, 190)
TINT = {"a": (220, 50, 50), "b_front_back": (245, 150, 30), "b_right_left": (240, 210, 30), "c": (40, 110, 230), "d": (150, 60, 200),
        "trim": (220, 50, 50), "miss": (40, 180, 70), "add": (40, 180, 70), "rem": (220, 50, 50), "thin": (40, 110, 230), "drop": (230, 40, 200)}
LEG = {"a": "a ghost grid", "b_front_back": "b front/back disagree", "b_right_left": "b right/left disagree", "c": "c thin miss", "d": "d one-view hole",
       "trim": "outside silhouette (trim)", "miss": "missing material (add)"}

def rend(occ, tints=(), s=None, maxw=470, maxh=380):
    """grey occupancy + tinted masks (later masks win); tinted voxels outside occ are drawn too (as overlays)"""
    occ = occ.copy(); col = np.zeros(occ.shape + (3,), np.uint8); col[...] = GREY
    for m, c in tints:
        if m is None: continue
        occ |= m; col[m] = c
    W, H, D = occ.shape
    if s is None:
        wpx = (W + D) * 0.866; hpx = (W + D) * 0.5 + H; s = max(2, min(maxw / wpx, maxh / hpx))
    return render(occ, col, s=s)

def fitbox(im, w, h):
    k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)

def text_panel(lines, w, h, title=None):
    im = Image.new("RGB", (w, h), (250, 250, 245)); d = ImageDraw.Draw(im); y = 8
    if title: d.text((10, y), title, fill=(20, 20, 90), font=F(19, True)); y += 30
    for ln in lines:
        col = (0, 0, 0); f = F(16)
        if isinstance(ln, tuple): ln, col = ln
        for chunk in wrap(ln, f, w - 20):
            d.text((10, y), chunk, fill=col, font=f); y += 21
    return im

def wrap(t, f, w):
    out, cur = [], ""
    for word in t.split(" "):
        nxt = (cur + " " + word).strip()
        if f.getlength(nxt) > w and cur: out.append(cur); cur = word
        else: cur = nxt
    return out + [cur]

def legend(im, keys):
    d = ImageDraw.Draw(im); y = im.height - 22 * len(keys) - 6
    for k in keys:
        d.rectangle([8, y + 3, 24, y + 17], fill=TINT[k], outline="black"); d.text((30, y), LEG.get(k, k), fill="black", font=F(14)); y += 22
    return im

def load_subj(s):
    od = f"{V6}/results/{s}__V8"; z = dict(np.load(f"{od}/stages.npz")); rep = json.load(open(f"{od}/report.json"))
    kinds = json.load(open(f"{od}/stage_kinds.json")); fin, fc, _, _ = load(f"{od}/model.json")
    assert fin.shape == z["clean"].shape, (fin.shape, z["clean"].shape)
    return z, rep, kinds, fin, fc

def fmt(v):
    if isinstance(v, float): return f"{v:.3f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))
    return str(v)

def check_rows(s, rep):
    """rows: (check, measured, threshold, result, action)"""
    C = rep["checks"]; rt = rep["route"]; animal = rt["route"] == "animal"; rows = []
    rows.append(("router: outline rectilinearity", f"{rt['rectilinearity']:.2f}", ">=0.37 building / <=0.27 animal",
                 rt["route"].upper(), ("SmL path: Sonnet parts + shape match + LLM colours" if animal else "building path: run checks a-d")))
    diag = "diagnostic only (animal route ignores it)"
    def act(k, fired):
        if animal: return diag if fired else "none"
        if not fired: return "none - region stays pure carve (B)"
        return {"a_ghost_grid": "LLM shapes: carve INTERSECT shapes in flagged layers",
                "b_front/back": "LLM shapes: intersect + fill from shapes in disagreeing region",
                "b_right/left": "LLM shapes: intersect + fill from shapes in disagreeing region",
                "c_thin": "thin add-back (LLM-free: carve fill / extend nearest)",
                "d_one_view_holes": "LLM subtract ops + cut silhouette-redundant hole voxels"}[k]
    a = C["a_ghost_grid"]; rows.append(("a ghost grid (share of base in ambiguous grid)", f"{a['value']*100:.1f}% ({a['rows_pct']}% of rows)", ">= 3.0% -> FAIL",
                                       "FAIL" if a["fired"] else "PASS", act("a_ghost_grid", a["fired"])))
    for k, lab in (("b_front/back", "b front/back outline"), ("b_right/left", "b right/left outline")):
        c = C[k]
        meas = f"IoU {c['value']:.3f}, disagree {c['area']*100:.1f}%" if c["value"] is not None else c.get("note", "n/a")
        if c["value"] is None:
            mv = rep.get("missing_views", {}).get(k.split("/")[1], {})
            rows.append((lab, c.get("note", "n/a"), "FAIL if IoU < 0.80 AND area >= 4%", "N/A", "pair check not computable; " + (mv.get("action", "") if mv else "")))
        else: rows.append((lab, meas, "FAIL if IoU < 0.80 AND area >= 4%", "FAIL" if c["fired"] else "PASS", act(k, c["fired"])))
    c = C["c_thin"]; rows.append(("c thin features unsupported", f"{c['value']} of {c['of']} blk^2", ">= 4 blk^2 -> FAIL", "FAIL" if c["fired"] else "PASS", act("c_thin", c["fired"])))
    c = C["d_one_view_holes"]; a_ = act("d_one_view_holes", c["fired"])
    if c.get("cut"): a_ = f"hole cut gated by trusted-view match {c['cut'][0]} -> {c['cut'][1]}: {c['cut'][2]} ({c.get('action_vox', 0)} subvoxels cut)"
    rows.append(("d one-view holes/arches", f"{c['value']} blk^2", ">= 4 blk^2 -> FAIL", "FAIL" if c["fired"] else "PASS", a_))
    for mv, info in rep.get("missing_views", {}).items():
        rows.append((f"missing view: {mv}", f"front L/R symmetry IoU {info['symmetry_iou']}", f">= {info['thr']} -> mirror colour", "MIRROR" if info["symmetry_iou"] >= info["thr"] else "NO MIRROR", info["action"]))
    llm_gate = "LLM CALLED (cached Sonnet parts)" if rep["llm_called"] else "NO LLM CALL"
    if not animal: rows.append(("gate: any of a / b / d failed?", "yes" if rep["llm_called"] else "no", "any FAIL -> call LLM", llm_gate, "apply shapes only inside flagged regions" if rep["llm_called"] else "keep pure B"))
    if "a2_ghost_vs_shapes" in C:
        c = C["a2_ghost_vs_shapes"]; rows.append(("a2 carve far from shapes (ghost)", f"{c['value']*100:.1f}% of base", "> 1 blk from shapes + silhouette-redundant + >= 3 blk", "FAIL" if c["fired"] else "PASS", "removed" if c["fired"] else "none"))
    if "d2_llm_subtract_ops" in C:
        c = C["d2_llm_subtract_ops"]; rows.append(("d2 LLM subtract ops (hollows)", c["value"] + (f" (drawn loss {c.get('lost_drawn')})" if c.get("lost_drawn") else ""), "drawn-outline loss <= 0.3%", "APPLIED" if c["fired"] else "NONE APPLIED", "carved hollows" if c["fired"] else "none (no op passed the guard)"))
    for k, lab, a_ in (("s_outside_silhouette", "s parts outside silhouette/hull", "trimmed"), ("s_missing_material", "s silhouette not covered by parts", "added back (thin add-back)")):
        if k in C: c = C[k]; rows.append((lab, f"{c['value']*100:.1f}%", "> 0 -> act", "FAIL" if c["fired"] else "PASS", a_ if c["fired"] else "none"))
    if "snap" in C: c = C["snap"]; rows.append(("s parts extent vs silhouette bbox", "scale " + ", ".join(f"{x:.2f}" for x in c["value"]), "abs(scale-1) > 3% -> snap", "FAIL" if c["fired"] else "PASS", "extent snapped" if c["fired"] else "none"))
    c = C["c2_thin_addback"]; t = rep["thin_addback_vox"]
    rows.append(("thin add-back (r4 port)", f"+{c['value']} blocks", "missed silhouette px (always on; count incl. block completion)", "ADDED" if c["fired"] else "NONE", f"b1 {t['b1_both_views']} / b2 {t['b2_extend_nearest']} subvoxels"))
    g = rep.get("thin_fill_gate", {}); rows.append(("thin fill from carve (v8 gated)", f"offered {g.get('offered', 0)}, kept {g.get('kept', 0)} (+{rep.get('thin_fill_carve_vox', 0)} blk)", "attached + adds drawn px + cleanliness gate", "ADDED" if g.get("kept") else ("REJECTED" if g.get("offered") else "NONE"), f"rejected: {g.get('rejected_detached', 0)} detached, {g.get('rejected_spiky', 0)} spiky"))
    c = C["f_fragments"]; rows.append(("floating fragments", f"{c['value']} blocks dropped, {c.get('kept_pieces', 0)} pieces kept (+{c.get('bridge_blocks', 0)} bridge)", "small piece adding < 30% unique drawn silhouette = noise", "FAIL" if c["fired"] else "PASS", ("noise dropped; " if c["fired"] else "") + ("silhouette pieces kept + bridged" if c.get("kept_pieces") else "none")))
    if "e_colour_islands" in C: c = C["e_colour_islands"]; rows.append(("e colour islands", f"{c['value']} blocks", "same-block islands <= 2 within a part", "FIXED" if c["fired"] else "PASS", "recoloured to same-part majority" if c["fired"] else "none"))
    if "h_interior_hollow" in C: c = C["h_interior_hollow"]; rows.append(("h interior hollow (26-conn)", f"-{c['value']} blocks (solid {rep.get('solid_blocks')})", "> 2 blocks from every surface", "HOLLOWED" if c["fired"] else "NONE", "invisible interior removed, 2-block shell kept"))
    cl = rep.get("cleanliness")
    if cl: rows.append(("cleanliness (v8)", f"score {cl['score']} (prot {cl['protrusion_pct']}%, jag {cl['jag']}, small {cl['small']}, wire {cl['wire_pct']}%)", "lower = cleaner; gate rejects +3% +0.5", "INFO", "used as gate for thin fill / fragments"))
    W, H, D = rep["size"] if "size" in rep else rep["dims"]; lim = 32 if animal else 40
    rows.append(("footprint", f"{W} x {D} (h {H})", f"max side <= {lim}", "PASS" if max(W, D) <= lim else "FAIL", "none"))
    au = rep["audit"]; rows.append(("rules: glass / creaking_heart", f"{au['glass']} / {au['creaking_heart']}", "window-only glass, 0 creaking", "PASS" if au["creaking_heart"] == 0 else "FAIL", "none"))
    return rows

def caption(s, rep):
    rt = rep["route"]; fired = []
    for r in check_rows(s, rep)[1:]:
        if r[3] in ("FAIL",) and "noise dropped" not in r[4]: fired.append(f"{r[0].split(' (')[0]} = {r[1]}" + (" (diagnostic only)" if "diagnostic" in r[4] else ""))
    return f"{s}: route {rt['route'].upper()} (rect {rt['rectilinearity']:.2f}); LLM {'yes' if rep['llm_called'] else 'NO'}; fired: " + ("; ".join(fired) if fired else "none")

# ------------------------------------------------------------------ filmstrip
PW, PH = 480, 400
def panel(img, title, n=None):
    im = Image.new("RGB", (PW, PH), "white"); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, PW - 1, PH - 1], outline=(180, 180, 180))
    d.text((8, 6), title, fill=(20, 20, 90), font=F(17, True))
    if n is not None: d.text((8, 28), f"{n:,} blocks", fill=(80, 80, 80), font=F(15))
    if img is not None:
        f = fitbox(img, PW - 12, PH - 56); im.paste(f, ((PW - f.width) // 2, 50 + (PH - 54 - f.height) // 2))
    return im

def stages(s):
    z, rep, kinds, fin, fc = load_subj(s); animal = rep["route"]["route"] == "animal"; S = lib.SUBJECTS[s]
    P = []
    th = [fitbox(Image.open(S["views"][v]).convert("RGB"), 225, 165) for v in S["views"]]
    grid = Image.new("RGB", (460, 340), "white")
    for i, t in enumerate(th[:4]): grid.paste(t, ((i % 2) * 230, (i // 2) * 170))
    P.append(("1 input drawings", grid, None, "4 orthographic drawings (+top if present)"))
    rt = rep["route"]
    P.append(("2 route decision", text_panel([f"outline rectilinearity = {rt['rectilinearity']:.2f}",
              "per view: " + ", ".join(f"{k} {v:.2f}" for k, v in rt["per_view"].items()),
              ">= 0.37 building, <= 0.27 animal", (f"ROUTE: {rt['route'].upper()}", (150, 0, 0)), rt["why"],
              f"grid {rep['dims'][0]}x{rep['dims'][1]}x{rep['dims'][2]} ({'animal compact' if animal else 'building 40'})"], 460, 340), None, ""))
    P.append((f"3 base: {kinds['base_kind']}", rend(z["base"]), int(z["base"].sum()), ""))
    if animal:
        ov = rend(z["base"], [(z["reg_trim"] & z["base"], TINT["trim"]), (z["reg_miss"], TINT["miss"])]); ov = legend(ov, ["trim", "miss"])
        P.append(("4 checks: parts vs drawings", ov, int(z["base"].sum()), ""))
        P.append(("5 after shape match (trim/snap)", rend(z["shapes"]), int(z["shapes"].sum()), ""))
    else:
        keys = [k for k in ("b_front_back", "b_right_left", "d", "c", "a") if (("reg_" + k) in z and (z["reg_" + k] & z["base"]).any())]
        ov = rend(z["base"], [(z["reg_" + k] & z["base"], TINT[k]) for k in keys]); ov = legend(ov, keys) if keys else ov
        P.append(("4 checks overlay" + ("" if keys else ": all PASS"), ov, int(z["base"].sum()), ""))
        if "sh_fill_added" in z:
            im = rend(z["shapes"], [(z["sh_fill_added"] & z["shapes"], TINT["add"])])
            rem = z["base"] & ~z["shapes"]
            if rem.any():
                ins = fitbox(rend(rem, [(rem, TINT["rem"])]), 150, 130); im.paste(ins, (im.width - ins.width - 4, 4))
            P.append(("5 shapes applied (green add; inset red = removed)", im, int(z["shapes"].sum()), ""))
        else: P.append(("5 shapes: skipped (no LLM)", rend(z["shapes"]), int(z["shapes"].sum()), ""))
    P.append(("6 after thin add-back (blue)", rend(z["thin"], [(z["thin_added"], TINT["thin"])]), int(z["thin"].sum()), ""))
    P.append(("7 fragment cleanup (pink dropped)", rend(z["clean"], [(z["dropped"], TINT["drop"])]), int(z["clean"].sum()), ""))
    P.append(("8 final coloured (interior hollowed)", render(fin, fc, s=8), int(fin.sum()), ""))
    return P, rep, z, fin, fc

def filmstrip(s):
    P, rep, *_ = stages(s)
    ims = [panel(img, t, n) for t, img, n, _ in P]
    cols = 4; rows = (len(ims) + cols - 1) // cols
    out = Image.new("RGB", (cols * PW + 10 * (cols + 1), 70 + rows * (PH + 10)), "white"); d = ImageDraw.Draw(out)
    cap = caption(s, rep); y = 6
    for ln in wrap(cap, F(18, True), out.width - 20): d.text((10, y), ln, fill="black", font=F(18, True)); y += 24
    for i, im in enumerate(ims): out.paste(im, (10 + (i % cols) * (PW + 10), 60 + (i // cols) * (PH + 10)))
    p = f"{OUT}/{s}_passes.png"; out.save(p); return p

# ------------------------------------------------------------------ castle walkthrough
def walkthrough(s="castle"):
    od = f"{OUT}/{s}_walkthrough"; os.makedirs(od, exist_ok=True)
    for f in os.listdir(od): os.remove(f"{od}/{f}")
    z, rep, kinds, fin, fc = load_subj(s); C = rep["checks"]; rows = {r[0]: r for r in check_rows(s, rep)}; S = lib.SUBJECTS[s]
    steps = []
    th = [fitbox(Image.open(S["views"][v]).convert("RGB"), 440, 330) for v in S["views"]]
    g = Image.new("RGB", (900, 680), "white")
    for i, t in enumerate(th[:4]): g.paste(t, ((i % 2) * 450, (i // 2) * 340))
    steps.append(("input", "Input drawings", g, None, ["Orthographic drawings: " + ", ".join(S["views"]), "Nothing computed yet."], None))
    rt = rep["route"]; r0 = rows["router: outline rectilinearity"]
    steps.append(("route", "Router", None, None, [f"Measures how much of each silhouette outline runs straight along the axes.",
                  "per view: " + ", ".join(f"{k} {v:.2f}" for k, v in rt["per_view"].items()), f"mean = {rt['rectilinearity']:.2f}",
                  f"threshold: >= 0.37 building, <= 0.27 animal", f"Decision: {rt['route'].upper()} -> {r0[4]}"], ("measured " + r0[1] + " vs " + r0[2], rt["route"].upper())))
    steps.append(("base", "Base: carve + depth (B)", rend(z["base"], s=12), int(z["base"].sum()), ["Visual-hull carve from the 4 silhouettes, refined with the depth maps (round 2/3 B0).",
                  "This is the volume every later step edits. No LLM."], None))
    for key, tk, title, desc in (("a ghost grid (share of base in ambiguous grid)", "a", "Check (a) ghost grid", "Layers where BOTH front and side silhouettes split into >=2 runs: carving can only make a grid of columns, which may be phantom towers. Red = base voxels in those ambiguous cells."),
                                 ("b front/back outline", "b_front_back", "Check (b) front/back outlines", "Front vs mirrored back silhouette. If they disagree (angled drawing) the carve is cut by the wrong outline. Orange = rays through the disagreeing area."),
                                 ("b right/left outline", "b_right_left", "Check (b) right/left outlines", "Right vs mirrored left silhouette, same test. Yellow = disagreeing area."),
                                 ("c thin features unsupported", "c", "Check (c) thin parts", "Drawn features thinner than 3 blocks that the base barely covers (spires, poles, flags). Blue = flagged rays."),
                                 ("d one-view holes/arches", "d", "Check (d) one-view holes", "See-through openings drawn in only one view of a pair: carving cannot cut them. Purple = flagged rays.")):
        r = rows[key]; m = z.get("reg_" + tk); m = (m & z["base"]) if m is not None else None
        im = rend(z["base"], [(m, TINT[tk])] if m is not None and m.any() else [], s=12)
        steps.append((f"check_{tk}", title, im, int(z["base"].sum()), [desc, f"flagged blocks: {int(m.sum()) if m is not None else 0}", f"action: {r[4]}"], (f"measured {r[1]}  |  threshold {r[2]}", r[3])))
    g_ = rows["gate: any of a / b / d failed?"]
    steps.append(("gate", "LLM gate", None, None, ["Only if any of a / b / d fails do we use the LLM parts (cached Sonnet, ~$0.013-0.033 direct API).",
                  "Shapes are applied ONLY inside the flagged regions; everything else stays pure carve.", f"result: {g_[3]}"], (f"failed checks present: {g_[1]}", "FAIL -> LLM" if rep["llm_called"] else "PASS -> no LLM")))
    if "sh1" in z:
        rem = z["base"] & ~z["sh1"]; im = rend(z["sh1"], [(z["sh_fill_added"] & z["sh1"], TINT["add"])], s=12)
        if rem.any(): ins = fitbox(rend(rem, [(rem, TINT["rem"])]), 300, 260); im.paste(ins, (im.width - ins.width - 4, 4))
        steps.append(("shapes_intersect", "Shapes: intersect + fill in flagged regions", im, int(z["sh1"].sum()),
                      [f"Inside a/b regions: keep carve only where it lies within (dilated) LLM shapes, plus shape voxels inside the exact silhouettes.",
                       f"removed {int(rem.sum()):,} blocks (inset, red), added {int((z['sh_fill_added'] & z['sh1']).sum()):,} (green)."], None))
        r = rows.get("a2 carve far from shapes (ghost)"); gh = z["sh_ghost_removed"]
        im = rend(z["sh2"], [(gh, TINT["rem"])], s=12)
        steps.append(("ghost_remove", "Shapes: remove carve far from any shape", im, int(z["sh2"].sum()),
                      [f"Carve blobs >= 8 blocks lying > 1.5 blocks from every LLM shape AND redundant for all silhouettes are removed (red = removed, drawn for reference).",
                       f"removed {int(gh.sum()):,} blocks"], (f"measured {r[1]} | {r[2]}", r[3])))
        r = rows.get("d2 LLM subtract ops (hollows)"); sb = z["sh_subtract"]
        im = rend(z["sh3"], [(sb, TINT["d"])], s=12)
        steps.append(("subtract", "Shapes: LLM subtract ops (hollows)", im, int(z["sh3"].sum()),
                      ["Each LLM subtract (courtyard, arch, hollow) is applied only if >= 90% of it is silhouette-redundant (no drawing shows material there).",
                       f"removed {int(sb.sum()):,} blocks"], (f"measured {r[1]} | {r[2]}", r[3])))
    r = rows["thin add-back (r4 port)"]
    steps.append(("thin_addback", "Thin add-back (round-4 port)", rend(z["thin"], [(z["thin_added"], TINT["thin"])], s=12), int(z["thin"].sum()),
                  ["b1: silhouette pixels missed in both axis views get the carve voxels back; b2: remaining misses touching the model extend the nearest column. Clipped to silhouettes, kept out of subtract regions.",
                   f"blue = {r[1]} ({r[4]})"], (f"measured {r[1]} | {r[2]}", r[3])))
    r = rows["floating fragments"]
    steps.append(("fragments", "Floating-fragment cleanup", rend(z["clean"], [(z["dropped"], TINT["drop"])], s=12), int(z["clean"].sum()),
                  ["6-connected pieces smaller than max(4 blocks, 0.5% of the largest piece) are dropped (pink).", f"dropped {r[1]}"], (f"measured {r[1]} | {r[2]}", r[3])))
    au = rep["audit"]; r = rows["rules: glass / creaking_heart"]; rf = rows["footprint"]
    steps.append(("final", "Final coloured model", render(fin, fc, s=12), int(fin.sum()),
                  ["Colour: drawing-pixel clusters (lighting-flattened), LLM part colour on shape-covered blocks or where drawing agrees; window-only glass.",
                   f"palette {au['palette']} blocks; glass {au['glass']}; creaking_heart {au['creaking_heart']}; footprint {rf[1]} ({rf[3]})"], (f"rules {r[1]} | {r[2]}", r[3])))
    paths = []
    for i, (slug, title, im, n, desc, res) in enumerate(steps, 1):
        Wd, Ht = 1700, 900; out = Image.new("RGB", (Wd, Ht), "white"); d = ImageDraw.Draw(out)
        d.text((20, 14), f"Step {i:02d}/{len(steps)} - {title}", fill=(20, 20, 90), font=F(30, True))
        if im is not None:
            f = fitbox(im, 1000, 800); out.paste(f, (20 + (1000 - f.width) // 2, 80 + (800 - f.height) // 2))
        x0 = 1050 if im is not None else 40; tw = Wd - x0 - 30; y = 90
        if n is not None: d.text((x0, y), f"{n:,} blocks", fill="black", font=F(28, True)); y += 50
        if res:
            ok = res[1].startswith(("PASS", "NONE", "BUILDING", "ANIMAL")) or res[1] == "PASS"
            colr = (30, 140, 50) if res[1].startswith("PASS") else ((200, 40, 40) if "FAIL" in res[1] else (40, 90, 180))
            d.rounded_rectangle([x0, y, x0 + 260, y + 56], 10, fill=colr); d.text((x0 + 14, y + 12), res[1][:18], fill="white", font=F(26, True)); y += 72
            for ln in wrap(res[0], F(21), tw): d.text((x0, y), ln, fill="black", font=F(21)); y += 28
            y += 12
        for para in desc:
            for ln in wrap(para, F(20), tw): d.text((x0, y), ln, fill=(40, 40, 40), font=F(20)); y += 27
            y += 10
        d.text((20, Ht - 30), caption(s, rep)[:200], fill=(110, 110, 110), font=F(15))
        p = f"{od}/{i:02d}_{slug}.png"; out.save(p); paths.append(p)
    return paths

# ------------------------------------------------------------------ table
def table():
    md = ["# v8 test results - all checks, all 7 subjects", "",
          "PASS = check found nothing to fix (no action). FAIL = check flagged a region and the listed action ran. On the animal route the building checks (a-d) are measured for reference only.", "",
          "| Subject | Check | Measured | Threshold | Result | Action |", "|---|---|---|---|---|---|"]
    allrows = []
    for s in SUBJ:
        rep = json.load(open(f"{V6}/results/{s}__V8/report.json"))
        for r in check_rows(s, rep): md.append(f"| {s} | " + " | ".join(r) + " |"); allrows.append((s,) + r)
    open(f"{OUT}/test_results.md", "w").write("\n".join(md) + "\n")
    widths = [130, 360, 300, 400, 290, 560]; rh = 26; f = F(15); fb = F(15, True)
    out = Image.new("RGB", (sum(widths) + 20, 70 + rh * (len(allrows) + 1)), "white"); d = ImageDraw.Draw(out)
    d.text((10, 10), "v8 test results: every check, all 7 subjects (PASS = nothing to fix; FAIL = flagged -> action ran; animal route: a-d diagnostic)", fill="black", font=F(18, True))
    y = 44; x = 10
    for wdt, h in zip(widths, ["Subject", "Check", "Measured", "Threshold", "Result", "Action"]): d.rectangle([x, y, x + wdt, y + rh], fill=(40, 40, 80)); d.text((x + 5, y + 4), h, fill="white", font=fb); x += wdt
    prev = None
    for i, r in enumerate(allrows):
        y += rh; x = 10; band = (245, 245, 250) if SUBJ.index(r[0]) % 2 else (255, 255, 255)
        for j, (wdt, v) in enumerate(zip(widths, r)):
            bg = band
            if j == 4: bg = {"PASS": (200, 235, 200), "FAIL": (245, 200, 200)}.get(v, (210, 220, 245))
            d.rectangle([x, y, x + wdt, y + rh], fill=bg, outline=(220, 220, 220))
            txt = v if (j or r[0] != prev) else ""
            while f.getlength(txt) > wdt - 8: txt = txt[:-2]
            d.text((x + 5, y + 4), txt, fill="black", font=fb if j in (0, 4) else f); x += wdt
        prev = r[0]
    out.save(f"{OUT}/test_results.png")
    return "\n".join(md)

# ------------------------------------------------------------------ overview
def overview():
    cols = [("Tripo", None), ("v6", f"{E}/v6/results/{{s}}__V6"), ("v8", f"{V6}/results/{{s}}__V8")]
    cw, ch = 520, 250; met = json.load(open(f"{V6}/compare/metrics.json"))
    out = Image.new("RGB", (130 + cw * len(cols), 40 + (ch + 34) * len(SUBJ)), "white"); d = ImageDraw.Draw(out)
    for j, (n, _) in enumerate(cols): d.text((130 + j * cw + 10, 10), n, fill=(20, 20, 90), font=F(20, True))
    for i, s in enumerate(SUBJ):
        y = 40 + i * (ch + 34); rep = json.load(open(f"{V6}/results/{s}__V8/report.json"))
        d.text((8, y + ch // 2 - 20), s, fill="black", font=F(18, True)); d.text((8, y + ch // 2 + 4), rep["route"]["route"] + (" +LLM" if rep["llm_called"] else " no LLM"), fill=(120, 0, 0), font=F(14))
        for j, (n, p) in enumerate(cols):
            path = lib.SUBJECTS[s]["base"] if p is None else f"{p.format(s=s)}/model.json"
            if not os.path.exists(path): continue
            A, Ac, _, _ = load(path); im = fitbox(render(A, Ac, s=6), cw - 10, ch)
            out.paste(im, (130 + j * cw + (cw - im.width) // 2, y))
            key = {"Tripo": "tripo", "v6": "V6", "v8": "V8"}[n]; m = met[s].get(key, {})
            t = f"{m.get('blocks', '')} blk  match {m.get('drawing_match', '')}  thin {m.get('thin_recall', '')}" + (f"  IoU {m['iou_vs_tripo']}" if m.get("iou_vs_tripo") else "")
            d.text((130 + j * cw + 8, y + ch + 6), t, fill=(60, 60, 60), font=F(13))
    out.save(f"{OUT}/overview.png")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for s in SUBJ: print(filmstrip(s))
    print(walkthrough("castle")); overview(); print(table())
