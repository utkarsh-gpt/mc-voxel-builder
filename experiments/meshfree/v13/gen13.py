#!/usr/bin/env python3
"""round 13 paid generalisation test. HARD cap $0.50 (v13/fal_ledger.jsonl, cumulative checked + booked BEFORE every request, stop before exceeding).
per subject: 1 x NB2 sheet (v11 prompt, user front pasted in, 1:1 1K, $0.08) + 1 x Qwen multiple-angles right side from the user front ($0.0367)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, time, urllib.request
import numpy as np
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v13"; LEDGER = f"{HERE}/fal_ledger.jsonl"; CAP = 0.50
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/v8"); import lib, extras
sys.path.insert(0, f"{E}/v11"); import gen11 as G11
HINT = {"pagoda": "pagoda", "santorini_chapel": "chapel building", "onion_church": "church building", "panda": "panda"}
NB2, NB2_USD, QWEN, QWEN_USD = G11.NB2, G11.NB2_USD, G11.QWEN, G11.QWEN_USD
def make_front(s):
    V = lib.load_view(lib.SUBJECTS[s]["views"]["front"]); rgb, m = V["rgb"], V["mask"]
    a = np.where(m[..., None], rgb, 255).astype(np.uint8); im = Image.fromarray(a); k = 512 / max(im.size); im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    c = Image.new("RGB", (1024, 1024), "white"); c.paste(im, ((1024 - im.width) // 2, (1024 - im.height) // 2)); p = f"{HERE}/inputs/{s}_front_1024.png"; c.save(p); return p
def make_template(s):
    G, C = 80, 392; src = Image.open(f"{HERE}/inputs/{s}_front_1024.png").convert("RGB"); a = np.asarray(src).astype(int)
    nw = (a.min(-1) < 235) | (np.ptp(a, -1) > 25); ys, xs = np.nonzero(nw); crop = src.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    k = 0.8 * C / max(crop.size); crop = crop.resize((max(1, int(crop.width * k)), max(1, int(crop.height * k))), Image.LANCZOS)
    t = Image.new("RGB", (1024, 1024), "white"); t.paste(crop, (G + (C - crop.width) // 2, G + (C - crop.height) // 2)); p = f"{HERE}/inputs/template_{s}.png"; t.save(p); return p
def ledger():
    L = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; return L, round(sum(x["usd"] for x in L), 4)
def book(subj, model, usd, tag, kind):
    L, tot = ledger()
    if tot + usd > CAP + 1e-9: raise SystemExit(f"CAP: round-13 spent {tot:.4f} + {usd} > {CAP}")
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "round": 13, "kind": kind, "subject": subj, "model": model, "usd": usd, "cum_usd": round(tot + usd, 4), "tag": tag, "status": "sent"}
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
        print("OK", tag, im.get("width"), im.get("height"), flush=True); return out
    except Exception as e:
        note(tag, status=f"fail {type(e).__name__}: {str(e)[:160]}"); print("FAIL", tag, type(e).__name__, str(e)[:200], flush=True); return None
def sheet(s):
    tp = make_template(s); fr = f"{HERE}/inputs/{s}_front_1024.png"
    return call(s, NB2, NB2_USD, f"o5_{s}", "sheet", {"prompt": G11.sheet_prompt(HINT[s]), "image_urls": [up(fr), up(tp)], "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o5_{s}.png")
def qwen_side(s):
    fr = f"{HERE}/inputs/{s}_front_1024.png"
    return call(s, QWEN, QWEN_USD, f"o1_{s}_right", "qwen-side", {"image_urls": [up(fr)], "horizontal_angle": 90, "vertical_angle": 0, "zoom": 5, "image_size": {"width": 1024, "height": 1024},
                "additional_prompt": "orthographic view, flat even lighting, no shadows, pure white background", "output_format": "png", "num_images": 1}, f"{HERE}/raw/o1_{s}_right.png")
if __name__ == "__main__":
    op = sys.argv[1]
    for s in sys.argv[2:]:
        {"front": make_front, "template": make_template, "sheet": sheet, "qwen": qwen_side}[op](s)
    print("round-13 ledger total", ledger()[1])
