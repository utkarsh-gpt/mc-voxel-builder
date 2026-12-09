"""round 23 comparison sheets (free): for each large build one PNG with rows baseline / A / B / A+B (same three view
angles) and the photo + sheet; one overview of the small builds (rows baseline / A / B / A+B, one view).
    python sheets23.py [variants...]      -> v23/renders/cmp_<subject>.png, v23/renders/cmp_small.png"""
import sys, os, json
from PIL import Image, ImageDraw, ImageFont
import view23
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); OUT = f"{HERE}/renders"; os.makedirs(OUT, exist_ok=True)
VARS = sys.argv[1:] or ["base", "A", "B", "AB"]; NAME = {"base": "baseline (r22)", "A": "A: roofs + top plan", "B": "B: colour", "AB": "A+B"}
LARGE = ["st_james", "university_college", "robarts", "mississauga_ss"]
SMALL = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]
def font(n):
    for f in ("DejaVuSans.ttf", "arial.ttf"):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()
F, FS = font(22), font(15)
def fit(im, w, h):
    k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
def stats(v, s):
    r = json.load(open(f"{HERE}/runs/{v}/run19.json"))[f"M18_{s}"] if s in LARGE else json.load(open(f"{HERE}/runs/{v}/run20.json"))[f"R20_{s}"]
    return r["dims"], r["blocks"]
def large(s, T=420, AZ=(35, 125, 215)):
    lw = 230; im = Image.new("RGB", (lw + T * (len(AZ) + 1), 50 + T * len(VARS)), "white"); d = ImageDraw.Draw(im)
    d.text((10, 10), f"{s}: rows = variants, same three view angles; right column = photo (top) and the NB2 sheet", fill=(20, 20, 90), font=F)
    for i, v in enumerate(VARS):
        y = 50 + i * T; dims, n = stats(v, s)
        d.text((10, y + 20), NAME[v], fill=(0, 0, 0), font=F); d.text((10, y + 55), f"{dims[0]}x{dims[1]}x{dims[2]}", fill=(60, 60, 60), font=FS); d.text((10, y + 75), f"{n:,} blocks", fill=(60, 60, 60), font=FS)
        for j, az in enumerate(AZ):
            pic = view23.render(f"{HERE}/runs/{v}/models/m18_{s}/model.json", az, 22, T); im.paste(fit(pic, T - 6, T - 6), (lw + j * T, y))
        d.line([(0, y), (im.width, y)], fill=(200, 200, 200))
    x = lw + len(AZ) * T
    im.paste(fit(Image.open(f"{E}/v19/inputs/{s}_photo.jpg").convert("RGB"), T - 10, 2 * T - 20), (x + 5, 55))
    im.paste(fit(Image.open(f"{E}/v19/raw/o5_{s}.png").convert("RGB"), T - 10, 2 * T - 20), (x + 5, 55 + 2 * T))
    p = f"{OUT}/cmp_{s}.png"; im.save(p, optimize=True); print(p, im.size, os.path.getsize(p) // 1024, "KB", flush=True)
def small(T=300):
    lw = 230; im = Image.new("RGB", (lw + T * len(SMALL), 50 + T * len(VARS)), "white"); d = ImageDraw.Draw(im)
    d.text((10, 10), "small builds (40 blocks; fox/bus/panda = regression, old lists): rows = variants, one view (az 35)", fill=(20, 20, 90), font=F)
    for j, s in enumerate(SMALL): d.text((lw + j * T + 10, 30), s, fill=(0, 0, 0), font=FS)
    for i, v in enumerate(VARS):
        y = 50 + i * T; d.text((10, y + 20), NAME[v], fill=(0, 0, 0), font=F)
        for j, s in enumerate(SMALL):
            pic = view23.render(f"{HERE}/runs/{v}/models/r20_{s}/model.json", 35, 18, T); im.paste(fit(pic, T - 6, T - 6), (lw + j * T, y + 4))
            d.text((lw + j * T + 6, y + T - 20), f"{stats(v, s)[1]:,}", fill=(90, 90, 90), font=FS)
    p = f"{OUT}/cmp_small.png"; im.save(p, optimize=True); print(p, im.size, os.path.getsize(p) // 1024, "KB", flush=True)
if __name__ == "__main__":
    only = [q for q in os.environ.get("ONLY", "").split(",") if q] or LARGE + ["small"]
    for s in only: small() if s == "small" else large(s)
