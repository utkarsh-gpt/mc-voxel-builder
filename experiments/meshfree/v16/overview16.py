import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
E = f"{MFROOT}"; HERE = f"{E}/v16"
sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib; sys.path.append(f"{E}/v8"); import extras
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15); FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
R = json.load(open(f"{HERE}/run16.json")); B = json.load(open(f"{E}/v14/baseline14.json"))
SUBJ = ["castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda"]
def rend(p, back=False): o, c, _, _ = load(p); return render(o, c, s=7, back=back)
W, H = 330, 215
img = Image.new("RGB", (4 * (W + 8) + 10, len(SUBJ) * (2 * H + 62) + 10), "white"); d = ImageDraw.Draw(img)
os.makedirs(f"{HERE}/renders", exist_ok=True)
for i, s in enumerate(SUBJ):
    y = 10 + i * (2 * H + 62); n, p, b = R[f"N16_{s}"], R[f"P14_{s}"], B[s]
    cols = [("NEW N16 (SC grid+tips+animal hull)", f"thin(own) {n['thin_fair']} m{n['match_own']} I{n['iou']} cl{n['clean']}", n["model"]),
            ("P14 (round 14)", f"thin(own) {p['thin_fair']} m{p['match_own']} I{p['iou']} cl{p['clean']}", p["model"]),
            ("v8 (4 drawings)", f"thin(orig) {b['thin']} m{b['match']} I{b['iou']} cl{b['clean']}", f"{E}/v8/results/{s}__V8/model.json"),
            ("Tripo base", f"{b['tripo_dims']}", lib.SUBJECTS[s]["base"])]
    R2 = [[rend(c[2], bk) for bk in (False, True)] for c in cols]
    for j, (t, sub, pth) in enumerate(cols):
        x = 10 + j * (W + 8); d.text((x, y), (s.upper() + " | " if j == 0 else "") + t, fill=(20, 20, 90), font=F); d.text((x, y + 19), sub, fill=(60, 60, 60), font=FS)
        for k in range(2): img.paste(fitb(R2[j][k], W, H - 4), (x, y + 40 + k * H))
    im = Image.new("RGB", (4 * 400, 2 * 410 + 10), "white"); dd = ImageDraw.Draw(im)
    for k in range(2):
        for j, (t, _, _) in enumerate(cols): dd.text((10 + j * 400, 5 + k * 410), t.split(" (")[0] + (" (back-left)" if k else " (front-right)"), fill=(20, 20, 90), font=F); im.paste(fitb(R2[j][k], 390, 370), (10 + j * 400, 30 + k * 410))
    im.save(f"{HERE}/renders/{s}.png")
img.save(f"{HERE}/overview.png"); print(img.size)
