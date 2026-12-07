#!/usr/bin/env python3
"""Six-view single-sheet test: one fal-ai/nano-banana/edit call per subject -> 3x2 sheet
(top row FRONT | RIGHT | BACK, bottom row LEFT | TOP plan | 3/4 elevated view). Hard cap $0.56 (14 calls); every call logged."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, urllib.request
import fal_client
MODEL = "fal-ai/nano-banana/edit"; PRICE = 0.0398; CAP = 0.56
HERE = f"{MFROOT}/v7/sheet"; LEDGER = f"{HERE}/fal_ledger.jsonl"
RUN = f"{MFROOT}/seed/run"
SUBJ = {"fox": (f"{RUN}/fox_f/refs/input_crop.png", "fox"), "panda": (f"{RUN}/panda_s/refs/input_crop.png", "panda"),
        "castle": (f"{RUN}/castle_s/refs/input_crop.png", "castle"), "tavern": (f"{RUN}/tavern/refs/input_crop.png", "tavern building"),
        "clock_tower": (f"{RUN}/clock_tower/refs/input_crop.png", "clock tower"), "bus": (f"{RUN}/double_decker/refs/input_crop.png", "double-decker bus"),
        "cottage": (f"{MFROOT}/../../viewer/refs/cottage.jpg", "cottage")}
LAYOUT = {"rows": 2, "cols": 3, "canvas_aspect": "3:2", "order": ["front", "right", "back", "left", "top", "iso"]}
RULES = """Rules: the five elevations/plan are true orthographic projections with no perspective and no foreshortening, all at exactly the same scale.
In the four elevations (front, right, back, left) the base sits on the same horizontal line and the top is at the same height. Each object is centred in its panel with at least 10% margin and fully visible.
ONE SUBJECT: every panel shows exactly ONE single object, the same one in all panels. Never a twin, duplicate, mirror image, reflection or group inside a panel.
Show only the object: no ground, sky, shadows, people or background. Colours match the photo's materials.
LIGHTING RULE: draw flat ALBEDO colour only, as if lit evenly from every direction: no cast shadows, no ambient occlusion, no gradients, no highlights, no directional lighting. One material has exactly the same colour on every face and in every panel (the roof in the TOP plan is as bright as in the FRONT view). Keep genuinely dark materials and thin outlines.
Keep every thin part (legs, tails, poles, spires, foliage) with the same proportions as in the photo.
The views must describe ONE consistent 3D object: widths in the front view equal widths in the top view, depths in the right and left views equal depths in the top view. The LEFT view is the true view from the object's left side (not a copy of the right view unless the object is symmetric).
The TOP view is a true plan seen from directly overhead, not tilted, front of the object pointing to the bottom of the panel; courtyards, roof valleys and open interiors must be visible in it.
The 3/4 VIEW is the only non-orthographic panel: the object seen from the front-right, about 30 degrees above, so that its top, front and right side are all visible.
Pure white background, no grid lines, no frames, borders, captions, text or labels anywhere."""
def prompt(hint):
    return (f"Using the {hint} in this photo, draw a clean technical ORTHOGRAPHIC reference sheet of it, like a 3D modeller's blueprint.\n"
            "Layout: one 3:2 landscape image split into a 2x3 grid of six equal square panels (two rows of three).\n"
            "- Top row, left: FRONT elevation (the side facing the camera in the photo), viewed straight on.\n"
            "- Top row, middle: RIGHT SIDE elevation (the object's right side, viewed straight on from the right).\n"
            "- Top row, right: BACK elevation, viewed straight on from behind.\n"
            "- Bottom row, left: LEFT SIDE elevation (the object's left side, viewed straight on from the left).\n"
            "- Bottom row, middle: TOP plan view, looking straight down.\n"
            "- Bottom row, right: 3/4 VIEW from the front-right, elevated about 30 degrees.\n" + RULES)
LAYOUT2 = {"rows": 2, "cols": 3, "canvas_aspect": "3:2", "order": ["front", "back", "top", "right", "left", "iso"]}
def prompt2(hint):
    """retry layout: the two side profiles sit next to each other (bottom row) so the model draws them facing opposite ways"""
    return (f"Using the {hint} in this photo, draw a clean technical ORTHOGRAPHIC reference sheet of it, like a 3D modeller's blueprint.\n"
            "Layout: one 3:2 landscape image split into a 2x3 grid of six equal square panels (two rows of three), pure white background everywhere.\n"
            "- Top row, left: FRONT elevation, viewed straight on at mid-height (no top surfaces visible).\n"
            "- Top row, middle: BACK elevation, viewed straight on from behind at mid-height.\n"
            "- Top row, right: TOP plan view, looking straight down.\n"
            "- Bottom row, left: RIGHT SIDE PROFILE: the object turned 90 degrees, its front pointing to the LEFT edge of the panel.\n"
            "- Bottom row, middle: LEFT SIDE PROFILE: the object turned 90 degrees the other way, its front pointing to the RIGHT edge of the panel. The two side profiles face opposite directions; neither of them is a front view.\n"
            "- Bottom row, right: 3/4 VIEW from the front-right, elevated about 30 degrees, showing top, front and right side.\n"
            "Every elevation is flat orthographic like an architect's drawing: camera at the object's mid-height, horizon through the middle, NO perspective, no visible roof tops or courtyards in the elevations, no cast shadows.\n" + RULES)
def spent():
    if not os.path.exists(LEDGER): return 0.0, 0
    L = [json.loads(l) for l in open(LEDGER)]; return sum(x["usd"] for x in L), len(L)
def main(names, v2=False):
    cli = fal_client.SyncClient(key=os.environ["FAL_KEY"]); up = {}
    for n in names:
        usd, k = spent()
        if usd + PRICE > CAP + 1e-9 or k >= 14: print("CAP reached, stop", usd, k); return
        src, hint = SUBJ[n]
        if src not in up: up[src] = cli.upload_file(src)
        tag = f"{n}_try{sum(1 for l in open(LEDGER) if json.loads(l)['subject'] == n) + 1 if os.path.exists(LEDGER) else 1}"
        rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "subject": n, "model": MODEL, "usd": PRICE, "tag": tag, "status": "sent"}
        with open(LEDGER, "a") as f: f.write(json.dumps(rec) + "\n")      # booked BEFORE the request (counts even if it fails)
        try:
            res = cli.subscribe(MODEL, arguments={"prompt": (prompt2 if v2 else prompt)(hint), "image_urls": [up[src]], "aspect_ratio": "3:2", "output_format": "png", "num_images": 1}, interval=1.0)
            dst = f"{HERE}/{tag}_sheet.png"; urllib.request.urlretrieve(res["images"][0]["url"], dst)
            json.dump((LAYOUT2 if v2 else LAYOUT) | {"source": src, "hint": hint, "prompt": "v2" if v2 else "v1"}, open(f"{HERE}/{tag}_sheet.json", "w"))
            print("OK", n, dst, flush=True)
        except Exception as e:
            print("FAIL", n, type(e).__name__, str(e)[:200], flush=True)
    print("spent", spent())
if __name__ == "__main__":
    a = sys.argv[1:]; main([x for x in a if x != "--v2"], v2="--v2" in a)
