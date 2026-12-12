"""round 31 H2: what is the INSIDE of this build? One small Sonnet call per build on the same panels the parts list is read from
(cached per sheet, like the list). Switch N31_KIND (default ON since 2026-12-12 by the owner; N31_KIND=0 off); N31_KIND_OFFLINE=1 = cache only, never call.
Rules written 2026-12-12 BEFORE any call was made (owner approved up to $0.50 for the 20 test builds).
  answer   exactly one line "T|<type>|<reason>", type one of:
           hollow     a building or vehicle with rooms, a hall or a cabin inside
           bowl       an open-topped arena / amphitheatre / stadium: a ring of walls around a sunken open area with seating
           courtyard  a building wrapped around an open-air yard, open to the sky
           solid      not meant to be entered: statue, figure, animal, monument, pyramid or stepped platform, wall or rampart,
                      rock or cliff carving, terrain
           an unparseable reply = "hollow" (today's behaviour with OPEN on), reported.
  use      OPEN (open31) runs only when the type is hollow, bowl or courtyard; solid -> doors and arches stay closed.
           bowl / courtyard are read by H3 (not built yet).
  money    budget30.check($0.03) before every call (round-30 $2.00 cap); the row goes to v18/llm_ledger.jsonl (tag kind31); a call
           that costs more than $0.03 stops the run (owner: stop if above $0.03 a build).
  cache    v31/cache/kind31_<subject>.json, keyed by the same sheet key as the parts list (mass18._sheet_key of the panels)."""
import os, sys, json, re, time, base64, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
TYPES = ("hollow", "bowl", "courtyard", "solid"); MAX_USD = 0.03; LAST = {}
SYSTEM = "You classify drawings of one object. Reply with exactly one line and nothing else."
PROMPT = """The images are orthographic drawings ({panels}) of ONE object that will be built in Minecraft blocks at real size.
What is its inside? Reply with exactly one line:
T|<type>|<a few words why>
where <type> is one of:
hollow - a building or vehicle with rooms, a hall or a cabin inside
bowl - an open-topped arena, amphitheatre or stadium: a ring of walls around a sunken open area with seating
courtyard - a building wrapped around an open-air yard that is open to the sky
solid - not meant to be entered: a statue, figure, animal, monument, pyramid or stepped platform, a wall or rampart, a rock or cliff carving, terrain"""

def on(): return os.environ.get("N31_KIND", "1").strip().lower() not in ("", "0", "false", "off", "no")   # default ON since 2026-12-12 (owner)

def get(mass18, subject, views):
    import feat17 as F17
    cp = f"{HERE}/cache/kind31_{subject}.json"; key = mass18._sheet_key(views)
    if os.path.exists(cp):
        c = json.load(open(cp))
        if c.get("sheet_key") == key: LAST.update(subject=subject, type=c["type"]); return c
    if os.environ.get("N31_KIND_OFFLINE"): raise RuntimeError(f"kind31: no cached answer for {subject} (N31_KIND_OFFLINE=1)")
    sys.path.insert(0, f"{E}/v30"); import budget30; budget30.check(MAX_USD, f"kind31 {subject}")
    pn = F17.panels(subject, views); content = []
    for v, p in pn.items():
        content += [{"type": "text", "text": f"{v} panel:"}, {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": base64.b64encode(open(p, "rb").read()).decode()}}]
    content.append({"type": "text", "text": PROMPT.format(panels=", ".join(pn))}); t0 = time.time()
    r = subprocess.run([F17._claude(), "-p", "--model", "sonnet", "--effort", "low", "--input-format", "stream-json", "--output-format", "stream-json",
                        "--verbose", "--tools", "", "--system-prompt", SYSTEM, "--disable-slash-commands", "--strict-mcp-config", "--no-session-persistence"],
                       input=json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n", capture_output=True, text=True, encoding="utf-8", timeout=600)
    res = None
    for l in r.stdout.splitlines():
        try: e = json.loads(l)
        except Exception: continue
        if e.get("type") == "result": res = e
    if not res: raise RuntimeError("kind31: claude CLI failed: " + (r.stderr or r.stdout or "no output")[-400:])
    txt = (res.get("result") or "").strip(); usd = float(res.get("total_cost_usd") or 0); u = res.get("usage") or {}
    row = {"subject": subject, "model": "sonnet", "effort": "low", "usd": usd, "tag": "kind31", "tokens_in": int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0)),
           "tokens_out": int(u.get("output_tokens", 0)), "seconds": round(time.time() - t0, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(f"{E}/v18/llm_ledger.jsonl", "a") as fh: fh.write(json.dumps(row) + "\n")
    m = re.search(r"T\s*\|\s*(hollow|bowl|courtyard|solid)\s*\|?\s*(.*)", txt, re.I)
    out = dict(row, type=m.group(1).lower() if m else "hollow", reason=(m.group(2).strip() if m else ""), parsed=bool(m), reply=txt[:300], sheet_key=key, panels=list(pn))
    os.makedirs(os.path.dirname(cp), exist_ok=True); json.dump(out, open(cp, "w"), indent=1)
    print("KIND31", subject, out["type"], f"${usd:.4f}", out["reason"], flush=True); LAST.update(subject=subject, type=out["type"])
    if usd > MAX_USD: raise SystemExit(f"kind31: {subject} cost ${usd:.4f} > ${MAX_USD} -> stopped (owner rule)")
    return out

def install(mass18):
    if getattr(mass18, "_kind31", False) or not on(): return
    mass18._kind31 = True; a0 = mass18.ask
    def ask(subject, views, *a, **k):
        lst = a0(subject, views, *a, **k); get(mass18, subject, views); return lst
    mass18.ask = ask
