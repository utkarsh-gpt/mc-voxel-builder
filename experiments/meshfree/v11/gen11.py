#!/usr/bin/env python3
"""round 11 paid test (v10/PROMPT_DRAFT.md as approved). HARD cap $0.60 for this round, booked in v11/fal_ledger.jsonl BEFORE each request.
sheet: nano-banana-2/edit, 1:1 1K, [front.png, template with the real front pasted top-left]; reask: Qwen angle (right/back) or NB2 single panel (top/any)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, urllib.request
import numpy as np
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v11"; LEDGER = f"{HERE}/fal_ledger.jsonl"; CAP = 0.60
V9 = f"{E}/v9"; V9LEDGER_TOTAL = 1.3988
HINT = {"castle": "castle", "tavern": "tavern building", "fox": "fox", "bus": "double-decker bus"}
NB2 = "fal-ai/nano-banana-2/edit"; NB2_USD = 0.08; QWEN = "fal-ai/qwen-image-edit-2511-multiple-angles"; QWEN_USD = round(0.035 * 1024 * 1024 / 1e6, 4)
STYLE = ("Flat albedo colours, evenly lit from all directions: no cast shadows, no ground shadow, no gradients, no highlights. Pure white background; no ground plane, frames, borders, grid lines, captions, text or labels (the template has none). "
         "One object per cell, fully visible, centred, at least 10% margin. Keep thin parts (chimneys, spires, legs, tails, poles) at true proportions.")
def sheet_prompt(h):
    return (f"Image 1 is the FRONT elevation of a {h}. Image 2 is a 2x2 sheet whose top-left cell already contains that same front drawing. Keep the top-left cell exactly as it is. Fill the other three cells with orthographic elevations of the SAME {h}, "
            "drawn at EXACTLY the same scale as the top-left cell: the object is the same height in every cell (within 3%) and stands on the same ground line height in every cell.\n\n"
            "ONE FACE PER PANEL. Each cell shows exactly one face of the object and nothing else. Never repeat another cell's drawing.\n"
            "- TOP-RIGHT = RIGHT SIDE elevation. Camera level with the ground, on the object's right, looking at its right wall. The object's front points to the LEFT edge of the cell. The front face must NOT be visible here.\n"
            "- BOTTOM-LEFT = BACK elevation. Camera level with the ground, behind the object, looking at its rear face. Its outline is the mirror image of the front's outline.\n"
            "- BOTTOM-RIGHT = TOP PLAN. Camera directly above, looking straight down. The front edge of the object is at the BOTTOM of the cell. Its width equals the front's width; its depth equals the right side's width. Show only roofs/tops; no walls visible, not a 3/4 view.\n\n"
            "ZERO perspective: no vanishing points, no camera tilt, parallel lines stay parallel, the bottom edge of every elevation is one flat horizontal line.\n" + STYLE)
FACE = {"right": "RIGHT SIDE elevation: camera level with the ground, on the object's right; the object's front points to the LEFT edge. The front face is NOT visible.",
        "back": "BACK elevation: camera level with the ground, behind the object; the outline is the exact mirror image of the front's outline.",
        "top": "TOP PLAN: camera directly above looking straight down, front edge at the bottom; roofs/tops only, no walls visible."}
def reask_prompt(h, face, why, extra=""):
    return (f"Image 1 is the FRONT elevation of a {h}; image 2 is a sheet that already contains correct views of the same object. Draw ONE new image: only the {FACE[face]} of the same {h}, at exactly the same scale as the front in image 1 "
            "(same object height, same flat ground line), pure white background, centred, 10% margin, no text, no frame, no shadow, flat albedo colours, zero perspective.\n" + FACE[face] + f" {extra}\nThe previous attempt was wrong because: {why}. Do not repeat that mistake.")
def make_template(s):
    G, C = 80, 392; src = Image.open(f"{V9}/inputs/{s}_front_1024.png").convert("RGB"); a = np.asarray(src).astype(int)
    nw = (a.min(-1) < 235) | (np.ptp(a, -1) > 25); ys, xs = np.nonzero(nw); crop = src.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    k = 0.8 * C / max(crop.size); crop = crop.resize((max(1, int(crop.width * k)), max(1, int(crop.height * k))), Image.LANCZOS)
    t = Image.new("RGB", (1024, 1024), "white"); x0, y0 = G, G
    t.paste(crop, (x0 + (C - crop.width) // 2, y0 + (C - crop.height) // 2)); p = f"{HERE}/inputs/template_{s}.png"; t.save(p); return p
def ledger():
    L = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; return L, round(sum(x["usd"] for x in L), 4)
def book(subj, model, usd, tag, kind):
    L, tot = ledger()
    if tot + usd > CAP + 1e-9: raise SystemExit(f"CAP: round-11 spent {tot:.4f} + {usd} > {CAP}")
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "round": 11, "kind": kind, "subject": subj, "model": model, "usd": usd, "cum_usd": round(tot + usd, 4), "cum_all_rounds_usd": round(V9LEDGER_TOTAL + tot + usd, 4), "tag": tag, "status": "sent"}
    open(LEDGER, "a").write(json.dumps(rec) + "\n"); return rec
def note(tag, **kw):
    L, _ = ledger()
    for r in L:
        if r["tag"] == tag: r.update(kw)
    open(LEDGER, "w").write("".join(json.dumps(r) + "\n" for r in L))
_C = {}; _UP = {}
def cli():
    import fal_client
    if "c" not in _C: _C["c"] = fal_client.SyncClient(key=os.environ["FAL_KEY"])
    return _C["c"]
def up(p):
    if p not in _UP: _UP[p] = cli().upload_file(p)
    return _UP[p]
def call(subj, model, usd, tag, kind, args, out):
    if os.path.exists(out): print("exists", out); return out
    book(subj, model, usd, tag, kind)
    try:
        h = cli().submit(model, arguments=args); res = h.get(); im = res["images"][0]; urllib.request.urlretrieve(im["url"], out)
        note(tag, status="ok", request_id=getattr(h, "request_id", None), out_w=im.get("width"), out_h=im.get("height"), n_images=len(res["images"]))
        print("OK", tag, out, im.get("width"), im.get("height"), flush=True); return out
    except Exception as e:
        note(tag, status=f"fail {type(e).__name__}: {str(e)[:160]}"); print("FAIL", tag, type(e).__name__, str(e)[:200], flush=True); return None
def sheet(s):
    tp = make_template(s); fr = f"{V9}/inputs/{s}_front_1024.png"
    return call(s, NB2, NB2_USD, f"o5_{s}", "sheet", {"prompt": sheet_prompt(HINT[s]), "image_urls": [up(fr), up(tp)], "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o5_{s}.png")
def reask(s, face, why, model="qwen", extra=""):
    fr = f"{V9}/inputs/{s}_front_1024.png"
    if model == "qwen":
        ang = {"right": (90, 0), "back": (180, 0)}[face]; tag = f"o5re_{s}_{face}"
        return call(s, QWEN, QWEN_USD, tag, f"reask-{face}-qwen", {"image_urls": [up(fr)], "horizontal_angle": ang[0], "vertical_angle": ang[1], "zoom": 5, "image_size": {"width": 1024, "height": 1024},
                    "additional_prompt": "orthographic view, flat even lighting, no shadows, pure white background", "output_format": "png", "num_images": 1}, f"{HERE}/raw/{tag}.png")
    tag = f"o5re_{s}_{face}"
    return call(s, NB2, NB2_USD, tag, f"reask-{face}-nb2", {"prompt": reask_prompt(HINT[s], face, why, extra), "image_urls": [up(fr), up(f"{HERE}/raw/o5_{s}.png")], "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1}, f"{HERE}/raw/{tag}.png")
if __name__ == "__main__":
    op = sys.argv[1]
    if op == "template":
        for s in sys.argv[2:]: print(make_template(s))
    elif op == "sheet":
        for s in sys.argv[2:]: sheet(s)
    elif op == "reask": reask(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6] if len(sys.argv) > 6 else "")
    print("round-11 ledger total", ledger()[1])
