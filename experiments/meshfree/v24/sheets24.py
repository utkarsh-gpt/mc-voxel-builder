"""round 24 comparison sheets (free). One PNG per large build: rows = (label, run tag, model name), three view angles,
right column = photo and the sheet(s). Pictures with view24 (walls, fences, panes drawn as their real shapes).
    python sheets24.py large <subject> <label:run:model> ...       -> v24/renders/cmp_<subject>.png
    python sheets24.py small <run> ...                                -> v24/renders/cmp_small.png"""
import sys, os, json
from PIL import Image, ImageDraw, ImageFont
import view24
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); OUT = f"{HERE}/renders"; os.makedirs(OUT, exist_ok=True)
SMALL = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]
def font(n):
    for f in ("DejaVuSans.ttf", "arial.ttf"):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()
F, FS = font(22), font(15)
def fit(im, w, h):
    k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
def stats(run, model):
    s = model.split("_", 1)[1]; R = json.load(open(f"{HERE}/runs/{run}/run19.json")); Q = json.load(open(f"{HERE}/runs/{run}/run20.json"))
    r = R.get(f"M18_{s}") or Q.get(f"R20_{s}"); return r["dims"], r["blocks"]
def large(s, rows, T=400, AZ=(35, 125, 215)):
    lw = 250; im = Image.new("RGB", (lw + T * (len(AZ) + 1), 50 + T * max(len(rows), 3)), "white"); d = ImageDraw.Draw(im)
    d.text((10, 10), f"{s}: rows = variants, same three view angles; right column = photo and the sheets used", fill=(20, 20, 90), font=F)
    sheets = []
    for i, (label, run, model) in enumerate(rows):
        y = 50 + i * T; dims, n = stats(run, model); d.text((10, y + 20), label, fill=(0, 0, 0), font=F)
        d.text((10, y + 55), f"{dims[0]}x{dims[1]}x{dims[2]}", fill=(60, 60, 60), font=FS); d.text((10, y + 75), f"{n:,} blocks", fill=(60, 60, 60), font=FS)
        d.text((10, y + 95), f"run {run}", fill=(120, 120, 120), font=FS)
        for j, az in enumerate(AZ): im.paste(fit(view24.render(f"{HERE}/runs/{run}/models/{model}/model.json", az, 22, T), T - 6, T - 6), (lw + j * T, y))
        d.line([(0, y), (im.width, y)], fill=(200, 200, 200)); sm = model.split("_", 1)[1]
        if sm not in sheets: sheets.append(sm)
    x = lw + len(AZ) * T; base = s
    im.paste(fit(Image.open(f"{E}/v19/inputs/{base}_photo.jpg").convert("RGB"), T - 10, T - 20), (x + 5, 55))
    for k, sm in enumerate(sheets[: max(len(rows), 3) - 1]):
        im.paste(fit(Image.open(f"{E}/v19/raw/o5_{sm}.png").convert("RGB"), T - 10, T - 30), (x + 5, 55 + (k + 1) * T)); d.text((x + 8, 50 + (k + 2) * T - 22), f"sheet {sm}", fill=(60, 60, 60), font=FS)
    p = f"{OUT}/cmp_{s}.png"; im.save(p, optimize=True); print(p, im.size, os.path.getsize(p) // 1024, "KB", flush=True)
def small(runs, T=300):
    lw = 230; im = Image.new("RGB", (lw + T * len(SMALL), 50 + T * len(runs)), "white"); d = ImageDraw.Draw(im)
    d.text((10, 10), "small builds: rows = runs, one view (az 35); fox/bus/panda = regression (old lists)", fill=(20, 20, 90), font=F)
    for j, s in enumerate(SMALL): d.text((lw + j * T + 10, 30), s, fill=(0, 0, 0), font=FS)
    for i, run in enumerate(runs):
        y = 50 + i * T; d.text((10, y + 20), run, fill=(0, 0, 0), font=F)
        for j, s in enumerate(SMALL):
            im.paste(fit(view24.render(f"{HERE}/runs/{run}/models/r20_{s}/model.json", 35, 18, T), T - 6, T - 6), (lw + j * T, y + 4))
            d.text((lw + j * T + 6, y + T - 20), f"{stats(run, 'r20_' + s)[1]:,}", fill=(90, 90, 90), font=FS)
    p = f"{OUT}/cmp_small.png"; im.save(p, optimize=True); print(p, im.size, os.path.getsize(p) // 1024, "KB", flush=True)
if __name__ == "__main__":
    a = sys.argv
    if a[1] == "small": small(a[2:])
    else: large(a[2], [tuple(q.split(":")) for q in a[3:]])
