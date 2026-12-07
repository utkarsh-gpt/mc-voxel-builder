import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
E = f"{MFROOT}"; HERE = f"{E}/v15"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib; sys.path.append(f"{E}/v8"); import extras
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15); FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
FX = json.load(open(f"{HERE}/ablate_thin20.json")); P14 = json.load(open(f"{HERE}/ablate_default.json")); B = json.load(open(f"{E}/v14/baseline14.json"))
SUBJ = ["castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"]
def rend(p, back=False): o, c, _, _ = load(p); return render(o, c, s=7, back=back)
W, H = 330, 215
img = Image.new("RGB", (4 * (W + 8) + 10, len(SUBJ) * (2 * H + 62) + 10), "white"); d = ImageDraw.Draw(img)
for i, s in enumerate(SUBJ):
    y = 10 + i * (2 * H + 62); f, p, b = FX[s], P14[s], B[s]
    cols = [("FIX: thin-cell completion .20", f"thin(own) {f['frame']} m{f['match_orig']} I{f['iou']} cl{f['clean']}", f["model"]), ("P14 (round 14)", f"thin(own) {p['frame']} m{p['match_orig']} I{p['iou']} cl{p['clean']}", p["model"]),
            ("v8 (4 drawings)", f"thin(orig) {b['thin']} m{b['match']} I{b['iou']} cl{b['clean']}", f"{E}/v8/results/{s}__V8/model.json"), ("Tripo base", f"{b['tripo_dims']} blocks", lib.SUBJECTS[s]["base"])]
    for j, (t, sub, pth) in enumerate(cols):
        x = 10 + j * (W + 8); d.text((x, y), (s.upper() + " | " if j == 0 else "") + t, fill=(20, 20, 90), font=F); d.text((x, y + 19), sub, fill=(60, 60, 60), font=FS)
        for k, back in enumerate((False, True)): img.paste(fitb(rend(pth, back), W, H - 4), (x, y + 40 + k * H))
img.save(f"{HERE}/overview.png"); print(img.size)
os.makedirs(f"{HERE}/renders", exist_ok=True)
for s in SUBJ:
    cols = [("FIX thin20", FX[s]["model"]), ("P14", P14[s]["model"]), ("v8", f"{E}/v8/results/{s}__V8/model.json")]
    im = Image.new("RGB", (3 * 400, 2 * 410 + 10), "white"); dd = ImageDraw.Draw(im)
    for k, back in enumerate((False, True)):
        for j, (t, pth) in enumerate(cols): dd.text((10 + j * 400, 5 + k * 410), t + (" (back-left)" if k else " (front-right)"), fill=(20, 20, 90), font=F); im.paste(fitb(rend(pth, back), 390, 370), (10 + j * 400, 30 + k * 410))
    im.save(f"{HERE}/renders/{s}_fix.png")
