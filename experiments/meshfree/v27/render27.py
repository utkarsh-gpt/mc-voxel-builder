"""round 27 pictures (renders are NOT committed).
  python render27.py cmp  <tag ...>   -> renders/cmp_<s>.png   photo | A2 | tags..., at the photo camera, labelled
  python render27.py crop <tag ...>   -> renders/crop_<s>.png  facade crops front + side (40-wide middle window, lower 60%)
  python render27.py over <tag ...>   -> renders/overview27.png  all 5 large builds, photo | A2 | tags
  python render27.py small <tag ...>  -> renders/small27.png   the 8 small builds, one row per tag
  python render27.py swatch <tag ...> -> renders/swatch_<s>.png  the plans' swatch strips stacked (one per tag)"""
import os, sys, json
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (f"{E}/v26", f"{E}/v25", f"{E}/v24"): sys.path.insert(0, p)
import view24, render26 as R
from render26 import lab, fit_h, row, col, crop_model, cam
LARGE = R.LARGE
def mp(tag, d): return f"{E}/v26/runs/A2/models/{d}/model.json" if tag == "A2" else f"{HERE}/runs/{tag}/models/{d}/model.json"
def nm(t): return {"A2": "A2 (base)"}.get(t, t)
def cmp(tags, h=300, out=True):
    import photo25
    rows = []
    for s in LARGE:
        az, el = cam(s); ims = [lab(fit_h(photo25.photo(s), h), f"{s} photo")]
        for t in ["A2"] + tags:
            m = json.load(open(mp(t, f"m18_{s}"))); ims.append(lab(fit_h(view24.render(mp(t, f"m18_{s}"), az, el, 520), h), f"{nm(t)}: {m['size']} {len(m['voxels'])}"))
        r = row(ims); rows.append(r)
        if out: r.save(f"{HERE}/renders/cmp_{s}.png"); print("cmp", s, flush=True)
    return rows
def over(tags): col(cmp(tags, 230, False)).save(f"{HERE}/renders/overview27.png"); print("overview", flush=True)
def crop(tags):
    for s in LARGE:
        d = json.load(open(mp("A2", f"m18_{s}"))); W, H, D = d["size"]; rws = []
        cw = min(40, W); x0 = (W - cw) // 2; box = ((x0, 0, 0), (x0 + cw - 1, int(H * 0.6), D - 1))
        cd = min(40, D); z0 = (D - cd) // 2; boxr = ((0, 0, z0), (W - 1, int(H * 0.6), z0 + cd - 1))
        for az, bx in ((0, box), (270, boxr)):
            ims = []
            for t in ["A2"] + tags:
                p = crop_model(mp(t, f"m18_{s}"), bx, f"{__import__('tempfile').gettempdir()}/crop27_{t}_{s}.json"); ims.append(lab(fit_h(view24.render(p, az, 8, 460), 270), f"{s} {nm(t)} {'front' if az == 0 else 'side'}"))
            rws.append(row(ims))
        col(rws).save(f"{HERE}/renders/crop_{s}.png"); print("crop", s, flush=True)
def small(tags):
    subs = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]; rws = []
    for t in ["A2"] + tags: rws.append(row([lab(fit_h(view24.render(mp(t, f"r20_{s}"), 35, 22, 320), 220), f"{nm(t)} {s}") for s in subs]))
    col(rws).save(f"{HERE}/renders/small27.png"); print("small", flush=True)
def swatch(tags):
    for s in LARGE:
        ims = [Image.open(p) for t in tags for p in [f"{HERE}/runs/{t}/plans/pal_{s}.png"] if os.path.exists(p)]
        if ims: col(ims).save(f"{HERE}/renders/swatch_{s}.png"); print("swatch", s, flush=True)
if __name__ == "__main__":
    {"cmp": cmp, "crop": crop, "over": over, "small": small, "swatch": swatch}[sys.argv[1]](sys.argv[2:])
