"""round 28c pictures (not committed): renders/tilebuild_<s>.png (photo | P_calm_two default | TILE | TILECOL at the photo camera, and a
second 3/4 view from behind), renders/tilecol_swatch_<s>.png (per material: tile crop | tile dominant colour | TILE ramp | TILECOL ramp),
renders/tilebuild_overview.png, and the per-material block counts -> v28/runs/tilebuild_stats.json.   python render28.py"""
import os, sys, json, collections
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for v in ("v28", "v27", "v26", "v25", "v24", "v19"): sys.path.insert(0, f"{E}/{v}")
import view24, render26
from render26 import fit_h, row, col
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15); FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
SUBJ = ["st_james", "robarts", "cathedral"]
def mp(v, s): return f"{E}/v27/runs/P_calm_two/models/m18_{s}/model.json" if v == "P_calm_two" else f"{HERE}/runs/{v}/models/m18_{s}/model.json"
def lab(im, t, sub=""):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, im.width, 40 if sub else 22), fill="white"); d.text((4, 2), t, fill="black", font=FB)
    if sub: d.text((4, 22), sub, fill=(60, 60, 60), font=F)
    return im
def counts(p):
    d = json.load(open(p)); P = d["palette"]; c = collections.Counter(P[v["b"]]["id"] if isinstance(P, dict) else v["b"] for v in d["voxels"]); return d["size"], len(d["voxels"]), c
def main():
    import c27, tiles28, tilecolor28
    stats = {}; over = []; td = tilecolor28.tile_data()
    for s in SUBJ:
        az, el = render26.cam(s); ph = Image.open(f"{E}/v19/inputs/{s}_photo.jpg").convert("RGB"); r1 = [lab(fit_h(ph, 420), f"{s} photo")]; r2 = [lab(fit_h(Image.new("RGB", (10, 10), "white"), 420), "")]
        stats[s] = {}
        for v in ("P_calm_two", "TILE", "TILECOL"):
            p = mp(v, s); size, n, c = counts(p); stats[s][v] = dict(size=size, blocks=n, kinds=len(c), top=c.most_common(12))
            nm = {"P_calm_two": "current default (P_calm_two)", "TILE": "TILE_SHEET", "TILECOL": "TILE_SHEET+TILECOL"}[v]
            r1.append(lab(fit_h(view24.render(p, az, el, 620), 420), nm, f"{size[0]}x{size[1]}x{size[2]}  {n} blocks  {len(c)} kinds"))
            r2.append(lab(fit_h(view24.render(p, (az + 160) % 360, 20, 620), 420), nm + " (from behind)"))
        im = col([row(r1), row(r2)]); im.save(f"{HERE}/renders/tilebuild_{s}.png"); over.append(row(r1)); print("tilebuild", s, flush=True)
        # swatch strip
        plans = {v: json.load(open(f"{HERE}/runs/{v}/plans/pal_{s}.json")) for v in ("TILE", "TILECOL")}
        names = tiles28.materials(s); a, yb, _ = tiles28.cut(s); tl = tiles28.tiles(a, yb, len(names)); S = 64
        W = 1500; img = Image.new("RGB", (W, 40 + 120 * len(names)), (248, 248, 248)); d = ImageDraw.Draw(img); d.text((6, 8), f"{s}: tile | tile dominant colour | TILE_SHEET (default palette) ramp | TILE_SHEET+TILECOL ramp (anchor *, named kept +)", fill=(0, 0, 0), font=FB)
        for j, nm in enumerate(names):
            y = 40 + 120 * j; d.text((6, y), nm, fill=(0, 0, 0), font=F)
            if j < len(tl): img.paste(Image.fromarray(tl[j]["rgb"]).resize((90, 90)), (6, y + 20))
            t = td[s].get(nm)
            if t: img.paste(Image.new("RGB", (90, 90), t["dom_hex"]), (104, y + 20)); d.text((104, y + 20 + 92 - 18), t["dom_hex"], fill=(255, 255, 255), font=F)
            for k, v in enumerate(("TILE", "TILECOL")):
                g = next((g for g in plans[v]["groups"] if j in g["member_idx"]), None); x = 220 + k * 640
                if not g: continue
                lst = g["ramp"] + ([g["salt"]] if g.get("salt") else [])
                for q, b in enumerate(lst):
                    img.paste(tiles_tex(b, g["face"], S), (x + q * (S + 60), y + 20)); tag = ("*" if b == g.get("anchor", None) else "") + ("+" if b == g.get("named_orig") and v == "TILECOL" else "") + ("salt " if b == g.get("salt") else "")
                    o = np.array(c27.t27()[c27.base_of(b)]["ok_" + g["face"]]); dE = 100 * float(np.linalg.norm(o - np.array(t["dom_ok"]))) if t else float("nan")
                    d.text((x + q * (S + 60), y + 20 + S + 2), f"{tag}{b}"[:17], fill=(0, 0, 0), font=F); d.text((x + q * (S + 60), y + 20 + S + 18), f"dE {dE:.1f}", fill=(90, 90, 90), font=F)
        img.save(f"{HERE}/renders/tilecol_swatch_{s}.png"); print("swatch", s, flush=True)
    col(over).save(f"{HERE}/renders/tilebuild_overview.png"); json.dump(stats, open(f"{HERE}/runs/tilebuild_stats.json", "w"), indent=1); print("overview", flush=True)
def tiles_tex(b, face, S):
    from noise28 import tex; return tex(b, face, S)
if __name__ == "__main__": main()
