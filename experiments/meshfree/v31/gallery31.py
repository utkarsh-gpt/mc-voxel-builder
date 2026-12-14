"""round 31 final: every test build of the current defaults on one sheet (render only, never used by a build).
usage: python gallery31.py <cycle_tag> <wonders_tag> <out.png>
Tile = model render (azim 35, elev 20), the photo inset top-left where one exists, label: name, W x D x H blocks, block count,
production cost (NB2 sheet $0.08 + the subject's last list call + its kind31 call, from v18/llm_ledger.jsonl)."""
import os, sys, json
from PIL import Image, ImageDraw, ImageFont, ImageOps
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
for p in (f"{MF}/v24", f"{MF}/v25", f"{MF}/v19"): sys.path.insert(0, p)
import view24
C, W, out = sys.argv[1:4]; S = 380; LH = 44; COLS = 6; SHEET = 0.08
cost = {}
for l in open(f"{MF}/v18/llm_ledger.jsonl"):
    r = json.loads(l); cost.setdefault(r["subject"], {})[r.get("tag") or "list"] = r["usd"]
def usd(s): d = cost.get(s, {}); return SHEET + d.get("list", 0) + d.get("kind31", 0)
def photo(s):
    for p in (f"{MF}/wonders/inputs/{s}_photo.jpg",):
        if os.path.exists(p): return Image.open(p)
    try:
        import photo25; return Image.open(photo25.photo_path(s))
    except Exception: return None
items = [(m[4:], f"{MF}/v29/runs/{C}/models/{m}/model.json") for m in sorted(os.listdir(f"{MF}/v29/runs/{C}/models"))]
items += [(m[2:], f"{MF}/v29/runs/{W}/models/{m}/model.json") for m in sorted(os.listdir(f"{MF}/v29/runs/{W}/models"))]
rows = (len(items) + COLS - 1) // COLS; F = ImageFont.load_default(17); G = ImageFont.load_default(24)
img = Image.new("RGB", (COLS * S, 48 + rows * (S + LH)), "white"); dr = ImageDraw.Draw(img); tot = []
for i, (s, mp) in enumerate(items):
    x, y = (i % COLS) * S, 48 + (i // COLS) * (S + LH); m = json.load(open(mp))
    t = view24.render(mp, 35, 20, S).convert("RGB").resize((S, S)); ph = photo(s)
    if ph is not None:
        ph = ImageOps.exif_transpose(ph).convert("RGB"); ph.thumbnail((S // 3, S // 3)); t.paste(ph, (4, 4))
        ImageDraw.Draw(t).rectangle((3, 3, 4 + ph.width, 4 + ph.height), outline=(90, 90, 90))
    img.paste(t, (x, y + LH)); w_, h_, d_ = m["size"]; c = usd(s); tot.append(c)
    dr.text((x + 6, y + 2), s.replace("_", " "), fill=(0, 0, 0), font=F)
    dr.text((x + 6, y + 22), f"{w_}x{d_}x{h_}  {len(m['voxels']):,} blocks  ${c:.3f}", fill=(110, 40, 40), font=F)
dr.text((8, 10), f"All {len(items)} test builds, current defaults ({C} + {W}); cost = sheet $0.08 + list + kind; mean ${sum(tot)/len(tot):.3f}",
        fill=(0, 0, 0), font=G)
img.save(out); print(out, img.size)
