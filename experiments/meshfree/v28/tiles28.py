"""round 28b: TEXTURE-TILE SHEET test. The one NB2 sheet call also draws one flat texture swatch per listed material; the swatch's noise,
measured like the block table's, picks a noise-matched base block. Report only: pipeline defaults unchanged, no build, cached lists only.
Rules written and committed BEFORE any paid call or any tile was seen.

SUBJECTS / SPEND (Utkarsh approved 3 paid NB2 calls, pt54u "reduce it down to 3 buildings"): st_james (rubble sandstone), robarts (smooth precast
concrete), cathedral. The tavern was asked for, but it has no photo: its only inputs are the generated front/side drawings of the old seed run
(seed/run/tavern/ortho), the photo prompt is written for a photo, and it has no round-24-era photo sheet to compare elevations with, so the
cathedral replaces it (the brief's fallback). Exactly one call per subject, booked in v28/fal_ledger.jsonl BEFORE it is sent (round-24 format);
hard cap $0.30 for the round (3 x $0.08 = $0.24); a booked call counts even if it fails; no retry, no re-roll, no redraw. FAL_KEY from the
environment, never printed. Input image: the same photo the production sheet used (v19/inputs/<s>_photo.jpg). 1K, png, num_images 1.

PROMPT CHANGE: today's new19.photo_prompt(SUBJ[s][1]) unchanged, with two edits: (1) STYLE's "captions, text or labels" gets "(except the swatch
names)"; (2) TILE_TEXT (below) is appended. Material names = the cached list's C lines for the subject (the v27 P_calm_two plan's materials, in
list order), e.g. st_james: sandstone wall, slate roof, copper roof, timber porch, stone trim steps.
LAYOUT: aspect_ratio 4:5 (portrait). The 2x2 elevation sheet fills the top square (full width), one row of N square swatches below it. This keeps
the elevation cells at ~ full width / 2 (about -12% linear vs the 1:1 sheet's 512 px cells, instead of -25%+ for a strip inside a 1:1 image).
CROP (deterministic): ink = min(RGB) < 235 or ptp(RGB) > 25, opened 3x3. Boundary = middle of the longest run of rows with ink fraction < 0.002
in y in [0.55 H, 0.97 H] (fallback y = W). Elevations = rows above -> v28/sheets/t28_<s>_sheet.png (rows 2, cols 2), split with v8/sheet/split8
(V7S/HERE pointed at v28, views in v28/views/t28_<s>/; nothing written under v19). Tiles = rows below: connected ink components with area >=
0.5% of the strip and bbox aspect in [0.6, 1.67]; if more than N, the N largest; sorted left to right = list order (labels read by eye only).
Fewer than N -> the missing ones are "no tile" (untestable). Each tile = its bbox inset by 12% per side (borders, antialias, label overlap).
TILE NOISE (no feature mask): PRIMARY noise16 = the tile resampled to 16 x 16 (area mean in linear light; table27's resolution), then 100 x mean
OKLab distance of the 16 x 16 pixels from their OKLab mean = exactly the blocks27 `noise` definition, so the units match and the MAP IS THE
IDENTITY (target = noise16). Reported too, at full tile resolution with noise28's mask-normalised Gaussians: speckle = ||lab - LP_1||, texel =
||LP_1 - LP_(side/16)|| (1 px .. one texel), light = ||LP_(side/4) - mean|| (lighting gradient; tile "not flat-lit" when light > 0.5 x
noise16, flagged, still measured), and tile colour dE = 100 x OKLab(tile mean) vs the listed colour.
EXPECTATIONS (on noise16, stated before generation; same spirit as noise28, adapted to these three):
  T1 st_james 'sandstone wall' > robarts 'light precast panel'        T2 st_james 'sandstone wall' > robarts 'textured brown-grey infill'
  T3 st_james 'sandstone wall' > robarts 'concrete ribbed shaft'      T4 st_james 'sandstone wall' > cathedral 'tan limestone' (stone is mid)
  T5 cathedral 'tan limestone' > robarts 'light precast panel'        T6 st_james 'copper roof' < st_james 'sandstone wall' (copper smooth-ish)
  T7 robarts 'light precast panel' <= median noise16 of all measured tiles
  Verdict: PASS = every testable one holds; PARTIAL >= 5/7 of the testable; FAIL below. A missing tile makes its expectations untestable.
  Secondary (reported, not the verdict): the same on noise28's quantile map (all tiles pooled) gives the same ranking by construction, so only
  the identity map is used for proposals.
PROPOSAL: noise28 S5 unchanged (NM1 named block kept when dE <= 30 and |noise - target| <= 2.5; NM2 else min |noise - target|/2.5 + dE/6 among
same-kind allowed blocks with dE <= 12, named -0.5; NM3 none -> keep the current base), dE vs the LISTED colour, face top for roofs.
Compared with the P_calm_two plan's base and with noise28's proposal (v28/noise28.json).
ELEVATION QUALITY (new sheet vs the production sheet v19/views/o5_<s>, which the round-24 builds use): per panel (front/right/back/top) silhouette
IoU (split8.sil_iou on bbox-cropped masks), aspect ratio change, silhouette height in px (resolution), and split8's kept/dropped panels. Re-roll
baseline: o5_<s> vs o5_<s>_S (another NB2 sheet of the same photo, round 24 strict prompt) where it exists (st_james, cathedral).
  DEGRADED if any of: split8 drops a panel the production sheet kept; front IoU < baseline IoU - 0.05 (robarts, no baseline: front IoU < 0.80);
  front aspect off by > 10%; front silhouette height < 0.80 x the production one. Plus by eye.
usage: python tiles28.py gen <s>      PAID, one call (refuses without N28_FAL_CAP, beyond the cap, or if <s> was already booked)
       python tiles28.py report       free: crop, split, measure, propose, compare -> v28/tiles28.json, v28/renders/tiles_<s>.png, tiles28_overview.png
"""
import os, sys, json, time, urllib.request
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for v in ("v27", "v19", "v18", "v17", "v16", "v14", "v28"): sys.path.insert(0, f"{E}/{v}")
LEDGER = f"{HERE}/fal_ledger.jsonl"; NB2 = "fal-ai/nano-banana-2/edit"; USD = 0.08; ROUND_CAP = 0.30; MAX_CALLS = 3
SUBJECTS = ["st_james", "robarts", "cathedral"]; RUN = f"{E}/v27/runs/P_calm_two"; RAW = f"{HERE}/raw"; SHEETS = f"{HERE}/sheets"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def materials(s): return [m["name"] for m in json.load(open(f"{RUN}/plans/pal_{s}.json"))["materials"]]
def tile_text(names):
    n = len(names); lst = "; ".join(f"{i + 1}) {x}" for i, x in enumerate(names))
    return (f"\n\nPORTRAIT SHEET (4:5). The 2x2 sheet of drawings described above fills the TOP SQUARE of the image (full width, same four cells). "
            f"Below it, after a clear white gap, draw ONE ROW of {n} equal square MATERIAL SWATCHES, left to right in this order: {lst}. "
            "Each swatch is a flat-lit, straight-on, close-up texture of that material's surface only, a patch about 1 metre by 1 metre (one Minecraft block), "
            "in its true colour as in Image 1, with its own grain, roughness, stones, mortar joints, planks or tiles at true scale. "
            "The texture fills the whole square edge to edge: no outline, no border, no line art, no shading gradient, no shadows, no building edges, no windows, doors or ornament. "
            "Under each swatch write its name in small plain black letters; those names are the only text in the image.")
def prompt(s):
    import new19
    base = new19.photo_prompt(new19.SUBJ[s][1]); assert "captions, text or labels" in base
    return base.replace("captions, text or labels", "captions, text or labels (except the swatch names)") + tile_text(materials(s))
def ledger():
    L = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; return L, round(sum(x["usd"] for x in L), 4)
def gen(s):
    cap = float(os.environ.get("N28_FAL_CAP") or 0)
    if cap <= 0: raise SystemExit("N28_FAL_CAP not set: no paid call")
    cap = min(cap, ROUND_CAP); L, tot = ledger(); out = f"{RAW}/t28_{s}.png"; os.makedirs(RAW, exist_ok=True)
    if s not in SUBJECTS: raise SystemExit(f"{s} not a round-28b subject")
    if any(x["subject"] == s for x in L) or os.path.exists(out): raise SystemExit(f"{s}: already booked (no retry / re-roll)")
    if len(L) >= MAX_CALLS or tot + USD > cap + 1e-9: raise SystemExit(f"CAP: {len(L)} calls, {tot:.2f} + {USD} > {cap}")
    p = prompt(s); photo = f"{E}/v19/inputs/{s}_photo.jpg"
    import fal_client
    cli = fal_client.SyncClient(key=os.environ["FAL_KEY"]); url = cli.upload_file(photo)
    row = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "round": 28, "kind": "sheet-tiles", "subject": s, "model": NB2, "usd": USD, "cum_usd": round(tot + USD, 4),
           "tag": f"t28_{s}", "prompt": "photo_prompt+tiles28", "aspect_ratio": "4:5", "status": "sent"}
    open(LEDGER, "a").write(json.dumps(row) + "\n"); open(f"{RAW}/t28_{s}_prompt.txt", "w").write(p)
    def note(**kw):
        L2, _ = ledger(); L2[-1].update(kw); open(LEDGER, "w").write("".join(json.dumps(r) + "\n" for r in L2))
    try:
        hh = cli.submit(NB2, arguments={"prompt": p, "image_urls": [url], "aspect_ratio": "4:5", "resolution": "1K", "output_format": "png", "num_images": 1})
        res = hh.get(); im = res["images"][0]; urllib.request.urlretrieve(im["url"], out)
        note(status="ok", request_id=getattr(hh, "request_id", None), out_w=im.get("width"), out_h=im.get("height")); print("OK", s, im.get("width"), im.get("height"), "round-28 fal", ledger()[1], flush=True)
    except Exception as e:
        note(status="failed-no-image" if not os.path.exists(out) else "ok", error=f"{type(e).__name__}: {str(e)[:160]}"); print("FAIL", s, type(e).__name__, str(e)[:200], flush=True)

# ------------------------------------------------------------------ free part
def ink(a): return ndimage.binary_opening((a.min(-1) < 235) | (np.ptp(a, -1) > 25), np.ones((3, 3)))
def cut(s):
    a = np.asarray(Image.open(f"{RAW}/t28_{s}.png").convert("RGB")).astype(int); H, W = a.shape[:2]; k = ink(a); fr = k.mean(1)
    lo, hi = int(0.55 * H), int(0.97 * H); best = None; st = None
    for y in range(lo, hi + 1):
        e = y <= hi - 1 and fr[y] < 0.002
        if e and st is None: st = y
        if not e and st is not None:
            if best is None or y - st > best[1] - best[0]: best = (st, y)
            st = None
    yb = (best[0] + best[1]) // 2 if best else W
    return a, yb, best
def tiles(a, yb, n):
    strip = a[yb:]; k = ink(strip); lb, m = ndimage.label(k); objs = ndimage.find_objects(lb); comps = []
    for i, sl in enumerate(objs, 1):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start; area = (lb[sl] == i).sum()
        if area >= 0.005 * k.size and 0.6 <= w / max(h, 1) <= 1.67: comps.append((area, sl))
    if len(comps) > n: comps = sorted(comps, key=lambda c: -c[0])[:n]
    comps = sorted(comps, key=lambda c: c[1][1].start); out = []
    for _, sl in comps:
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop; dy, dx = int(0.12 * (y1 - y0)), int(0.12 * (x1 - x0))
        out.append(dict(box=[int(x0 + dx), int(yb + y0 + dy), int(x1 - dx), int(yb + y1 - dy)], rgb=strip[y0 + dy:y1 - dy, x0 + dx:x1 - dx].astype(np.uint8)))
    return out
def tile_noise(rgb):
    import c27, table27
    from noise28 import gmask
    lin = table27.lin(rgb.astype(float) / 255); h, w = lin.shape[:2]
    r16 = np.stack([np.asarray(Image.fromarray(lin[..., c].astype(np.float32), mode="F").resize((16, 16), Image.BOX)) for c in range(3)], -1)
    ok16 = table27.lin_to_ok(r16.reshape(-1, 3)); n16 = 100 * float(np.linalg.norm(ok16 - ok16.mean(0), axis=1).mean())
    ok = c27.rgb_to_ok(rgb.astype(float)); m = np.ones((h, w), bool); side = min(h, w)
    l1, _ = gmask(ok, m, 1.0); lt, _ = gmask(ok, m, max(1.0, side / 16)); lq, _ = gmask(ok, m, max(1.0, side / 4))
    mean = ok.reshape(-1, 3).mean(0)
    return dict(noise16=round(n16, 2), speckle=round(100 * float(np.linalg.norm(ok - l1, axis=-1).mean()), 2), texel=round(100 * float(np.linalg.norm(l1 - lt, axis=-1).mean()), 2),
                light=round(100 * float(np.linalg.norm(lq - mean, axis=-1).mean()), 2), mean_ok=[round(float(x), 4) for x in mean], px=[int(w), int(h)]), np.linalg.norm(ok - lt, axis=-1)
def split(s, yb, a):
    import new19  # noqa: only for the split env paths below (no new19 function that writes is called)
    sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/v2"); sys.path.append(f"{E}/v7/sheet"); sys.path.insert(0, f"{E}/v8")
    import split8; split8.V7S = SHEETS; split8.HERE = HERE; os.makedirs(SHEETS, exist_ok=True)
    tag = f"t28_{s}"; Image.fromarray(a[:yb].astype(np.uint8)).save(f"{SHEETS}/{tag}_sheet.png")
    json.dump({"rows": 2, "cols": 2, "order": ["front", "right", "back", "top"]}, open(f"{SHEETS}/{tag}_sheet.json", "w"))
    keep, rep, iso = split8.process(tag); return dict(kept=rep.get("kept"), dropped=rep.get("dropped"), cells=rep.get("cells")), split8
def bbox_mask(p):
    m = np.asarray(Image.open(p)) > 0; ys, xs = np.nonzero(m); return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def compare(s, split8, sp):
    out = {}
    for v in ("front", "right", "back", "top"):
        pn, po, pb = f"{HERE}/views/t28_{s}/{v}_mask.png", f"{E}/v19/views/o5_{s}/{v}_mask.png", f"{E}/v19/views/o5_{s}_S/{v}_mask.png"
        if not (os.path.exists(pn) and os.path.exists(po)): out[v] = dict(missing=not os.path.exists(pn)); continue
        a, b = bbox_mask(pn), bbox_mask(po); r = dict(iou=round(split8.sil_iou(a, b), 3), aspect_new=round(split8.asp(a), 3), aspect_old=round(split8.asp(b), 3), h_new=int(a.shape[0]), h_old=int(b.shape[0]))
        if os.path.exists(pb): r["baseline_iou_S"] = round(split8.sil_iou(bbox_mask(pb), b), 3); r["baseline_aspect_S"] = round(split8.asp(bbox_mask(pb)), 3)
        out[v] = r
    f = out.get("front", {}); reasons = []
    prod = (json.load(open(f"{E}/v19/split19_report.json")).get(f"o5_{s}") or {}).get("checks", {}).get("kept") or []
    lost = [v for v in prod if v not in (sp.get("kept") or [])]
    if lost: reasons.append(f"split8 dropped {lost} (production kept them): {sp.get('dropped')}")
    if f.get("missing") or "iou" not in f: reasons.append("front panel missing")
    else:
        if "baseline_iou_S" in f and f["iou"] < f["baseline_iou_S"] - 0.05: reasons.append(f"front IoU {f['iou']} < baseline {f['baseline_iou_S']} - 0.05")
        if "baseline_iou_S" not in f and f["iou"] < 0.80: reasons.append(f"front IoU {f['iou']} < 0.80")
        if abs(f["aspect_new"] / f["aspect_old"] - 1) > 0.10: reasons.append("front aspect off > 10%")
        if f["h_new"] < 0.80 * f["h_old"]: reasons.append(f"front height {f['h_new']} < 0.8 x {f['h_old']}")
    return out, reasons
def report():
    import c27, mass18, mat19
    from c27 import rgb_to_ok
    T = c27.t27(); ids, _ = mass18.v4b.block_table(); ids = list(ids); fam = mat19.families(); kind = lambda b: mat19.KIND.get(fam.get(b), "masonry")
    decor = lambda i: any(i.startswith(d) or d in i for d in ("chiseled_", "cracked_", "mossy_", "moss_block", "gilded_"))
    FLAT = lambda i: (i.endswith("_concrete") or i == "terracotta" or (i.endswith("_terracotta") and "glazed" not in i) or i in ("quartz_block", "smooth_quartz"))
    allowed = [i for i in ids if i in T and not FLAT(i) and "glass" not in i]
    n28 = json.load(open(f"{HERE}/noise28.json")) if os.path.exists(f"{HERE}/noise28.json") else {"subjects": {}}
    out = {"ledger": ledger()[0], "fal_usd": ledger()[1], "subjects": {}}; imgs = {}
    for s in SUBJECTS:
        if not os.path.exists(f"{RAW}/t28_{s}.png"): out["subjects"][s] = dict(error="no sheet"); continue
        plan = json.load(open(f"{RUN}/plans/pal_{s}.json")); names = [m["name"] for m in plan["materials"]]
        a, yb, gap = cut(s); tl = tiles(a, yb, len(names)); sp, split8 = split(s, yb, a); cmpr, reasons = compare(s, split8, sp)
        mats = []; used = set(); nm28 = {m["name"]: m for m in n28["subjects"].get(s, {}).get("materials", [])}
        order = sorted(range(len(names)), key=lambda j: -plan["materials"][j]["share"])
        rows = {}
        for j in order:
            m = plan["materials"][j]; g = [g for g in plan["groups"] if j in g["member_idx"]][0]; face = "top" if m["role"] == "roof" else "side"
            listed = rgb_to_ok([int(m["listed"][q:q + 2], 16) for q in (1, 3, 5)]); dE = lambda i: 100 * float(np.linalg.norm(np.array(T[i]["ok_" + face]) - listed))
            r = dict(name=m["name"], role=m["role"], share=m["share"], listed=m["listed"], named=m["named"], cur_base=g["base"], cur_noise=T[g["base"]]["noise"], cur_dE=round(dE(g["base"]), 1), face=face,
                     n28_sheet_total=(nm28.get(m["name"]) or {}).get("total"), n28_prop=(nm28.get(m["name"]) or {}).get("prop"))
            if j < len(tl):
                tn, hp = tile_noise(tl[j]["rgb"]); r.update(tn); r["box"] = tl[j]["box"]; r["tile_dE_listed"] = round(100 * float(np.linalg.norm(np.array(tn["mean_ok"]) - listed)), 1)
                r["flat_lit"] = tn["light"] <= 0.5 * tn["noise16"]; tgt = tn["noise16"]; r["target"] = tgt; k = kind(m["named"]); nb = m["named"]
                cand = [i for i in allowed if kind(i) == k and i not in used and (not decor(i) or i == nb)]
                if nb in cand and dE(nb) <= 30 and abs(T[nb]["noise"] - tgt) <= 2.5: pick, why = nb, "NM1 named fits noise"
                else:
                    near = [i for i in cand if dE(i) <= 12]
                    if near: pick = min(near, key=lambda i: abs(T[i]["noise"] - tgt) / 2.5 + dE(i) / 6 - (0.5 if i == nb else 0)); why = "NM2"
                    else: pick, why = g["base"], "NM3 kept current"
                used.add(pick); r.update(prop=pick, prop_noise=T[pick]["noise"], prop_dE=round(dE(pick), 1), prop_why=why, swap=pick != g["base"]); imgs[(s, j)] = (tl[j]["rgb"], hp)
            else: r["no_tile"] = True
            rows[j] = r
        out["subjects"][s] = dict(boundary_y=int(yb), gap=gap, sheet_size=list(a.shape[:2][::-1]), n_tiles_found=len(tl), n_materials=len(names), split=sp, elevations=cmpr,
                                  degraded=bool(reasons), degraded_reasons=reasons, materials=[rows[j] for j in range(len(names))])
    get = lambda s, n: next((m.get("noise16") for m in out["subjects"].get(s, {}).get("materials", []) if m["name"] == n), None)
    sj, lp, inf, sh, cat, cu = get("st_james", "sandstone wall"), get("robarts", "light precast panel"), get("robarts", "textured brown-grey infill"), get("robarts", "concrete ribbed shaft"), get("cathedral", "tan limestone"), get("st_james", "copper roof")
    allv = [m["noise16"] for d in out["subjects"].values() for m in d.get("materials", []) if "noise16" in m]; med = float(np.median(allv)) if allv else None
    def c(a, b, op): return None if a is None or b is None else bool(op(a, b))
    gt, le = (lambda a, b: a > b), (lambda a, b: a <= b)
    ex = {"T1": (sj, lp, c(sj, lp, gt)), "T2": (sj, inf, c(sj, inf, gt)), "T3": (sj, sh, c(sj, sh, gt)), "T4": (sj, cat, c(sj, cat, gt)), "T5": (cat, lp, c(cat, lp, gt)),
          "T6": (cu, sj, c(cu, sj, lambda a, b: a < b)), "T7": (lp, med, c(lp, med, le))}
    te = {k: v for k, v in ex.items() if v[2] is not None}; n = sum(v[2] for v in te.values())
    out["calibration"] = dict(results={k: dict(a=v[0], b=v[1], ok=v[2]) for k, v in ex.items()}, passed=n, testable=len(te), median_all=med,
                              verdict="PASS" if te and n == len(te) else "PARTIAL" if te and n / len(te) >= 5 / 7 - 1e-9 else "FAIL")
    json.dump(out, open(f"{HERE}/tiles28.json", "w"), indent=1, default=float); render(out, imgs); return out
def tex(bid, face, S):
    from noise28 import tex as t; return t(bid, face, S)
def render(out, imgs):
    f = ImageFont.truetype(FONT, 12); fb = ImageFont.truetype(FONT, 14); os.makedirs(f"{HERE}/renders", exist_ok=True); C = 140; strips = []
    for s, d in out["subjects"].items():
        if "materials" not in d: continue
        sheet = Image.open(f"{RAW}/t28_{s}.png").convert("RGB"); sw = 520; sheet_s = sheet.resize((sw, round(sheet.height * sw / sheet.width)))
        dr0 = ImageDraw.Draw(sheet_s); y = round(d["boundary_y"] * sw / sheet.width); dr0.line([(0, y), (sw, y)], fill=(255, 0, 0), width=1)
        for m in d["materials"]:
            if "box" in m: b = [round(q * sw / sheet.width) for q in m["box"]]; dr0.rectangle(b, outline=(255, 0, 0))
        rows = d["materials"]; H = max(sheet_s.height + 40, 40 + (C + 50) * len(rows)); W = sw + 20 + 4 * (C + 10) + 300
        img = Image.new("RGB", (W, H), (248, 248, 248)); dr = ImageDraw.Draw(img); img.paste(sheet_s, (6, 34))
        dr.text((6, 6), f"{s}: tile sheet (red = cut line / tile crops) | tile | tile high-pass | current block | proposed block    elevations: {'DEGRADED ' + '; '.join(d['degraded_reasons']) if d['degraded'] else 'not degraded'}", fill=(0, 0, 0), font=fb)
        x0 = sw + 20
        for r, m in enumerate(rows):
            y = 34 + (C + 50) * r; dr.text((x0, y), f"{m['name']} [{m['role']}] share {m['share']}", fill=(0, 0, 0), font=fb)
            if m.get("no_tile"): dr.text((x0, y + 20), "no tile found", fill=(160, 0, 0), font=f); continue
            j = rows.index(m); rgb, hp = imgs[(s, j)]
            img.paste(Image.fromarray(rgb).resize((C, C)), (x0, y + 18)); v = np.clip(hp / 0.08, 0, 1) * 255; img.paste(Image.fromarray(v.astype(np.uint8)).convert("RGB").resize((C, C)), (x0 + C + 10, y + 18))
            img.paste(tex(m["cur_base"], m["face"], C), (x0 + 2 * (C + 10), y + 18)); img.paste(tex(m["prop"], m["face"], C), (x0 + 3 * (C + 10), y + 18))
            L = [f"tile noise16 {m['noise16']:.2f} (= target)", f"speckle {m['speckle']:.2f} texel {m['texel']:.2f}", f"light {m['light']:.2f} {'flat-lit' if m['flat_lit'] else 'NOT flat-lit'}", f"tile dE vs listed {m['tile_dE_listed']}",
                 f"cur {m['cur_base']} {m['cur_noise']:.2f} dE {m['cur_dE']}", f"prop {m['prop']} {m['prop_noise']:.2f} dE {m['prop_dE']}", m["prop_why"], ("SWAP" if m["swap"] else "same block") + f" | r28 sheet {m['n28_sheet_total']}"]
            for q, t in enumerate(L): dr.text((x0 + 4 * (C + 10) + 6, y + 18 + q * 15), t, fill=(160, 0, 0) if q == 7 and m["swap"] else (0, 0, 0), font=f)
        img.save(f"{HERE}/renders/tiles_{s}.png"); strips.append((s, d))
    # overview: per building one row of tiles with numbers, + verdict line
    cw = 150; rowsn = len(strips); maxn = max(len(d["materials"]) for _, d in strips) if strips else 1
    ov = Image.new("RGB", (160 + maxn * (cw + 10), 50 + rowsn * (cw + 3 * 75)), (248, 248, 248)); dr = ImageDraw.Draw(ov)
    cal = out["calibration"]; dr.text((6, 6), f"tile sheets: calibration {cal['verdict']} ({cal['passed']}/{cal['testable']})   fal ${out['fal_usd']:.2f}   each column: tile | current block | proposed block", fill=(0, 0, 0), font=fb)
    for r, (s, d) in enumerate(strips):
        y = 34 + r * (cw + 3 * 75 - 0); dr.text((6, y + 4), s, fill=(0, 0, 0), font=fb); dr.text((6, y + 24), "elev: " + ("DEGRADED" if d["degraded"] else "ok"), fill=(160, 0, 0) if d["degraded"] else (0, 110, 0), font=f)
        for j, m in enumerate(d["materials"]):
            x = 160 + j * (cw + 10)
            if m.get("no_tile"): dr.text((x, y), m["name"][:22] + ": no tile", fill=(160, 0, 0), font=f); continue
            rgb, _ = imgs[(s, j)]; ov.paste(Image.fromarray(rgb).resize((cw, cw)), (x, y)); ov.paste(tex(m["cur_base"], m["face"], 70), (x, y + cw + 4)); ov.paste(tex(m["prop"], m["face"], 70), (x + 78, y + cw + 4))
            for q, t in enumerate([m["name"][:24], f"noise16 {m['noise16']:.2f}", f"{m['cur_base'][:13]} {m['cur_noise']:.1f}", f"> {m['prop'][:13]} {m['prop_noise']:.1f}"]):
                dr.text((x, y + cw + 78 + q * 14), t, fill=(160, 0, 0) if q == 3 and m["swap"] else (0, 0, 0), font=f)
    ov.save(f"{HERE}/renders/tiles28_overview.png")
if __name__ == "__main__":
    if sys.argv[1] == "gen":
        for s in sys.argv[2:]: gen(s)
    elif sys.argv[1] == "prompt": print(prompt(sys.argv[2]))
    else: o = report(); print(json.dumps(o["calibration"], default=float)); print({s: (d.get("degraded"), d.get("degraded_reasons"), d.get("n_tiles_found")) for s, d in o["subjects"].items()})
