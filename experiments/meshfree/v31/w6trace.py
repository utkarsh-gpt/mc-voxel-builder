"""round 31 W6 (read-only, $0): where does the Wonders' colour drift (Petra orange, Taj Mahal / Chichen Itza grey, Great Wall red
brick) come from? Method written 2026-12-13 BEFORE the numbers were looked at.

Per Wonder, five colours of the same object, each as CIELAB, and the CIEDE2000 distance between consecutive steps:
  P photo      median of the photo pixels inside the object cutout (v30/cache/mask_<s>.png, the same masks W7 uses)
  S sheet      median of the NB2 drawing pixels inside the split views' masks (wonders/views/o5_<s>/*_mask.png)
  D drawn      per listed material, the colour stage's own reading of the drawing for that material (drawn_lab in the build
               log), share-weighted
  L listed     per material, the list call's hex, share-weighted
  N named      per material, the block the list named (palette27 takes it when within its NAMED_DE), share-weighted
  B build      mean colour of the build's VISIBLE faces (cells with an air neighbour, block colour from data/blocks.json)
Global chain: P->S (the drawing), S->D (reading the drawing), D->L (the list), L->N (the list's block name), N->B (palette and
paint). Per material: listed vs drawn vs named, with dL and hue angle.
Verdict rule (pre-registered): the cause of a Wonder's drift is the step with the largest dE00 in its chain, if that dE00 >= 10.
A fix is proposed only when (a) the same step is the cause on at least 2 Wonders AND (b) it is a pipeline step (reading,
palette), not the drawing itself (the drawing is the NB2 model's output: CAST=2 / W7 is the existing tool for that) or the list
(a list change costs money: asked first). Any proposed rule is then checked read-only on all 20 builds before it is built.
Output: v31/w6_trace.json + v31/renders/w6_trace.png (swatch rows)."""
import os, sys, json, glob, re, ast, collections
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage.color import rgb2lab, lab2rgb, deltaE_ciede2000
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
W7 = ("chichen_itza", "christ_redeemer", "colosseum", "great_wall", "machu_picchu", "petra", "taj_mahal")
BL = {b["id"]: b for b in json.load(open(f"{MF}/data/blocks.json"))["blocks"]}
def hexlab(h): return rgb2lab(np.array([[[int(h[i:i + 2], 16) for i in (1, 3, 5)]]], float) / 255)[0, 0]
def de(a, b): return float(deltaE_ciede2000(np.array(a, float)[None], np.array(b, float)[None])[0])
def labrgb(l): return tuple(int(v) for v in np.clip(lab2rgb(np.array([[l]], float))[0, 0], 0, 1) * 255)
def med(px): return np.median(rgb2lab(px[None].astype(float) / 255)[0], axis=0)
def hue(l): return float(np.degrees(np.arctan2(l[2], l[1])) % 360)

def log_info(s, logdir):
    for line in open(f"{logdir}/W_def2_{s}.log", encoding="utf-8", errors="replace"):
        if line.startswith("M18 "): return ast.literal_eval(line[line.index("{"):])

def one(s, run, logdir):
    ph = np.asarray(Image.open(f"{MF}/wonders/inputs/{s}_photo.jpg").convert("RGB")); mk = Image.open(f"{MF}/v30/cache/mask_{s}.png").convert("L")
    mk = np.asarray(mk.resize((ph.shape[1], ph.shape[0]), Image.NEAREST)) > 127; P = med(ph[mk])
    spx = []
    for mp in glob.glob(f"{MF}/wonders/views/o5_{s}/*_mask.png"):
        v = np.asarray(Image.open(mp.replace("_mask", "")).convert("RGB")); m = np.asarray(Image.open(mp).convert("L").resize(v.shape[1::-1], Image.NEAREST)) > 127
        spx.append(v[m])
    S = med(np.concatenate(spx))
    mats = log_info(s, logdir)["colour"]["materials"]; w = np.array([m["share"] for m in mats], float); w /= w.sum()
    Dm = np.array([m["drawn_lab"] for m in mats], float); Lm = np.array([hexlab(m["listed"]) for m in mats]); Nm = np.array([BL[m["named"]]["overall"]["lab"] if m.get("named") in BL else hexlab(m["listed"]) for m in mats], float)
    D, L, N = (w[:, None] * Dm).sum(0), (w[:, None] * Lm).sum(0), (w[:, None] * Nm).sum(0)
    d = json.load(open(f"{MF}/v29/runs/{run}/models/w_{s}/model.json")); o = np.zeros(d["size"], bool); ids = np.empty(d["size"], object)
    for v in d["voxels"]: o[v["x"], v["y"], v["z"]] = True; ids[v["x"], v["y"], v["z"]] = d["palette"][v["b"]]["id"]
    vis = o & ~ndimage.binary_erosion(np.pad(o, 1, constant_values=False))[1:-1, 1:-1, 1:-1]
    c = collections.Counter(ids[vis]); labs = np.array([BL[b]["overall"]["lab"] for b in c if b in BL]); n = np.array([c[b] for b in c if b in BL], float)
    B = (labs * n[:, None]).sum(0) / n.sum()
    chain = {"P->S": de(P, S), "S->D": de(S, D), "D->L": de(D, L), "L->N": de(L, N), "N->B": de(N, B), "P->B (total)": de(P, B)}
    steps = {k: v for k, v in chain.items() if k != "P->B (total)"}; cause = max(steps, key=steps.get)
    per = [dict(name=m["name"], share=m["share"], listed=m["listed"], drawn=[round(x, 1) for x in m["drawn_lab"]], named=m.get("named"), block=m.get("block"),
                dE_drawn_listed=round(de(m["drawn_lab"], Lm[i]), 1), dE_listed_named=round(de(Lm[i], Nm[i]), 1), dL_listed_named=round(float(Nm[i][0] - Lm[i][0]), 1),
                dhue_listed_named=round((hue(Nm[i]) - hue(Lm[i]) + 180) % 360 - 180, 1)) for i, m in enumerate(mats)]
    return dict(P=P, S=S, D=D, L=L, N=N, B=B, chain={k: round(v, 1) for k, v in chain.items()}, cause=cause if steps[cause] >= 10 else None,
                materials=per, top_visible=c.most_common(6), Lm=Lm, Nm=Nm)

def main(run="W_def2", logdir="/tmp"):
    R = {s: one(s, run, logdir) for s in W7}
    F = ImageFont.load_default(15); FB = ImageFont.load_default(18); W = 1700; im = Image.new("RGB", (W, 200 + 330 * len(R)), "white"); dr = ImageDraw.Draw(im); y = 10
    dr.text((10, y), "W6 trace: P photo | S sheet | D drawn (read) | L listed | N named block | B build visible faces;  dE00 between steps", fill=(0, 0, 0), font=FB); y += 36
    for s, r in R.items():
        dr.text((10, y), f"{s}   chain {r['chain']}   cause: {r['cause']}", fill=(140, 0, 0), font=FB); y += 28; x = 10
        for k in "PSDLNB":
            dr.rectangle([x, y, x + 110, y + 60], fill=labrgb(r[k])); dr.text((x + 4, y + 64), f"{k} L{r[k][0]:.0f} h{hue(r[k]):.0f}", fill=(0, 0, 0), font=F); x += 125
        x += 20
        for m, l, n in zip(r["materials"], r["Lm"], r["Nm"]):
            dr.rectangle([x, y, x + 40, y + 28], fill=labrgb(m["drawn"])); dr.rectangle([x + 42, y, x + 82, y + 28], fill=labrgb(l)); dr.rectangle([x + 84, y, x + 124, y + 28], fill=labrgb(n))
            dr.text((x, y + 32), f"{m['name'][:16]} {m['share']:.2f}", fill=(0, 0, 0), font=F); dr.text((x, y + 50), f"{m['named']}", fill=(80, 80, 80), font=F)
            dr.text((x, y + 68), f"dE L-N {m['dE_listed_named']} dL {m['dL_listed_named']:+}", fill=(80, 80, 80), font=F); x += 185
            if x > W - 190: break
        y += 92; dr.text((10, y), "visible blocks: " + ", ".join(f"{b} {n}" for b, n in r["top_visible"]), fill=(60, 60, 60), font=F); y += 40
    im.crop((0, 0, W, y)).save(f"{HERE}/renders/w6_trace.png")
    out = {s: {k: (np.round(v, 1).tolist() if isinstance(v, np.ndarray) else v) for k, v in r.items() if k not in ("Lm", "Nm")} for s, r in R.items()}
    json.dump(out, open(f"{HERE}/w6_trace.json", "w"), indent=1, default=str)
    for s, r in out.items(): print(s, r["chain"], "cause", r["cause"])

if __name__ == "__main__": main(*sys.argv[1:])
