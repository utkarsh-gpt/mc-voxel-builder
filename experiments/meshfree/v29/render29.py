"""round 29 pictures (renders are git-ignored; no reference photos, model renders only).
  python render29.py over <tagA> <tagB> [name]  -> renders/overview29_<name>.png  5 photo builds, A | B at the photo camera, + from behind
  python render29.py crop <tagA> <tagB> [name]  -> renders/crop_<s>_<name>.png facade close-ups (front and side), A | B
  python render29.py small <tagA> <tagB> [name] -> renders/small29_<name>.png    small set, one row per tag"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (f"{E}/v26", f"{E}/v25", f"{E}/v24"): sys.path.insert(0, p)
import view24
from render26 import lab, fit_h, row, col, crop_model, cam
from PIL import Image, ImageDraw, ImageFont
LARGE = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def mp(tag, d): return f"{HERE}/runs/{tag}/models/{d}/model.json"
def head(im, t):
    f = ImageFont.truetype(F, 22); W = Image.new("RGB", (im.width, im.height + 34), "white"); W.paste(im, (0, 34)); ImageDraw.Draw(W).text((6, 4), t, fill="black", font=f); return W
def over(a, b, name="x"):
    rows = []
    for s in LARGE:
        az, el = cam(s); ims = []
        for t in (a, b):
            for z, lbl in ((az, ""), ((az + 180) % 360, " (behind)")):
                ims.append(lab(fit_h(view24.render(mp(t, f"m18_{s}"), z, el, 560), 300), f"{s} {t}{lbl}"))
        rows.append(row(ims)); print("over", s, flush=True)
    head(col(rows), f"{a} (left two)  vs  {b} (right two)").save(f"{HERE}/renders/overview29_{name}.png")
def crop(a, b, name="x", subs=LARGE):
    os.makedirs(f"{HERE}/renders", exist_ok=True)
    for s in subs:
        d = json.load(open(mp(a, f"m18_{s}"))); W, H, D = d["size"]; rws = []
        cw = min(40, W); x0 = (W - cw) // 2; box = ((x0, 0, 0), (x0 + cw - 1, int(H * 0.6), D - 1))
        cd = min(40, D); z0 = (D - cd) // 2; boxr = ((0, 0, z0), (W - 1, int(H * 0.6), z0 + cd - 1))
        for az, bx in ((0, box), (270, boxr)):
            rws.append(row([lab(fit_h(view24.render(crop_model(mp(t, f"m18_{s}"), bx, f"{__import__('tempfile').gettempdir()}/crop29_{t}_{s}.json"), az, 8, 560), 340), f"{s} {t} {'front' if az == 0 else 'side'}") for t in (a, b)]))
        col(rws).save(f"{HERE}/renders/crop_{s}_{name}.png"); print("crop", s, flush=True)
def small(a, b, name="x"):
    subs = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]
    col([row([lab(fit_h(view24.render(mp(t, f"r20_{s}"), 35, 22, 360), 240), f"{t} {s}") for s in subs]) for t in (a, b)]).save(f"{HERE}/renders/small29_{name}.png"); print("small", flush=True)
if __name__ == "__main__":
    os.makedirs(f"{HERE}/renders", exist_ok=True)
    {"over": over, "crop": crop, "small": small}[sys.argv[1]](*sys.argv[2:])
