#!/usr/bin/env python3
"""round 20: VALIDATION of a finished model against its input (free, deterministic).

    python valid19.py <subjects>      -> v19/renders/valid_<subject>.png, v19/valid19.json

The finished model.json is looked at straight on from every side a drawing shows, and from above, and compared with that
drawing at block resolution. Checks (thresholds fixed before looking at a build):
  outline   IoU of the model's outline and the drawing's, per view                                   pass >= OUTLINE_MIN
  colour    share of the cells both show whose block colour is within COLOUR_DE of the drawn colour   pass >= COLOUR_MIN
  detail    how well the model's light and dark follow the drawing's (Pearson r of L* over the cells both     pass >= DETAIL_MIN
            show), per view. A model in one flat colour passes "colour" on a drawing of one material and fails here.
  features  listed features that are on the model (landed or kept), of those the drawing shows        pass >= FEATURE_MIN
            in a colour of their own (the ones it draws as a shade of their surround are left out)
  relief    listed "recessed" features that are cut into the wall, listed "proud" ones that stand     pass >= RELIEF_MIN
            out of it (of the features that are on the model)
  sheet     cells two drawings both see (corners, round parts): share the two draw in different       pass <= SHEET_MAX
            colours (dE > SHEET_DE), per pair of views. A high share = the sheet contradicts itself.
Nothing here changes a build. The Sonnet look at the photo is separate (look19.py)."""
import sys, os, json, numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage import color as skc
from skimage.transform import resize
import depth19
OUTLINE_MIN = 0.90; COLOUR_DE = 20.0; COLOUR_MIN = 0.70; DETAIL_MIN = 0.50; FEATURE_MIN = 0.85; RELIEF_MIN = 0.80; SHEET_DE = 25.0; SHEET_MAX = 0.35; SHEET_CELLS = 40
ELEV = ("front", "right", "back", "left"); KPX = 4

def _rgb(hx): return [int(hx[i:i + 2], 16) for i in (1, 3, 5)]
def load_model(path):
    """-> G [x, y, z] palette index (-1 empty), side Lab per index, top Lab per index, block ids"""
    d = json.load(open(path)); G = np.full(d["size"], -1, int); keys = list(d["palette"]); ix = {k: i for i, k in enumerate(keys)}
    for v in d["voxels"]: G[v["x"], v["y"], v["z"]] = ix[v["b"]]
    def face(k, f):                                              # mean colour of the face; cut-out cells (None) are skipped, glass reads as its dark backdrop
        import relief19
        gid = d["palette"][k]["id"]; gid = gid if gid in relief19.PANES else gid + "_pane"                    # round 21: full glass blocks read like their panes
        if gid in relief19.PANES: px = [_rgb(relief19.PANES[gid])]      # glass: the colour the glass reads as, not the renderer's dark backdrop
        else: px = [_rgb(h) for h in d["palette"][k]["bake"][f] if h] or [[26, 26, 26]]
        return skc.rgb2lab(np.mean(px, 0)[None, None] / 255)[0, 0]
    return G, np.array([face(k, "side") for k in keys]), np.array([face(k, "top") for k in keys]), [d["palette"][k]["id"] for k in keys]

def drawing(v, V, flips, shape):
    """the drawing as the build reads it, at block resolution -> (covered share >= .5, mean Lab of the object pixels, rgb picture)"""
    q = V[v]; m = q["mask"].astype(float); a = q["rgb"][..., :3].astype(float)
    if v == "top":
        o = (flips or {}).get("top_orient", 0); f = lambda t: (t, t[::-1], t[:, ::-1], t[::-1, ::-1])[o]; m, a = f(m), f(a)
    elif (flips or {}).get(f"{v}_flipped"): m, a = m[:, ::-1], a[:, ::-1]
    cov = resize(m, shape, order=1, anti_aliasing=True); k = KPX; h, w = shape                 # colour: the MEDIAN of the cell's object pixels (a drawn outline is not the wall's colour)
    g = resize(a, (h * k, w * k, 3), order=1, anti_aliasing=False).reshape(h, k, w, k, 3).transpose(0, 2, 1, 3, 4).reshape(h, w, k * k, 3)
    gm = (resize(m, (h * k, w * k), order=0) > 0.5).reshape(h, k, w, k).transpose(0, 2, 1, 3).reshape(h, w, k * k)
    col = np.ma.median(np.ma.array(g, mask=np.repeat(~gm[..., None], 3, 3)), axis=2).filled(255.0)
    pic = np.where(m[..., None] > 0.5, a, 255).astype(np.uint8)
    return cov >= 0.5, skc.rgb2lab(np.clip(col, 0, 255) / 255), pic

def model_view(G, v):
    """the model seen straight on -> (hit, palette index, depth behind the front-most cell of the view, ray-layout index of the hit)"""
    A = G.transpose(2, 0, 1) if v == "top" else depth19.to_ray(G, v)          # top: [z, x, y], viewer above
    f, hit = depth19.first_hit(A >= 0); idx = np.take_along_axis(A, np.clip(f, 0, None)[..., None], 2)[..., 0]
    return hit, np.where(hit, idx, -1), np.where(hit, (f.max() if hit.any() else 0) - f, 0), f

def check(name, model_path, V, flips, feats=None, listed=None, out_png=None):
    G, side, top, ids = load_model(model_path); W, H, D = G.shape; rep = {"dims": [W, H, D], "views": {}, "pairs": {}}; rows = []; seen = {}
    for v in [q for q in ELEV + ("top",) if q in V]:
        hit, bi, dep, f = model_view(G, v); dm, dl, pic = drawing(v, V, flips, hit.shape); both = hit & dm
        bl = (top if v == "top" else side)[np.clip(bi, 0, None)]; de = np.linalg.norm(bl - dl, axis=2)
        r = {"outline_iou": round(float(both.sum() / max((hit | dm).sum(), 1)), 3), "colour_ok": round(float((de[both] <= COLOUR_DE).mean()) if both.any() else 0.0, 3),
             "colour_dE_median": round(float(np.median(de[both])) if both.any() else 0.0, 1), "detail_r": round(float(np.corrcoef(bl[both][:, 0], dl[both][:, 0])[0, 1]) if both.sum() > 30 and bl[both][:, 0].std() > 1e-6 and dl[both][:, 0].std() > 1e-6 else 0.0, 3), "model_only": int((hit & ~dm).sum()), "drawing_only": int((dm & ~hit).sum()), "cells": int(both.sum())}
        rep["views"][v] = r
        if v != "top":                                               # which world cell each drawing pixel lands on, and the colour drawn there
            S = np.zeros(hit.shape + (G.shape[{"front": 2, "back": 2, "right": 0, "left": 0}[v]],), bool); yy, cc = np.nonzero(both); S[yy, cc, f[yy, cc]] = True
            L = np.zeros(S.shape + (3,)); L[yy, cc, f[yy, cc]] = dl[yy, cc]; seen[v] = (depth19.to_world(S, v), np.stack([depth19.to_world(L[..., c], v) for c in range(3)], -1))
        mrgb = (skc.lab2rgb(bl) * 255).astype(np.uint8); shade = 1 - 0.5 * np.clip(dep / max(1.0, 0.25 * dep.max()), 0, 1) if v != "top" else np.ones(hit.shape)
        mrgb = (mrgb * shade[..., None]).astype(np.uint8); mrgb[~hit] = 255
        diff = np.full(hit.shape + (3,), 255, np.uint8); diff[both] = [205, 205, 205]; diff[both & (de > COLOUR_DE)] = [225, 60, 50]; diff[dm & ~hit] = [50, 90, 220]; diff[hit & ~dm] = [240, 160, 30]
        rows.append((v, r, pic, mrgb, diff))
    for i, a in enumerate(ELEV):
        for b in ELEV[i + 1:]:
            if a not in seen or b not in seen: continue
            m = seen[a][0] & seen[b][0]; n = int(m.sum())
            if n: rep["pairs"][f"{a}+{b}"] = {"cells": n, "differ": round(float((np.linalg.norm(seen[a][1][m] - seen[b][1][m], axis=1) > SHEET_DE).mean()), 3)}
    fr = feats or []; rel = {}
    for f in listed or []: rel.setdefault((f["name"], f["panel"], f["kind"]), f["relief"])
    drawn = [x for x in fr if x["status"] != "flat" and x["status"] != "mass"]; on = [x for x in drawn if x["status"] in ("landed", "kept")]
    want = lambda x: rel.get((x["name"], x["panel"], x["kind"]), "flush")
    rc = [x for x in on if want(x) == "recessed"]; pr = [x for x in on if want(x) == "proud"]
    rep["features"] = {"placements": len(fr), "drawn": len(drawn), "on_model": len(on), "flat_in_drawing": sum(1 for x in fr if x["status"] == "flat"), "missed": sum(1 for x in fr if x["status"] == "missed"),
                       "recessed_listed": len(rc), "recessed_built": sum(1 for x in rc if x.get("recessed", 0) > 0), "proud_listed": len(pr), "proud_built": sum(1 for x in pr if x.get("proud", 0) > 0)}
    F = rep["features"]; vs = rep["views"]; nrel = F["recessed_listed"] + F["proud_listed"]
    worst = max(([k, q["differ"]] for k, q in rep["pairs"].items() if q["cells"] >= SHEET_CELLS), key=lambda q: q[1], default=[None, 0.0])
    rep["checks"] = {"outline": {"value": min(q["outline_iou"] for q in vs.values()), "pass": all(q["outline_iou"] >= OUTLINE_MIN for q in vs.values())},
                     "colour": {"value": min(q["colour_ok"] for q in vs.values()), "pass": all(q["colour_ok"] >= COLOUR_MIN for q in vs.values())},
                     "detail": {"value": min(q["detail_r"] for q in vs.values()), "pass": all(q["detail_r"] >= DETAIL_MIN for q in vs.values())},
                     "features": {"value": round(F["on_model"] / max(F["drawn"], 1), 3), "pass": F["on_model"] >= FEATURE_MIN * F["drawn"]},
                     "relief": {"value": round((F["recessed_built"] + F["proud_built"]) / max(nrel, 1), 3), "pass": nrel == 0 or F["recessed_built"] + F["proud_built"] >= RELIEF_MIN * nrel},
                     "sheet": {"value": worst[1], "pair": worst[0], "pass": worst[1] <= SHEET_MAX}}
    if out_png: picture(name, rep, rows, out_png)
    return rep

TRUST = {"front": 3, "right": 2, "left": 2, "back": 1}       # the photo shows the front, usually one side, never the back: the least shown panel is the invented one
def sheet_check(V, lib, h15, a0, rho, foot=100):
    """BEFORE building: the plain outline hull of the sheet at `foot` blocks, and on it the cells two elevations both see.
    -> dict(pairs, fail, redraw (panel or None), keep, why). Of the two drawings that disagree, the one the photo shows least
    is redrawn (the plan's colours cannot decide: a roof is not the colour of the wall under it; tried, it picked wrongly)."""
    old = dict(h15.FOOT), dict(h15.ANCH); h15.FOOT["building"] = foot; h15.ANCH.update(a0=a0, rho=rho)       # the aspect the panel selection settled on
    try: W, H, D = lib.block_dims(V, False)
    finally: h15.FOOT.clear(); h15.FOOT.update(old[0]); h15.ANCH.clear(); h15.ANCH.update(old[1])
    M, flips = lib.view_masks(V, W, H, D, 1); occ = lib.hull(M, W, H, D, 1)[0]; G = np.where(occ, 0, -1); seen = {}; rep = {"dims": [int(W), int(H), int(D)], "pairs": {}, "fail": False, "redraw": None}
    for v in [q for q in ELEV if q in V]:
        hit, bi, dep, f = model_view(G, v); dm, dl, _ = drawing(v, V, flips, hit.shape); both = hit & dm
        S = np.zeros(hit.shape + (G.shape[{"front": 2, "back": 2, "right": 0, "left": 0}[v]],), bool); yy, cc = np.nonzero(both); S[yy, cc, f[yy, cc]] = True
        L = np.zeros(S.shape + (3,)); L[yy, cc, f[yy, cc]] = dl[yy, cc]; seen[v] = (depth19.to_world(S, v), np.stack([depth19.to_world(L[..., c], v) for c in range(3)], -1))
    worst = None
    for i, a in enumerate(ELEV):
        for b in ELEV[i + 1:]:
            if a not in seen or b not in seen: continue
            m = seen[a][0] & seen[b][0]; n = int(m.sum())
            if not n: continue
            X, Y, Z = np.nonzero(m); la, lb = seen[a][1][m], seen[b][1][m]; dif = np.linalg.norm(la - lb, axis=1) > SHEET_DE; q = {"cells": n, "differ": round(float(dif.mean()), 3)}
            rep["pairs"][f"{a}+{b}"] = q
            if n >= SHEET_CELLS * (foot / 120) ** 2 and q["differ"] > SHEET_MAX and (worst is None or q["differ"] > worst[2]["differ"]): worst = (a, b, q)
    if worst:
        a, b, q = worst; rep["fail"] = True; rep["redraw"] = min((a, b), key=lambda v: TRUST[v]); rep["keep"] = b if rep["redraw"] == a else a
        rep["why"] = f"the {a} and {b} drawings draw different materials on {100 * q['differ']:.0f}% of the {q['cells']} cells both see; the photo shows the {rep['redraw']} least"
        rep["pair"] = f"{a}+{b}"; rep["differ"] = q["differ"]
    return rep

def _font(n):
    for f in ("arial.ttf", "DejaVuSans.ttf"):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()
def picture(name, rep, rows, path):
    F, FS = _font(17), _font(13); z = max(2, int(round(300 / max(rep["dims"])))); gap = 14; hd = 172
    ims = [[Image.fromarray(a).resize((a.shape[1] * z, a.shape[0] * z), Image.NEAREST) if i else Image.fromarray(a).resize((mr.shape[1] * z, mr.shape[0] * z), Image.LANCZOS)
            for i, a in enumerate((pic, mr, df))] for _, _, pic, mr, df in rows]
    W_ = max(sum(q.width + gap for q in r) for r in ims) + gap; H_ = hd + sum(r[0].height + 26 + gap for r in ims); im = Image.new("RGB", (max(W_, 900), H_), "white"); d = ImageDraw.Draw(im)
    c = rep["checks"]; ok = lambda q: "PASS" if q["pass"] else "FAIL"; col = lambda q: (20, 120, 40) if q["pass"] else (200, 30, 30); Ft = rep["features"]
    d.text((gap, 8), f"{name}: model against its drawings  {rep['dims']} blocks", fill=(20, 20, 90), font=F); y = 36
    for k, t in (("outline", f"outline: worst view IoU {c['outline']['value']:.2f} (need {OUTLINE_MIN})"), ("colour", f"colour: worst view {100 * c['colour']['value']:.0f}% of cells within dE {COLOUR_DE:.0f} (need {100 * COLOUR_MIN:.0f}%)"),
                 ("detail", f"detail: worst view r {c['detail']['value']:.2f} between drawn and built light/dark (need {DETAIL_MIN})"),
                 ("features", f"features: {Ft['on_model']} of {Ft['drawn']} drawn features are on the model ({Ft['flat_in_drawing']} more are only a shade in the drawing)"),
                 ("relief", f"relief: {Ft['recessed_built']} of {Ft['recessed_listed']} recessed features cut in, {Ft['proud_built']} of {Ft['proud_listed']} proud features standing out"),
                 ("sheet", f"sheet: drawings disagree on {100 * c['sheet']['value']:.0f}% of the cells two of them see" + (f" ({c['sheet']['pair']})" if c["sheet"]["pair"] else "") + f" (allowed {100 * SHEET_MAX:.0f}%)")):
        d.text((gap, y), ok(c[k]), fill=col(c[k]), font=F); d.text((gap + 60, y + 2), t, fill=(40, 40, 40), font=FS); y += 21
    y = hd
    for (v, r, _, _, _), tr in zip(rows, ims):
        d.text((gap, y), f"{v}: outline {r['outline_iou']:.2f}   colour {100 * r['colour_ok']:.0f}% (median dE {r['colour_dE_median']})   detail r {r['detail_r']:.2f}   drawing | model (darker = further back) | grey ok, red colour off, blue missing, orange extra", fill=(60, 60, 60), font=FS)
        x = gap
        for q in tr: im.paste(q, (x, y + 20)); x += q.width + gap
        y += tr[0].height + 26 + gap
    im.save(path)

def run(subs):
    import new19
    mass18, feat17, h16, H14 = new19._build_env(subs); lib = mass18.lib; R = json.load(open(f"{new19.HERE}/run19.json")); op = f"{new19.HERE}/valid19.json"; out = json.load(open(op)) if os.path.exists(op) else {}
    for s in subs:
        r = R[f"M18_{s}"]; views, a0, rho, sel = H14.select(s); tp = f"{new19.HERE}/views/o5_{s}/top.png"; vw = dict(views, top=tp) if os.path.exists(tp) and r.get("top_used", True) else views
        V = {v: lib.load_view(p) for v, p in vw.items()}; W, H, D = r["dims"]; M, flips = lib.view_masks(V, W, H, D, 3); od = os.path.dirname(f"{new19.E}/{r['model']}")
        lst = new19.the_list(mass18, s, views)
        rep = check(s, f"{od}/model.json", V, flips, json.load(open(f"{od}/features.json")), (lst or {}).get("features"), f"{new19.HERE}/renders/valid_{s}.png")
        out[s] = rep; json.dump(out, open(op, "w"), indent=1)
        print(s, {k: (q["value"], "PASS" if q["pass"] else "FAIL") for k, q in rep["checks"].items()}, flush=True)
        print("   views", {v: (q["outline_iou"], q["colour_ok"], q["detail_r"]) for v, q in rep["views"].items()}, "pairs", rep["pairs"], flush=True); print("   features", rep["features"], flush=True)
def run_old(subs, runs="v18/run18.json", key="M18_sonnet_{s}", materials=False):
    """the eight subjects of rounds 11-18 (default: the round-18b models of v18/run18.json, M18 with the sonnet list)"""
    import new19
    mass18, feat17, h16, H14 = new19._build_env([]); lib = mass18.lib; R = json.load(open(f"{new19.E}/{runs}")); op = f"{new19.HERE}/valid19.json"; out = json.load(open(op)) if os.path.exists(op) else {}
    for s in subs:
        r = R[key.format(s=s)]; views, a0, rho, sel = H14.select(s); V = {v: lib.load_view(p) for v, p in views.items()}; W, H, D = r["dims"]; M, flips = lib.view_masks(V, W, H, D, 3)
        od = os.path.dirname(f"{new19.E}/{r['model']}"); lst = mass18.ask(s, views, "sonnet", "low", materials=materials)
        rep = check(s, f"{od}/model.json", V, flips, json.load(open(f"{od}/features.json")), (lst or {}).get("features"), f"{new19.HERE}/renders/valid_{s}.png"); out[s if not materials else s + "_r20"] = rep; json.dump(out, open(op, "w"), indent=1)
        print(s, {k: (q["value"], "PASS" if q["pass"] else "FAIL") for k, q in rep["checks"].items()}, flush=True)
        print("   views", {v: (q["outline_iou"], q["colour_ok"], q["detail_r"]) for v, q in rep["views"].items()}, "pairs", rep["pairs"], flush=True); print("   features", rep["features"], flush=True)
def run_sheet(subs):
    import new19
    mass18, feat17, h16, H14 = new19._build_env(subs); lib = mass18.lib
    for s in subs:
        views, a0, rho, sel = H14.select(s); tp = f"{new19.HERE}/views/o5_{s}/top.png"; vw = dict(views, top=tp) if os.path.exists(tp) else views
        V = {v: lib.load_view(p) for v, p in vw.items()}; r = sheet_check(V, lib, mass18.h15, a0, rho); print(s, json.dumps(r), flush=True)
if __name__ == "__main__":
    if sys.argv[1:2] == ["r20"]: run_old(sys.argv[2:] or ["castle", "tavern"], "v19/run20.json", "R20_{s}", True)
    elif sys.argv[1:2] == ["old"]: run_old(sys.argv[2:] or ["castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"])
    elif sys.argv[1:2] == ["sheet"]: run_sheet(sys.argv[2:] or ["robarts", "university_college", "mississauga_ss"])
    else: run(sys.argv[1:] or ["robarts", "university_college", "mississauga_ss"])
