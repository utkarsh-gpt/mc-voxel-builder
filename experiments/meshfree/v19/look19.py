#!/usr/bin/env python3
"""round 20: the LOOK. One Sonnet call per build (claude CLI, subscription; booked in v18/llm_ledger.jsonl) that sees the
photo, the sheet made from it and the finished model, and answers in lines:
    P|panel|what is wrong|what it should show      a drawing that contradicts the photo or the other drawings (shape only)
    M|importance|where|what                        what the model lacks or gets wrong against the photo, most important first
    Q|score                                        1-10: how well the model reads as the building in the photo
The free checks (valid19) run first; what they found about the sheet is given to the call, which names the panel at fault.

    python look19.py <subjects>      -> v19/look19.json (cached per subject and model file: a rebuilt model is looked at again)"""
import sys, os, json, re, time, base64, io, hashlib, subprocess
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); AZ = (35, 125, 215, 305)
PROMPT = """You are checking a Minecraft block model of a building against the photo it was made from.
Image 1: the photo (the only real evidence).
Image 2: a sheet of four orthographic drawings made from the photo: top-left FRONT, top-right RIGHT side (the front points left), bottom-left BACK, bottom-right TOP plan (front edge at the bottom).
Image 3: the block model built from that sheet, seen from four corners.
{hint}
Write only lines of these three kinds, nothing else.

P|panel|what is wrong|what it should show
- panel is front, right, back or top. Write a P line ONLY when a drawing contradicts the photo or the other three drawings about the building's SHAPE: a part drawn on the wrong side, a part that hides something the other drawings show in front of it, an invented or missing wing, a wrong outline. Not style, colour or small detail. No P line when the sheet is consistent. At most 2.
- "what it should show": one sentence a draughtsman could follow to redraw that one panel.

M|importance|where|what
- what a person comparing the model with the photo would say is missing or wrong, most important first, at most 8. importance: 3 (changes what the building is), 2 (clearly visible), 1 (minor). where: a few words. what: one short sentence.

Q|score
- one line: a whole number 1 to 10, how well the model reads as the building in the photo (10 = unmistakable and detailed, 5 = right mass but flat or wrong colours, 1 = unrecognisable)."""
def _png(im, side):
    im = im.convert("RGB"); k = min(1.0, side / max(im.size))
    if k < 1: im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def corners(model_path, size=460):
    import render21; MR = render21.mr()
    im = Image.new("RGB", (2 * size, 2 * size), "white")
    for k, az in enumerate(AZ):
        pic, _ = MR.render(model_path, azim=az, elev=22, size=size); im.paste(pic.resize((size, size)), ((k % 2) * size, (k // 2) * size))
    return im
def parse(txt):
    P, M, q = [], [], None
    for l in txt.splitlines():
        c = [x.strip() for x in l.strip().split("|")]
        if c[0] == "P" and len(c) >= 4 and c[1].lower() in ("front", "right", "back", "top"): P.append(dict(panel=c[1].lower(), wrong=c[2], should=c[3]))
        elif c[0] == "M" and len(c) >= 4: M.append(dict(importance=int(re.sub(r"\D", "", c[1]) or 1), where=c[2], what=c[3]))
        elif c[0] == "Q" and len(c) >= 2 and re.search(r"\d+", c[1]): q = int(re.search(r"\d+", c[1]).group(0))
    return P, M, q
def look(subject, photo, sheet, model_path, valid=None, model="sonnet", effort="low"):
    import mass18
    op = f"{HERE}/look19.json"; out = json.load(open(op)) if os.path.exists(op) else {}; key = hashlib.md5(open(model_path, "rb").read()).hexdigest()[:12]
    if out.get(subject, {}).get("model_md5") == key: return out[subject]
    if os.environ.get("M18_OFFLINE"): return None
    hint = ""; sh = ((valid or {}).get("checks") or {}).get("sheet") or {}
    if sh and not sh.get("pass", True) and sh.get("pair"):
        a, b = sh["pair"].split("+"); hint = (f"\nA measurement on the model found that the {a.upper()} and {b.upper()} drawings disagree: on {100 * sh['value']:.0f}% of the surface that both of them see, "
                                              "they draw different materials. One of the two is wrong there; use the TOP plan, the other drawings and the photo to decide which, and write its P line.\n")
    content = []
    for t, im, side in (("Image 1, the photo:", Image.open(photo), 1000), ("Image 2, the sheet:", Image.open(sheet), 1024), ("Image 3, the model:", corners(model_path), 920)):
        content += [{"type": "text", "text": t}, {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _png(im, side)}}]
    content.append({"type": "text", "text": PROMPT.format(hint=hint)}); t0 = time.time()
    r = subprocess.run([mass18.F17._claude(), "-p", "--model", model, "--effort", effort, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--tools", "",
                        "--system-prompt", "You compare a block model with a photo and answer exactly in the line format asked, with no other text.", "--disable-slash-commands", "--strict-mcp-config", "--no-session-persistence"],
                       input=json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n", capture_output=True, text=True, encoding="utf-8", timeout=900)
    res = None
    for l in r.stdout.splitlines():
        try: e = json.loads(l)
        except Exception: continue
        if e.get("type") == "result": res = e
    if not res: raise RuntimeError("claude CLI failed: " + (r.stderr or r.stdout or "no output")[-400:])
    txt = res.get("result", "") or ""; u = res.get("usage") or {}; usd = float(res.get("total_cost_usd") or 0)
    tin = int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0)); tout = int(u.get("output_tokens", 0))
    row = {"subject": subject, "kind": "look", "model": model, "effort": effort, "usd": usd, "tokens_in": tin, "tokens_out": tout, "seconds": round(time.time() - t0, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(f"{mass18.HERE}/llm_ledger.jsonl", "a") as fh: fh.write(json.dumps(row) + "\n")
    P, M, q = parse(txt); out[subject] = dict(row, model_md5=key, panels=P, model_issues=M, score=q, hinted=bool(hint), reply=txt); json.dump(out, open(op, "w"), indent=1); return out[subject]
if __name__ == "__main__":
    import new19
    subs = sys.argv[1:] or list(new19.SUBJ); new19._build_env(subs); R = json.load(open(f"{HERE}/run19.json")); VR = json.load(open(f"{HERE}/valid19.json")) if os.path.exists(f"{HERE}/valid19.json") else {}
    for s in subs:
        o = look(s, f"{HERE}/inputs/{s}_photo.jpg", f"{HERE}/raw/o5_{s}.png", f"{new19.E}/{R[f'M18_{s}']['model']}", VR.get(s))
        print(s, "usd", round(o["usd"], 4), "tokens", o["tokens_in"], o["tokens_out"], "score", o["score"], flush=True)
        for p in o["panels"]: print("   P", p, flush=True)
        for m in o["model_issues"]: print("   M", m["importance"], m["where"], "|", m["what"], flush=True)
