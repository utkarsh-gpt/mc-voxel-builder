"""v4 parts skeleton: LLM primitives list from ONE composite image of the drawings (v3 composite) -> cached JSON.
Sources: 'opus' / 'sonnet2' = round-2 cached calls (4 separate images); 'haiku' / 'sonnet' = new composite calls."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import os, sys, json, re, math, subprocess
from PIL import Image
sys.path.insert(0, f"{MFROOT}/v2"); sys.path.insert(0, f"{MFROOT}/v3")
import lib
V4 = f"{MFROOT}/v4"
PRICE = {"haiku": (0.10, 0.50), "sonnet": (2.00, 10.00)}
PROMPT = """The image at {img} shows orthographic drawings of ONE object ({views}), each cropped exactly to the object (red box =
bounding box). Each panel caption says which way its horizontal axis runs. Design a Minecraft voxel model of it from simple solid
primitives in BLOCK coordinates. Bounding box: W={W} (x, left->right as seen in the FRONT view), H={H} (y, up), D={D} (z, back->front;
z={D} is the front face). Origin (0,0,0) = back-left-bottom corner. 1 unit = 1 block. Measure proportions from the panels (the red
quarter ticks help). Some panels may be perspective/angled; trust the flat ones.
Primitive types (floats, blocks):
 {{"type":"box","min":[x0,y0,z0],"max":[x1,y1,z1]}}
 {{"type":"cylinder","center":[cx,cz],"radius":r,"y0":a,"y1":b}}            (vertical)
 {{"type":"cylinder_x","center":[cy,cz],"radius":r,"x0":a,"x1":b}}          (horizontal along x, e.g. wheels)
 {{"type":"cone","center":[cx,cz],"radius":r,"y0":a,"y1":b}}                (apex at y1)
 {{"type":"pyramid","min":[x0,z0],"max":[x1,z1],"y0":a,"y1":b}}             (rect base, apex at y1)
 {{"type":"gable","min":[x0,z0],"max":[x1,z1],"y0":a,"y1":b,"ridge":"x" or "z"}}  (triangular roof prism)
 {{"type":"ellipsoid","center":[cx,cy,cz],"radii":[rx,ry,rz]}}
Every primitive has "name", "role" (wall, roof, window, door, trim, detail, ground) and "colour" ("#rrggbb" as drawn).
"op":"subtract" carves (courtyards, arches, gaps), applied after all solids. Windows/doors: thin boxes (0.5-1 deep) in the facade.
Include thin parts (tails, ears, spires, chimneys, poles, held objects). 15-50 primitives.
Reply with ONLY JSON: {{"notes":"<one sentence>","parts":[...]}}"""

def ask(subj, W, H, D, model):
    if model == "opus": return json.load(open(f"{lib.V2}/cache/parts_{subj}.json")) | {"source": "r2 cache (Opus, 4 images)"}
    if model == "sonnet2":
        p = f"{lib.V2}/cache/parts_sonnet_{subj}.json"
        return (json.load(open(p)) | {"source": "r2 cache (Sonnet, 4 images)"}) if os.path.exists(p) else None
    cp = f"{V4}/cache/parts_{model}_{subj}.json"
    if os.path.exists(cp): return json.load(open(cp))
    img = f"{MFROOT}/v3/cache/{subj}_composite.png"
    if not os.path.exists(img):
        import hints; V = {v: lib.load_view(p) for v, p in lib.SUBJECTS[subj]["views"].items()}; hints.composite(subj, V)
    views = ", ".join(lib.SUBJECTS[subj]["views"])
    prompt = PROMPT.format(img=f"(read it with the Read tool at {img})", views=views, W=W, H=H, D=D)
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", prompt, "--allowedTools", "Read", "--add-dir", os.path.dirname(img)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd="/tmp")
    env = json.loads(r.stdout); txt = env.get("result", "") or ""
    m = re.search(r"\{.*\}", txt, re.S)
    try: spec = json.loads(m.group(0))
    except Exception: spec = {"parts": [], "error": "unparsable"}
    usage = env.get("usage", {}); out_tok = int(usage.get("output_tokens") or 0)
    w, h = Image.open(img).size; s = min(1.0, 1568 / max(w, h), math.sqrt(1.15e6 / (w * h)))
    img_tok = math.ceil((w * s) * (h * s) / 750); txt_tok = math.ceil(len(prompt) / 3.5) + 20
    # direct-API output estimate: the JSON itself (~3.5 chars/token); CLI output tokens also include thinking/tool turns
    json_tok = math.ceil(len(m.group(0) if m else txt) / 3.5)
    pin, pout = PRICE[model]
    out = {"spec": spec, "raw": txt[:20000], "llm_usd": float(env.get("total_cost_usd") or 0), "cli_usage": usage, "dims": [W, H, D],
           "source": f"v4 composite ({model})",
           "prod_est": {"image_tokens": img_tok, "text_tokens": txt_tok, "cli_output_tokens": out_tok, "json_tokens": json_tok,
                        "usd_cli_output": round((img_tok + txt_tok) * pin / 1e6 + out_tok * pout / 1e6, 5),
                        "usd_json_only": round((img_tok + txt_tok) * pin / 1e6 + json_tok * pout / 1e6, 5)}}
    json.dump(out, open(cp, "w"), indent=1); return out
