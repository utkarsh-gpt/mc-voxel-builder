"""Cheap structural-hint pass: ONE labelled composite image of the cropped drawings -> compact JSON hints (Haiku or Sonnet via claude CLI).
Also estimates the direct-API production cost from the image size and prompt length."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, re, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, f"{MFROOT}/v2")
import lib
V3 = f"{MFROOT}/v3"
PRICE = {"haiku": (0.10, 0.50), "sonnet": (2.00, 10.00)}   # USD / Mtok, Haiku 5.5 / Sonnet 5.5 (Anthropic list, Dec 2026)

AXIS = {"front": "image left = x 0 (object's left), image right = x 1", "back": "image left = x 1 (object's right), image right = x 0",
        "right": "image left = z 1 (FRONT), image right = z 0 (back)", "left": "image left = z 0 (back), image right = z 1 (FRONT)",
        "top": "seen from above; image bottom is probably the front"}

def composite(subj, V):
    """each view cropped to its silhouette box (so 0..1 spans the object), quarter ticks, labelled; <= 1200 px wide"""
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    tiles = []
    for v, d in V.items():
        im = Image.fromarray(d["rgb"]); s = 380 / max(im.size); im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
        t = Image.new("RGB", (420, 470), "white"); t.paste(im, (20, 50)); dr = ImageDraw.Draw(t)
        dr.rectangle([19, 49, 20 + im.width, 50 + im.height], outline=(200, 0, 0))
        for q in (0.25, 0.5, 0.75):
            x = 20 + int(q * im.width); y = 50 + int((1 - q) * im.height)
            dr.line([x, 50 + im.height, x, 58 + im.height], fill=(200, 0, 0)); dr.line([12, y, 19, y], fill=(200, 0, 0))
        dr.text((6, 4), f"{v.upper()} view", fill="black", font=font); dr.text((6, 24), AXIS[v], fill=(90, 90, 90), font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11))
        tiles.append(t)
    cols = 2; rows = math.ceil(len(tiles) / cols)
    out = Image.new("RGB", (cols * 420, rows * 470), "white")
    for i, t in enumerate(tiles): out.paste(t, ((i % cols) * 420, (i // cols) * 470))
    p = f"{V3}/cache/{subj}_composite.png"; out.save(p); return p

PROMPT = """The image at {img} shows orthographic drawings of ONE object ({views}). Each red box is cropped exactly to the object, so
inside it 0..1 spans the object's bounding box. Coordinates: x = left->right as seen from the FRONT, y = 0 bottom -> 1 top,
z = 0 back -> 1 front. Each panel's caption says which way its horizontal axis runs. The voxel model is {W} x {H} x {D} blocks (x,y,z).
A silhouette-carving program builds the model from these outlines. It CANNOT see: hollows/courtyards/arches/gaps between legs,
thin parts that may be lost (spires, poles, tails, ears, chimneys, handles, bamboo), and drawings that are angled/perspective
instead of flat orthographic. Give it a few hints. Reply with ONLY compact JSON (no prose), at most 16 items in total across lists:
{{"type":"animal|building|vehicle|object",
 "unreliable_views":[view names that are angled, perspective or clearly inconsistent with the others],
 "symmetric_x":true|false,            (mirror symmetric left/right as seen from the front)
 "slices":[{{"y":[y0,y1],"shape":"round|square"}}],   (horizontal cross-section shape per height band)
 "subtract":[{{"what":"courtyard|arch|gap|hollow","box":[x0,y0,z0,x1,y1,z1]}}],   (empty space inside the outline)
 "thin":[{{"what":"name","shape":"cone|cylinder|box","box":[x0,y0,z0,x1,y1,z1]}}],   (thin parts to keep/add; cone apex at y1)
 "upper":{{"above_y":y,"parts":[{{"what":"tower|spire|head|...","shape":"round|square","xz":[x0,z0,x1,z1]}}]}}}}
   (only if, above some height, the object splits into separate towers/turrets/spires: list EVERY separate part above that
    height with its footprint; combine front and side views to place them. Omit "upper" otherwise.)
All box numbers are 0..1 fractions of the bounding box. Checklist before answering:
- unreliable_views: a view is unreliable only if you can see the TOP surface of walls/roofs or two sides at once
  (a 3/4 or perspective render). Flat views of different sides look different; that is normal, not unreliable.
- subtract: walls/towers enclosing an open yard (castles, forts) -> one "courtyard" box inside the walls, from just above
  the ground up to the top; open space between legs, between arms and body, under vehicles, through arches or gateways.
- thin: spires, chimneys, poles, tails, ears, horns, handles, held objects.
- slices: animals round; buildings and vehicles square.
Be conservative: only hints you are confident about."""

def ask(subj, V, W, H, D, model="haiku"):
    cp = f"{V3}/cache/hints_{model}_{subj}.json"
    if os.path.exists(cp): return json.load(open(cp))
    img = composite(subj, V)
    prompt = PROMPT.format(img=f"(read it with the Read tool at {img})", views=", ".join(V), W=W, H=H, D=D)
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", prompt, "--allowedTools", "Read", "--add-dir", os.path.dirname(img)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd="/tmp")
    env = json.loads(r.stdout); txt = env.get("result", "") or ""
    m = re.search(r"\{.*\}", txt, re.S); hints = json.loads(m.group(0)) if m else {}
    usage = env.get("usage", {}); out_tok = int(usage.get("output_tokens") or 0)
    # production estimate: direct Messages API, the composite attached as one image, this prompt, the same output
    w, h = Image.open(img).size; s = min(1.0, 1568 / max(w, h), math.sqrt(1.15e6 / (w * h)))
    img_tok = math.ceil((w * s) * (h * s) / 750); txt_tok = math.ceil(len(prompt) / 3.5) + 20
    pin, pout = PRICE[model]
    prod = (img_tok + txt_tok) * pin / 1e6 + out_tok * pout / 1e6
    out = {"hints": hints, "raw": txt[:4000], "cli_usd": float(env.get("total_cost_usd") or 0), "cli_usage": usage,
           "model_usage": env.get("modelUsage"), "prod_est": {"image_tokens": img_tok, "text_tokens": txt_tok, "output_tokens": out_tok,
           "usd": round(prod, 5), "image_px": [w, h]}, "dims": [W, H, D], "model": model}
    json.dump(out, open(cp, "w"), indent=1); return out
