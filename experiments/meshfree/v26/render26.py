"""round 26 pictures.  python render26.py cmp <tagB> [tagC ...]  -> renders/cmp_<s>.png (photo | A | B ... at the photo camera)
                      python render26.py crop <tagB> [tagC ...] -> renders/crop_<s>.png (facade crops, front and right, A | B ...)
                      python render26.py small <tag ...>        -> renders/small_<tags>.png ; overview -> renders/overview26.png"""
import os, sys, json
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (HERE, f"{E}/v25", f"{E}/v24"): sys.path.insert(0, p)
import view24
LARGE = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
def mp(tag, d): return f"{E}/v25/runs/A/models/{d}/model.json" if tag == "A1" else f"{HERE}/runs/{tag}/models/{d}/model.json"
def lab(im, t):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 7 * len(t) + 8, 15), fill="white"); d.text((4, 2), t, fill="black"); return im
def fit_h(im, h): im = im.convert("RGB"); return im.resize((max(1, round(im.width * h / im.height)), h))
def row(ims, gap=8):
    W = Image.new("RGB", (sum(i.width for i in ims) + gap * len(ims), max(i.height for i in ims)), "white"); x = 0
    for i in ims: W.paste(i, (x, 0)); x += i.width + gap
    return W
def col(ims, gap=8):
    W = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + gap * len(ims)), "white"); y = 0
    for i in ims: W.paste(i, (0, y)); y += i.height + gap
    return W
def cam(s):
    t = json.load(open(f"{HERE}/cache/tie26.json"))[s]["fit_used"]; return (360 - t["az"]) % 360, t["el"]
def cmp(tags):
    import photo25
    rows = []
    for s in LARGE:
        az, el = cam(s); ims = [lab(fit_h(photo25.photo(s), 330), f"{s} photo")]
        for t in ["A2"] + tags:
            m = json.load(open(mp(t, f"m18_{s}"))); ims.append(lab(fit_h(view24.render(mp(t, f"m18_{s}"), az, el, 560), 330), f"{t}: {m['size']} {len(m['voxels'])} blk"))
        r = row(ims); r.save(f"{HERE}/renders/cmp_{s}.png"); rows.append(r); print(s, flush=True)
    col(rows).save(f"{HERE}/renders/overview26.png")
def crop_model(path, box, out):
    d = json.load(open(path)); (x0, y0, z0), (x1, y1, z1) = box
    vox = [v for v in d["voxels"] if x0 <= v["x"] <= x1 and y0 <= v["y"] <= y1 and z0 <= v["z"] <= z1]
    keys = {v["b"] for v in vox}; P = d["palette"]; pal = {k: q for k, q in P.items() if k in keys} if isinstance(P, dict) else P
    json.dump(dict(d, voxels=[dict(v, x=v["x"] - x0, y=v["y"] - y0, z=v["z"] - z0) for v in vox], palette=pal, size=[x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1]), open(out, "w")); return out
def crop(tags):
    for s in LARGE:
        d = json.load(open(mp("A2", f"m18_{s}"))); W, H, D = d["size"]; rws = []
        # a 40-wide window of the facade's middle, lower 60% of the height, full depth; front (az 0) and right (az 90)
        cw = min(40, W); x0 = (W - cw) // 2; box = ((x0, 0, 0), (x0 + cw - 1, int(H * 0.6), D - 1))
        cd = min(40, D); z0 = (D - cd) // 2; boxr = ((0, 0, z0), (W - 1, int(H * 0.6), z0 + cd - 1))
        for az, bx in ((0, box), (270, boxr)):
            ims = []
            for t in ["A2"] + tags:
                p = crop_model(mp(t, f"m18_{s}"), bx, f"{__import__('tempfile').gettempdir()}/crop26_{t}_{s}.json"); ims.append(lab(fit_h(view24.render(p, az, 8, 520), 300), f"{s} {t} {'front' if az == 0 else 'side'}"))
            rws.append(row(ims))
        col(rws).save(f"{HERE}/renders/crop_{s}.png"); print("crop", s, flush=True)
def small(tags):
    subs = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]; rws = []
    for t in tags: rws.append(row([lab(fit_h(view24.render(mp(t, f"r20_{s}"), 35, 22, 360), 250), f"{t} {s}") for s in subs]))
    col(rws).save(f"{HERE}/renders/small_{'_'.join(tags)}.png")
if __name__ == "__main__":
    op, tags = sys.argv[1], sys.argv[2:]
    if op != "front": {"cmp": cmp, "crop": crop, "small": small}[op](tags)
def front(tags, subs=LARGE, az=0, el=4):
    for s in subs:
        ims = [lab(fit_h(view24.render(mp(t, f"m18_{s}"), az, el, 700), 380), f"{s} {t} front") for t in ["A2"] + tags]
        col(ims).save(f"{HERE}/renders/front_{s}.png"); print("front", s, flush=True)
if __name__ == "__main__" and sys.argv[1] == "front": front(sys.argv[2:])
