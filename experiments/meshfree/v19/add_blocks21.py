"""round 21: blocks the spire and window steps need that data/blocks.json left out: iron bars, copper bars (four oxidation
states) and the full glass blocks (clear + 16 stained). Only colour statistics are written; the textures are read from a
local Minecraft asset folder (MC_BLOCKS, never committed). Re-runnable.
  bars   shape "bars", colour = mean of the texture's opaque pixels (a bar is seen against the sky, not a dark room)
  glass  shape "full_block", family "glass", colour = texture over a dark interior (#1a1a1a) like the panes. The colour
         stage never picks them (lib.BAN has "glass"); only a window places them.
    python add_blocks21.py"""
import json, os, copy
import numpy as np
from PIL import Image
from skimage import color as skc
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
MC = os.environ["MC_BLOCKS"]   # a LOCAL folder with the extracted Minecraft assets (never committed); TEX = f"{MC}/assets/assets/minecraft/textures/block"
D = json.load(open(f"{E}/data/blocks.json")); by = {b["id"]: b for b in D["blocks"]}; pane = by["glass_pane"]
def stats(name, backdrop):
    im = np.asarray(Image.open(f"{TEX}/{name}.png").convert("RGBA")).astype(float); im = im[:im.shape[1]]; a = im[..., 3] / 255
    if backdrop is None: rgb = im[..., :3][a > 0.5]
    else: rgb = (im[..., :3] * a[..., None] + np.array(backdrop) * (1 - a[..., None])).reshape(-1, 3)
    lab = skc.rgb2lab(rgb[None] / 255)[0]; s = rgb.mean(0).round().astype(int); m = skc.rgb2lab(rgb.mean(0)[None, None] / 255)[0, 0]
    return {"srgb": s.tolist(), "hex": "#%02X%02X%02X" % tuple(s), "lab": [round(float(v), 3) for v in m], "l_stddev": round(float(lab[:, 0].std()), 3),
            "alpha_coverage": round(float((a > 0.5).mean()), 3)}
def entry(bid, shape, family, tex, backdrop, extra):
    f = stats(tex, backdrop); b = copy.deepcopy(pane); b.pop("pane", None)
    b.update(id=bid, display_name=bid.replace("_", " ").title(), shape=shape, family=family, subfamily=None, model=f"minecraft:block/{bid}",
             textures={k: [f"minecraft:block/{tex}"] for k in ("top", "side", "bottom")}, overall=dict(f, brightness_L=f["lab"][0]),
             faces={k: dict(f) for k in ("top", "side", "bottom")}); b.update(extra); return b
new = []
for bid, fam in (("iron_bars", "metal"), ("copper_bars", "copper"), ("exposed_copper_bars", "copper"), ("weathered_copper_bars", "copper"), ("oxidized_copper_bars", "copper")):
    b = entry(bid, "bars", fam, bid, None, dict(partially_transparent=True, has_cutout=True, has_translucency=False))
    for f in list(b["faces"].values()) + [b["overall"]]: f["alpha_coverage"] = 1.0        # drawn as a thin solid post in the metal's colour
    b["bars"] = {"note": "colour = mean of the opaque texture pixels; drawn as a centre post"}; new.append(b)
for p in [x for x in D["blocks"] if x["shape"] == "pane"]:
    bid = p["id"][:-5]
    b = entry(bid, "full_block", "glass", bid, (26, 26, 26), dict(partially_transparent=True, has_cutout=True, has_translucency=bid != "glass", dye_color=p.get("dye_color")))
    b["glass"] = {"backdrop": "#1a1a1a", "note": "colour = texture over a dark interior; placed by windows only"}; new.append(b)
keep = [b for b in D["blocks"] if b["id"] not in {n["id"] for n in new}]; D["blocks"] = keep + new
json.dump(D, open(f"{E}/data/blocks.json", "w"), indent=1)
print("blocks", len(D["blocks"]), "added/updated", len(new))
for n in new: print("  ", n["id"], n["shape"], n["overall"]["hex"], n["overall"]["lab"], n["overall"]["alpha_coverage"])
