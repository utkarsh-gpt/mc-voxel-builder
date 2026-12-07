import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
#!/usr/bin/env python3
import sys, os, json
E = f"{MFROOT}"; HERE = f"{E}/v14"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib; sys.path.append(f"{E}/v8"); import extras
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15); FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
M = {r["input"]: r for r in json.load(open(f"{HERE}/run14_metrics.json"))}; B = json.load(open(f"{HERE}/baseline14.json"))
OLD = {r["input"]: r for r in json.load(open(f"{E}/v12/run12_metrics.json")) + json.load(open(f"{E}/v13/run13_metrics.json"))}
SUBJ = ["castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"]; NEW = SUBJ[4:]
def rend(p, back=False): o, c, _, _ = load(p); return render(o, c, s=7, back=back)
def cols(s):
    b = B[s]; p12 = OLD[(f"P13n_{s}" if s in NEW else f"P12Ln_{s}")]; p14 = M[f"P14_{s}"]; p14a = M[f"P14a_{s}"]
    def lab(n, r): return f"{n}  err{r['aspect_err_pct']}% m{r['match_orig4']} I{r['iou_tripo']} th{r['thin_orig4']}"
    return [("P14 (NB2-only, guard)", lab("", p14), p14["model"]), ("P12Ln (with Qwen)", lab("", p12), p12["model"]), ("v8 (4 drawings)", f"m{b['match']} I{b['iou']} th{b['thin']}", f"{E}/v8/results/{s}__V8/model.json"), ("Tripo base", f"{b['tripo_dims']} blocks", lib.SUBJECTS[s]["base"])] , p14a
W, H = 330, 215
img = Image.new("RGB", (4 * (W + 8) + 10, len(SUBJ) * (2 * H + 62) + 10), "white"); d = ImageDraw.Draw(img); cache = {}
for i, s in enumerate(SUBJ):
    y = 10 + i * (2 * H + 62); c, _ = cols(s)
    for j, (t, sub, p) in enumerate(c):
        x = 10 + j * (W + 8); d.text((x, y), (s.upper() + " | " if j == 0 else "") + t, fill=(20, 20, 90), font=F); d.text((x, y + 19), sub.strip(), fill=(60, 60, 60), font=FS)
        for k, back in enumerate((False, True)):
            r = rend(p, back); img.paste(fitb(r, W, H - 4), (x, y + 40 + k * H))
img.save(f"{HERE}/overview.png"); print(img.size)
os.makedirs(f"{HERE}/renders", exist_ok=True)
for s in SUBJ:
    c, p14a = cols(s); c = [c[0], ("P14a (no guard)", "", p14a["model"])] + c[1:]
    im = Image.new("RGB", (len(c) * 400, 2 * 410 + 10), "white"); d = ImageDraw.Draw(im)
    for k, back in enumerate((False, True)):
        for j, (t, sub, p) in enumerate(c):
            d.text((10 + j * 400, 5 + k * 410), t + (" (back-left)" if k else " (front-right)"), fill=(20, 20, 90), font=F); im.paste(fitb(rend(p, back), 390, 370), (10 + j * 400, 30 + k * 410))
    im.save(f"{HERE}/renders/{s}_variants.png")
