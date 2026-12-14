"""round 31 P1 SITE (switch N31_SITE, default OFF while testing): a subject-type sheet prompt. Rules written 2026-12-14 BEFORE any
sheet was drawn with them.

Why: new19.photo_prompt asks for "that ONE object alone" and "leave out everything that is not the object ... ground ...". For a
subject that IS a stretch of a long structure or a group laid out on its ground, that throws the subject away: the Great Wall
sheet (wonders/sheets/o5_great_wall_sheet.png) draws only the watchtower, the wall it stands on is gone. (Machu Picchu's sheet
kept its terraces anyway; it is redrawn only if the decision below says "site", like any other subject.)

S1 decision, before the sheet, from the subject's one-line description only (the only per-subject input; no subject names in
   code): one small cached Sonnet text call (claude CLI, effort low), reply "S|object|why" or "S|site|why":
   object = one free-standing thing: a building, statue, monument, pyramid, vehicle, animal, a facade.
   site   = a stretch of a long structure (a wall, rampart, aqueduct, bridge) or several structures laid out on terraces, a
            hillside or a platform, where the run of the structure or the ground it is built on is part of what is described.
   Cached in v31/cache/site31_<sha of the description>.json; logged to v18/llm_ledger.jsonl; budget30.check first.
S2 prompt: "object" -> new19's prompt unchanged (byte-identical). "site" -> two sentences of it change:
   "of that ONE object alone" -> "of that subject as described: the structure together with the ground and terraces it is
   built on where the description makes them part of it (for a long wall: a straight stretch of the wall with the towers the
   description names; for terraces: the terraces as steps)";
   the leave-out sentence -> "Leave out everything the description does not name: trees, plants, people, cars, street
   furniture, flag poles, signs, sky, distant mountains and hills behind it, other buildings."
   Every other sentence (four panels, same scale, zero perspective, style) is unchanged.
S3 scope of the test: the decision is run for the 12 photo subjects (5 photo builds + 7 Wonders); every "site" subject is
   redrawn (wonders sheet cache moved to v31/cache/p1_backup/ first) and rebuilt with all defaults; "object" subjects are not
   redrawn (their prompt is byte-identical). Spend cap for the test: $0.36 at the booking estimates (owner approved P1 ~$0.26).
   Report: decisions, before/after sheets, before/after builds; owner judges by eye. Default off unless the owner picks it.
DECISIONS (2026-12-14, v31/p1_decisions.json, before any sheet): site = great_wall, machu_picchu; object = the other 10 (robarts,
   UC, St James, Mississauga, cathedral, Petra, Christ, Chichen Itza, Colosseum, Taj). Cost $0.0098-0.0102 per call ($0.12 for 12,
   4x the estimate: the CLI's fixed overhead), i.e. +$0.01 per new build. With the $0.36 cap: Great Wall redrawn first (~$0.16
   -> ~$0.28 total); Machu Picchu (~$0.14 more, ~$0.42 total) waits for the owner: its current sheet already draws the terraces."""
import os, sys, re, json, time, hashlib, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
MAX_USD = 0.02
SYSTEM = "You classify a building subject from a one-line description. Reply with exactly one line and nothing else."
PROMPT = """A photo of this subject will be drawn as an architectural model and built in Minecraft blocks:
"{h}"
Is the subject ONE free-standing thing, or a SITE? Reply with exactly one line:
S|<type>|<a few words why>
where <type> is one of:
object - one free-standing thing: a building, statue, monument, pyramid, vehicle, animal, or a facade
site - a stretch of a long structure (a wall, rampart, aqueduct, bridge) or several structures laid out on terraces, a hillside or a platform, where the run of the structure or the ground it is built on is part of what is described"""
ONE = "of that ONE object alone,"
ONE_SITE = ("of that subject as described: the structure together with the ground and terraces it is built on where the description makes them "
            "part of it (for a long wall: a straight stretch of the wall with the towers the description names; for terraces: the terraces as steps),")
LEAVE = "Leave out everything that is not the object: trees, plants, people, cars, street furniture, flag poles, signs, sky, ground, roads, other buildings."
LEAVE_SITE = "Leave out everything the description does not name: trees, plants, people, cars, street furniture, flag poles, signs, sky, distant mountains and hills behind it, other buildings."


def on(): return os.environ.get("N31_SITE", "").strip().lower() not in ("", "0", "false", "off", "no")


def _claude():
    sys.path.insert(0, f"{E}/v17"); sys.path.insert(0, f"{E}/v2")
    import feat17 as F17; return F17._claude()


def decide(h):
    key = hashlib.sha1(h.encode("utf-8")).hexdigest()[:12]; cp = f"{HERE}/cache/site31_{key}.json"
    if os.path.exists(cp): return json.load(open(cp))
    if os.environ.get("N31_SITE_OFFLINE"): raise RuntimeError(f"site31: no cached decision for {h[:60]!r} (N31_SITE_OFFLINE=1)")
    sys.path.insert(0, f"{E}/v30"); import budget30; budget30.check(MAX_USD, "site31")
    t0 = time.time()
    r = subprocess.run([_claude(), "-p", "--model", "sonnet", "--effort", "low", "--input-format", "stream-json", "--output-format", "stream-json",
                        "--verbose", "--tools", "", "--system-prompt", SYSTEM, "--disable-slash-commands", "--strict-mcp-config", "--no-session-persistence"],
                       input=json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": PROMPT.format(h=h)}]}}) + "\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=600)
    res = None
    for l in r.stdout.splitlines():
        try: e = json.loads(l)
        except Exception: continue
        if e.get("type") == "result": res = e
    if not res: raise RuntimeError("site31: claude CLI failed: " + (r.stderr or r.stdout or "no output")[-400:])
    txt = (res.get("result") or "").strip(); usd = float(res.get("total_cost_usd") or 0); u = res.get("usage") or {}
    row = {"subject": f"site31:{key}", "model": "sonnet", "effort": "low", "usd": usd, "tag": "site31",
           "tokens_in": int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0)),
           "tokens_out": int(u.get("output_tokens", 0)), "seconds": round(time.time() - t0, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(f"{E}/v18/llm_ledger.jsonl", "a") as fh: fh.write(json.dumps(row) + "\n")
    m = re.search(r"S\s*\|\s*(object|site)\s*\|?\s*(.*)", txt, re.I)
    out = dict(row, description=h, type=m.group(1).lower() if m else "object", reason=(m.group(2).strip() if m else ""), parsed=bool(m), reply=txt[:300])
    os.makedirs(os.path.dirname(cp), exist_ok=True); json.dump(out, open(cp, "w"), indent=1)
    print("SITE31", out["type"], f"${usd:.4f}", out["reason"], flush=True)
    if usd > MAX_USD: raise SystemExit(f"site31: cost ${usd:.4f} > ${MAX_USD} -> stopped")
    return out


def prompt(h, base):
    """base = new19's prompt for h; returned unchanged for an object"""
    if decide(h)["type"] != "site": return base
    assert ONE in base and LEAVE in base, "site31: new19's prompt changed; the rule must be re-registered"
    return base.replace(ONE, ONE_SITE).replace(LEAVE, LEAVE_SITE)


def install(new19):
    if getattr(new19, "_site31", False) or not on(): return
    new19._site31 = True; p0 = new19.photo_prompt
    new19.photo_prompt = lambda h: prompt(h, p0(h))
