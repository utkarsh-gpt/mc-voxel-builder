#!/usr/bin/env python3
"""round 9 paid generation. HARD cap $1.40 across ALL calls (booked in fal_ledger.jsonl BEFORE each request).
opt1 qwen-image-edit-2511-multiple-angles (one view per call, input = the pipeline's front drawing, 1024x1024 out)
opt2 nano-banana/edit: call A = 2x2 elevations with template, call B = top + 3/4 with template, referencing call A
opt3 seedream v4.5 edit: one 2x3 sheet with template      opt4 nano-banana-2 edit: one 2x3 sheet with template"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, urllib.request
import fal_client
HERE = f"{MFROOT}/v9"; LEDGER = f"{HERE}/fal_ledger.jsonl"; CAP = 1.40; RUN = f"{MFROOT}/seed/run"
REF = {"castle": (f"{RUN}/castle_s/refs/input_crop.png", "castle"), "tavern": (f"{RUN}/tavern/refs/input_crop.png", "tavern building"),
       "fox": (f"{RUN}/fox_f/refs/input_crop.png", "fox"), "bus": (f"{RUN}/double_decker/refs/input_crop.png", "double-decker bus")}
QWEN = "fal-ai/qwen-image-edit-2511-multiple-angles"; QWEN_USD = round(0.035 * 1024 * 1024 / 1e6, 4)   # $0.035/MP x 1.048576 MP
NB = "fal-ai/nano-banana/edit"; NB_USD = 0.0398; SD = "fal-ai/bytedance/seedream/v4.5/edit"; SD_USD = 0.04; NB2 = "fal-ai/nano-banana-2/edit"; NB2_USD = 0.08
STYLE = ("Flat ALBEDO colours lit evenly from every direction: NO cast shadows, no ground shadow, no ambient occlusion, no gradients, no highlights. "
         "Pure white background, no ground plane, no floor, no frames, borders, grid lines, captions, text or labels anywhere (the labels in the template are instructions only, do not draw them). "
         "ONE single object per panel, the same object in every panel, fully visible, centred, at least 10% margin. Keep thin parts (legs, tails, poles, spires, chimneys) with their true proportions.")
ORTHO = ("Every elevation is a true ORTHOGRAPHIC projection like an architect's drawing: camera at the object's mid-height, NO perspective, no foreshortening, "
         "no visible roof tops or courtyards in the elevations. All elevations at exactly the same scale: the base sits on the template's blue ground line and the highest point touches the red top line in every elevation.")
def ledger():
    L = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; return L, round(sum(x["usd"] for x in L), 4)
def book(opt, subj, model, usd, tag, extra=None):
    L, tot = ledger()
    if tot + usd > CAP + 1e-9: raise SystemExit(f"CAP: spent {tot:.4f} + {usd} > {CAP}")
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "opt": opt, "subject": subj, "model": model, "usd": usd, "cum_usd": round(tot + usd, 4), "tag": tag, "status": "sent", **(extra or {})}
    open(LEDGER, "a").write(json.dumps(rec) + "\n"); return rec
def note(tag, **kw):
    L, _ = ledger()
    for r in L:
        if r["tag"] == tag: r.update(kw)
    open(LEDGER, "w").write("".join(json.dumps(r) + "\n" for r in L))
_CLI = {}; _UP = {}
def cli():
    if "c" not in _CLI: _CLI["c"] = fal_client.SyncClient(key=os.environ["FAL_KEY"])
    return _CLI["c"]
def up(p):
    if p not in _UP: _UP[p] = cli().upload_file(p)
    return _UP[p]
def call(opt, subj, model, usd, tag, args, out):
    if os.path.exists(out): print("exists", out); return out
    book(opt, subj, model, usd, tag)
    try:
        h = cli().submit(model, arguments=args); res = h.get()
        im = res["images"][0]; urllib.request.urlretrieve(im["url"], out)
        note(tag, status="ok", request_id=getattr(h, "request_id", None), out_w=im.get("width"), out_h=im.get("height"), n_images=len(res["images"]))
        print("OK", tag, out, im.get("width"), im.get("height"), flush=True); return out
    except Exception as e:
        note(tag, status=f"fail {type(e).__name__}: {str(e)[:160]}"); print("FAIL", tag, type(e).__name__, str(e)[:200], flush=True); return None
def opt1(s, views=("right", "back", "top")):
    ang = {"right": (90, 0), "back": (180, 0), "left": (270, 0), "top": (0, 90)}
    for v in views:
        h, vv = ang[v]
        call(1, s, QWEN, QWEN_USD, f"o1_{s}_{v}", {"image_urls": [up(f"{HERE}/inputs/{s}_front_1024.png")], "horizontal_angle": h, "vertical_angle": vv, "zoom": 5,
             "image_size": {"width": 1024, "height": 1024}, "additional_prompt": "orthographic view, flat even lighting, no shadows, pure white background", "output_format": "png", "num_images": 1},
             f"{HERE}/raw/o1_{s}_{v}.png")
def opt2(s):
    src, hint = REF[s]
    pA = (f"Using the {hint} in the first image, fill the blank template in the second image: a 2x2 ORTHOGRAPHIC turnaround of the same {hint}. "
          "Top-left: FRONT elevation (the side facing the camera in the photo). Top-right: BACK elevation, seen from behind. "
          "Bottom-left: RIGHT SIDE elevation, the object turned 90 degrees so its front points to the LEFT edge. Bottom-right: LEFT SIDE elevation, front points to the RIGHT edge. "
          "The two side views face opposite directions and neither is a front view. " + ORTHO + " " + STYLE)
    a = call(2, s, NB, NB_USD, f"o2_{s}_A", {"prompt": pA, "image_urls": [up(src), up(f"{HERE}/inputs/template_elev_2x2.png")], "aspect_ratio": "4:3", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o2_{s}_A.png")
    if not a: return
    pB = (f"The second image is a 2x2 orthographic turnaround (front, back / right, left) of the {hint} in the first image. Fill the blank template in the third image with two more views of EXACTLY that object: "
          "Left panel: TOP plan view, looking straight down from directly overhead (not tilted), front of the object pointing to the bottom of the panel; widths match the front elevation and depths match the side elevations; courtyards, roof ridges and open interiors visible. "
          "Right panel: 3/4 VIEW from the front-right, about 30 degrees above. " + STYLE)
    call(2, s, NB, NB_USD, f"o2_{s}_B", {"prompt": pB, "image_urls": [up(src), up(a), up(f"{HERE}/inputs/template_top_iso_1x2.png")], "aspect_ratio": "16:9", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o2_{s}_B.png")
def sheet_prompt(hint):
    return (f"Using the {hint} in the first image, fill the blank template in the second image: a 2x3 ORTHOGRAPHIC reference sheet of the same {hint}, like a 3D modeller's blueprint. "
            "Top row: FRONT elevation (the side facing the camera in the photo) | BACK elevation | TOP plan view looking straight down, front pointing to the bottom. "
            "Bottom row: RIGHT SIDE elevation (front points to the LEFT edge) | LEFT SIDE elevation (front points to the RIGHT edge) | 3/4 VIEW from the front-right about 30 degrees above. "
            "The two side views face opposite directions and neither is a front view; the top plan's width matches the front and its depth matches the sides. " + ORTHO + " " + STYLE)
def opt3(s):
    src, hint = REF[s]
    call(3, s, SD, SD_USD, f"o3_{s}", {"prompt": sheet_prompt(hint), "image_urls": [up(src), up(f"{HERE}/inputs/template_sheet_2x3.png")], "image_size": {"width": 2880, "height": 1920}, "num_images": 1, "max_images": 1}, f"{HERE}/raw/o3_{s}.png")
def opt4(s):
    src, hint = REF[s]
    call(4, s, NB2, NB2_USD, f"o4_{s}", {"prompt": sheet_prompt(hint), "image_urls": [up(src), up(f"{HERE}/inputs/template_sheet_2x3.png")], "aspect_ratio": "3:2", "resolution": "1K", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o4_{s}.png")
def opt4r(s):
    src, hint = REF[s]
    call(4, s, NB2, NB2_USD, f"o4r_{s}", {"prompt": sheet_prompt(hint), "image_urls": [up(src), up(f"{HERE}/inputs/template_sheet_2x3.png")], "aspect_ratio": "3:2", "resolution": "1K", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o4r_{s}.png")
if __name__ == "__main__":
    op, subs = sys.argv[1], sys.argv[2:]
    for s in subs:
        if op == "1left": opt1(s, ("left",))
        else: {"1": opt1, "2": opt2, "3": opt3, "4": opt4, "4r": opt4r}[op](s)
    print("ledger total", ledger()[1])
