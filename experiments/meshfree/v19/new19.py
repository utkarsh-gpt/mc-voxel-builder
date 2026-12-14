#!/usr/bin/env python3
"""round 19: NEW subjects straight from one photo (no existing drawings, no Tripo base).

    python new19.py sheet <subjects>     PAID: one Nano Banana 2 call per subject ($0.08): photo -> 2x2 sheet
                                         (front | right / back | top). Booked in v19/fal_ledger.jsonl BEFORE the request;
                                         hard cap N19_FAL_CAP (default 0.48). Needs FAL_KEY in the environment.
    python new19.py split <subjects>     free: cut the sheet into panels (v8/sheet/split8.py checks)
    python new19.py build <subjects>     panel selection (v14 rules) -> list call (claude CLI, cached) -> N16 and M18 builds
    python new19.py show  <subjects>     v19/renders/<subject>.png: photo | sheet | N16 | M18

Difference from rounds 11-13: those pasted an existing front DRAWING into the sheet. Here the photo is the only input, so
the sheet's own front panel is the anchor (it plays the part of "the user's front" in the selection rules)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json, time, urllib.request
from PIL import Image
E = MFROOT; HERE = f"{E}/v19"; LEDGER = f"{HERE}/fal_ledger.jsonl"; CAP = float(os.environ.get("N19_FAL_CAP", "2.40")); SH = f"{HERE}/sheets"   # round 30: CAP = 0.40 booked + the $2.00 round-30 cap (v30/budget30.py is the real limit)
for d in ("inputs", "raw", "sheets", "views", "renders"): os.makedirs(f"{HERE}/{d}", exist_ok=True)
NB2 = "fal-ai/nano-banana-2/edit"; NB2_USD = 0.08
# subject -> (photo in v19/inputs, what the photo shows)
SUBJ = {"robarts": ("robarts.jpg", "a large brutalist concrete library building (Robarts Library, University of Toronto)"),
        "university_college": ("university_college.png", "a Romanesque Revival stone university building with a central tower (University College, University of Toronto)"),
        "st_james": ("st_james.jpg", "a small Gothic Revival stone chapel with steep slate roofs, cross gables, a timber entrance porch, a chimney and a tall copper broach spire on a square stone tower (Chapel of St. James-the-Less, Toronto)"),
        "mississauga_ss": ("mississauga_ss.png", "a modern brick secondary school building with the large white air-supported sports dome that stands right behind it (school and dome together are the one object)")}
if _os.path.isfile(f"{E}/v24/subj24.py"): sys.path.insert(0, f"{E}/v24"); import subj24; subj24.register(SUBJ)      # round 24: new subject + prompt variants (names only)
STYLE = ("Flat albedo colours, evenly lit from all directions: no cast shadows, no ground shadow, no gradients, no highlights. Pure white background; no ground plane, frames, borders, grid lines, captions, text or labels. "
         "One object per cell, fully visible, centred, at least 10% margin. Keep thin parts (chimneys, spires, towers, poles) at true proportions.")
def photo_prompt(h):
    return (f"Image 1 is a photo of {h}. Draw a 2x2 sheet of four orthographic drawings of that ONE object alone, as a clean architectural model with its true colours and its windows, doors and roofs drawn. "
            "Leave out everything that is not the object: trees, plants, people, cars, street furniture, flag poles, signs, sky, ground, roads, other buildings.\n"
            "All four cells are drawn at EXACTLY the same scale: the object is the same height in every elevation (within 3%) and stands on the same ground line height in every cell.\n\n"
            "ONE FACE PER PANEL. Each cell shows exactly one face of the object and nothing else. Never repeat another cell's drawing.\n"
            "- TOP-LEFT = FRONT elevation. Camera level with the ground, looking straight at the main face the photo shows.\n"
            "- TOP-RIGHT = RIGHT SIDE elevation. Camera level with the ground, on the object's right, looking at its right wall. The object's front points to the LEFT edge of the cell. The front face must NOT be visible here.\n"
            "- BOTTOM-LEFT = BACK elevation. Camera level with the ground, behind the object, looking at its rear face. Its outline is the mirror image of the front's outline.\n"
            "- BOTTOM-RIGHT = TOP PLAN. Camera directly above, looking straight down. The front edge of the object is at the BOTTOM of the cell. Its width equals the front's width; its depth equals the right side's width. Show only roofs/tops; no walls visible, not a 3/4 view.\n\n"
            "ZERO perspective: no vanishing points, no camera tilt, parallel lines stay parallel, the bottom edge of every elevation is one flat horizontal line.\n" + STYLE)
sys.path.insert(0, f"{E}/v31"); import site31; site31.install(sys.modules[__name__])   # round 31 P1 subject-type sheet prompt (default OFF, N31_SITE=1 on)
def ledger():
    L = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; return L, round(sum(x["usd"] for x in L), 4)
BUILD_FAL_CAP = 0.16     # per build: the sheet and at most ONE panel redraw (Utkarsh, 2026-12-08: redraw automatically, whole build <= $0.25)
def book(subj, tag, kind="sheet-from-photo"):
    L, tot = ledger(); mine = sum(x["usd"] for x in L if x["subject"] == subj)
    sys.path.insert(0, f"{E}/v30"); import budget30; budget30.check(NB2_USD, f"{kind} {subj}")   # round 30: $2.00 cap over the round
    if tot + NB2_USD > CAP + 1e-9: raise SystemExit(f"CAP: round-19 spent {tot:.4f} + {NB2_USD} > {CAP}")
    if mine + NB2_USD > BUILD_FAL_CAP + 1e-9: raise SystemExit(f"BUILD CAP: {subj} spent {mine:.2f} on fal + {NB2_USD} > {BUILD_FAL_CAP}")
    open(LEDGER, "a").write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "round": 19, "kind": kind, "subject": subj, "model": NB2, "usd": NB2_USD,
                                        "cum_usd": round(tot + NB2_USD, 4), "tag": tag, "status": "sent"}) + "\n")
def note(tag, **kw):
    L, _ = ledger()
    for r in L:
        if r["tag"] == tag: r.update(kw)
    open(LEDGER, "w").write("".join(json.dumps(r) + "\n" for r in L))
def photo(s):
    """the photo as sent: RGB, longest side at most 1600 px"""
    src = f"{HERE}/inputs/{SUBJ[s][0]}"; im = Image.open(src).convert("RGB"); k = min(1.0, 1600 / max(im.size))
    if k < 1: im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    p = f"{HERE}/inputs/{s}_photo.jpg"; im.save(p, quality=92); return p
def sheet(s, tag=None):
    import fal_client
    tag = tag or f"o5_{s}"; out = f"{HERE}/raw/{tag}.png"
    if os.path.exists(out): print("exists", out); return out
    cli = fal_client.SyncClient(key=os.environ["FAL_KEY"]); url = cli.upload_file(photo(s)); book(s, tag)
    return _submit_wait(cli, {"prompt": photo_prompt(SUBJ[s][1]), "image_urls": [url], "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1}, tag, out)
FAL_WAIT = float(os.environ.get("N19_FAL_WAIT", "480"))           # round 30 B2: seconds to wait for one NB2 job (two hung 16-22 min)
def _submit_wait(cli, args, tag, out, wait=None):
    """submit one NB2 job, write its request id to the ledger at once, poll with a time limit and download the image. On a time-out
    the job stays in fal's queue and `python new19.py fetch <tag>` collects it later for $0 (round 30 B2, from wonders.sheet_tracked;
    before, h.get() blocked with no limit and a hung job lost its id)."""
    try:
        h = cli.submit(NB2, arguments=args); rid = getattr(h, "request_id", None); note(tag, request_id=rid); print("submitted", tag, rid, flush=True)
    except Exception as e:
        note(tag, status=f"fail {type(e).__name__}: {str(e)[:160]}"); print("FAIL", tag, type(e).__name__, str(e)[:200], flush=True); return None
    return _collect(cli, tag, rid, out, FAL_WAIT if wait is None else wait)
def _collect(cli, tag, rid, out, wait):
    import fal_client
    t0 = time.time(); last = None
    while True:
        try:
            st = cli.status(NB2, rid); name = type(st).__name__
            if name != last: print("  status", tag, name, round(time.time() - t0), "s", flush=True); last = name
            if isinstance(st, fal_client.Completed):
                res = cli.result(NB2, rid); im = res["images"][0]; urllib.request.urlretrieve(im["url"], out)
                note(tag, status="ok", out_w=im.get("width"), out_h=im.get("height")); print("OK", tag, im.get("width"), im.get("height"), round(time.time() - t0), "s", flush=True); return out
        except Exception as e:
            note(tag, status=f"fail {type(e).__name__}: {str(e)[:160]}"); print("FAIL", tag, type(e).__name__, str(e)[:200], flush=True); return None
        if time.time() - t0 >= wait: break
        time.sleep(5)
    note(tag, status=f"timeout {wait:.0f}s, last status {last}"); print("TIMEOUT", tag, last, "- collect later with: python new19.py fetch", tag, flush=True); return None
def fetch(tag):
    """$0: collect a timed-out job by the request id saved in the ledger (raw/<tag>.png; a redraw tag ends in _r1)"""
    import fal_client
    L, _ = ledger(); rid = next((r.get("request_id") for r in reversed(L) if r["tag"] == tag and r.get("request_id")), None)
    if not rid: print("no request id for", tag); return None
    return _collect(fal_client.SyncClient(key=os.environ["FAL_KEY"]), tag, rid, f"{HERE}/raw/{tag}.png", 30)

CELL = {"front": (0, 0), "right": (0, 1), "back": (1, 0), "top": (1, 1)}       # (row, column) of each drawing in the 2x2 sheet
SEEN_FROM = {"back": "from behind the object (the plan's top edge is the back; what is on the plan's RIGHT appears on the LEFT of this drawing)",
             "right": "from the object's right (the plan's right edge faces the camera; the plan's bottom edge, the front, appears on the LEFT of this drawing)",
             "left": "from the object's left (the plan's left edge faces the camera; the front appears on the RIGHT of this drawing)"}
def redraw_prompt(h, panel, keep):
    P, K = panel.upper(), keep.upper()
    return (f"Image 1 is a photo of {h}. Image 2 is a 2x2 sheet of orthographic drawings of that object: top-left FRONT, top-right RIGHT SIDE, bottom-left BACK, bottom-right TOP PLAN (front edge at the bottom).\n"
            f"The {P} drawing is WRONG: it contradicts the {K} drawing and the TOP PLAN about which parts stand where and what they are made of. The other three drawings are correct.\n"
            f"Draw the sheet again with ONLY the {P} drawing corrected. Work it out from the TOP PLAN: look at the object {SEEN_FROM.get(panel, 'from that side')}. "
            f"Every part keeps the height, shape and material it has in the {K} and FRONT drawings. A part is drawn in front of another only where the plan puts it nearer the camera; "
            f"a part that reaches the ground in the {K} drawing on the side this camera sees reaches the ground here too. Same scale, same ground line, same drawing style as the other cells.\n"
            "Keep the other three cells exactly as they are in image 2, in the same places.\n" + STYLE)
def redraw(s, panel, keep):
    """PAID ($0.08): one panel of the sheet drawn again. The new sheet's cell for that panel replaces the old one; the other
    three cells stay as they were (the old sheet is kept as raw/<tag>_v0.png, the model's answer as raw/<tag>_r1.png)."""
    import fal_client, shutil
    tag = f"o5_{s}"; cur = f"{HERE}/raw/{tag}.png"; new = f"{HERE}/raw/{tag}_r1.png"
    if not os.path.exists(new):
        cli = fal_client.SyncClient(key=os.environ["FAL_KEY"]); urls = [cli.upload_file(photo(s)), cli.upload_file(cur)]; book(s, tag + "_r1", f"redraw-{panel}")
        if not _submit_wait(cli, {"prompt": redraw_prompt(SUBJ[s][1], panel, keep), "image_urls": urls, "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1}, tag + "_r1", new): return None
    if not os.path.exists(f"{HERE}/raw/{tag}_v0.png"): shutil.copy(cur, f"{HERE}/raw/{tag}_v0.png")
    old = Image.open(f"{HERE}/raw/{tag}_v0.png").convert("RGB"); nw = Image.open(new).convert("RGB").resize(old.size, Image.LANCZOS); r, c = CELL[panel]; w, h_ = old.size
    box = (c * w // 2, r * h_ // 2, (c + 1) * w // 2, (r + 1) * h_ // 2); old.paste(nw.crop(box), box[:2]); old.save(cur); print("redrawn", s, panel, "->", cur, flush=True); return cur

def _split_env():
    sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/v2"); sys.path.append(f"{E}/v7/sheet"); sys.path.insert(0, f"{E}/v8")
    import split8; split8.V7S = SH; split8.HERE = HERE; return split8
def split(subs):
    split8 = _split_env(); rp = f"{HERE}/split19_report.json"; allrep = json.load(open(rp)) if os.path.exists(rp) else {}
    for s in subs:
        tag = f"o5_{s}"; Image.open(f"{HERE}/raw/{tag}.png").convert("RGB").save(f"{SH}/{tag}_sheet.png")
        json.dump({"rows": 2, "cols": 2, "order": ["front", "right", "back", "top"]}, open(f"{SH}/{tag}_sheet.json", "w"))
        keep, rep, iso = split8.process(tag); allrep[tag] = {"views": keep, "iso": iso, "checks": rep}
        print(tag, "kept", rep["kept"], "dropped", rep["dropped"], "| cells:", rep["cells"], flush=True)
    json.dump(allrep, open(rp, "w"), indent=1)

REMOVED30 = ("N23_B", "N23_B2INK", "N23_B2PATCH", "N23_B2SMOOTH", "N23_B2MEAN", "N26_SHADE", "N26_LIT", "N26_WIN", "N29_SHADE", "N29_HUE", "N26_B1")   # round 30 W4: rejected switches, code removed
def _on31(k): return os.environ.get(k, "1").strip().lower() not in ("", "0", "false", "off", "no")   # round 30: switches made default ON by the owner
_ENV = {}                                                         # round 30 B1: the wrappers below are installed once per process
def _switches(): return tuple(sorted((k, v) for k, v in os.environ.items() if k[:1] == "N" and k[1:3].isdigit() and "_" in k))
def _build_env(subs):
    """the v14 selection and the round 18 builder, pointed at this round's panels. Safe to call more than once per process
    (round 30 B1): subjects are registered on every call, the stage wrappers are installed only on the first. Before round 30 a
    second call wrapped every stage again (relief19 shifted proud cells twice; IndexError on Petra)."""
    for v in ("v18", "v17", "v16", "v14"):
        if f"{E}/{v}" not in sys.path: sys.path.insert(0, f"{E}/{v}")
    import mass18, feat17, h16, hybrid14 as H14
    H13 = H14.H13; H11 = H13.H11; lib = mass18.lib; rep = json.load(open(f"{HERE}/split19_report.json"))
    H11.SPL.update(rep); H13.SPL9.update(rep); H11.V11 = HERE; H13.vdir = lambda tag: f"{HERE}/views/{tag}"; H14.NEW = tuple(H14.NEW) + tuple(q for q in subs if q not in H14.NEW); H14.HERE = HERE
    for s in subs:
        lib.SUBJECTS[s] = {"views": {"front": f"{HERE}/views/o5_{s}/front.png"}, "base": None, "ref": f"{HERE}/inputs/{SUBJ[s][0]}", "organic": False, "offline": True}
    if _ENV:
        if _ENV["sw"] != _switches(): raise RuntimeError(f"_build_env: switches changed inside one process ({dict(_ENV['sw'])} -> {dict(_switches())}); use a new process")
        return _ENV["out"]
    _ENV["sw"] = _switches(); _ENV["out"] = out = _install(mass18, feat17, h16, H14, lib); return out
def _install(mass18, feat17, h16, H14, lib):
    """the one-time stage wrappers of rounds 19-29 (see _build_env)"""
    if os.environ.get("N19_DEPTH", "cross") == "cross":          # round 19: depth relief calibrated across views (v19/depth19.py)
        sys.path.insert(0, HERE); import depth19; f = depth19.depth_carve(lib); TR = mass18.h15.TR
        def dc(*a, **k): o = f(*a, **k); TR["depth"] = o[0].copy(); dc.last = f.last; return o      # keeps the harness's stage trace
        lib.depth_carve = dc
    import mat19; mass18._cmp = mat19.wrap(mass18.v4b, mass18.CTX, mass18._cmp)      # round 20: colour from the list's named materials
    import relief19; relief19.install(mass18)                    # round 20: panes and other non-cube blocks written per cell
    if not os.environ.get("N22_NOROOF"): import roof22; roof22.install(mass18)   # round 22: gable and hip roofs from the list
    gone = [k for k in REMOVED30 if os.environ.get(k)]
    if gone: raise SystemExit(f"{gone}: rejected in rounds 23-29, code removed in round 30 W4 (git revert that commit to get it back)")
    if os.environ.get("N23_A"): sys.path.insert(0, f"{E}/v23"); import r23; r23.install(mass18)   # round 23 track A (on in every cycle)
    if _on31("N24_FRAME"): sys.path.insert(0, f"{E}/v24"); import frame24; frame24.install(mass18)   # round 24 (default ON since round 30, owner 2026-12-12; N24_FRAME=0 off)
    if os.environ.get("N26_WINC"): sys.path.insert(0, f"{E}/v26"); import detail26; detail26.install_winc()   # round 26 detail (default off)
    if os.environ.get("N26_PHOTO"): sys.path.insert(0, f"{E}/v26"); import photo26; photo26.install(lib, mass18)   # round 26 photo nudge (default off)
    sys.path.insert(0, f"{E}/v27"); import palette27; palette27.install(mat19, mass18)   # round 27 palette (LEAK + PAINT calm/two = P_calm_two default ON since 2026-12-10; N27_LEAK=0 N27_PAINT=0 -> A2)
    import plan19; vm0 = lib.view_masks
    def vm(V, W, H, D, R_):
        r = plan19.fix_top(V)
        if r: print("top plan read:", r, flush=True)
        return vm0(V, W, H, D, R_)
    lib.view_masks = vm
    if os.environ.get("N29_CAST", "2").strip() not in ("", "0", "false", "off", "no"): sys.path.insert(0, f"{E}/v29"); import cast29; cast29.install(lib)   # round 29 fix 3 (=2 default ON, owner 2026-12-14; N29_CAST=0 off)
    if _on31("N31_KIND"): sys.path.insert(0, f"{E}/v31"); import kind31; kind31.install(mass18)   # round 31 H2 inside type (paid ~$0.023, cached per sheet; default ON, owner 2026-12-12; N31_KIND=0 off)
    if _on31("N31_OPEN"): sys.path.insert(0, f"{E}/v31"); import open31; open31.install(mass18)   # round 31 H1' OPEN (default ON, owner 2026-12-12; N31_OPEN=0 off)
    if _on31("N31_BOWL"): sys.path.insert(0, f"{E}/v31"); import bowl31; bowl31.install(mass18)   # round 31 H3 bowl (after OPEN; default ON, owner 2026-12-13; N31_BOWL=0 off)
    sys.path.insert(0, f"{E}/v31"); import eave31; eave31.install(mass18)   # round 31 E1 eaves + 45-degree stairs (after BOWL, before loose30; default ON, owner 2026-12-14; N31_EAVE=0 off)
    sys.path.insert(0, f"{E}/v31"); import court31; court31.install(mass18)   # round 31 courtyard floor (after EAVE, before loose30; default ON, owner 2026-12-14; N31_COURT=0 off)
    sys.path.insert(0, f"{E}/v30"); import loose30; loose30.install(lib)   # round 30 B4: floating loose parts removed, last (default ON; N30_LOOSE=0 off)
    return mass18, feat17, h16, H14
def the_list(mass18, s, views, model="sonnet"):
    """the one list call of a build: size, materials, masses, features (cached per subject)"""
    return mass18.ask(s, views, model, "low", size=True, materials=not os.environ.get("N19_NOMAT"), spires=not os.environ.get("N21_NOSPIRE"), roofs=not os.environ.get("N22_NOROOF"))
def build(subs, model="sonnet"):
    only = [q for q in os.environ.get("N19_VARIANTS", "").split(",") if q]
    mass18, feat17, h16, H14 = _build_env(subs); lib = mass18.lib; mp = f"{HERE}/run19.json"; out = json.load(open(mp)) if os.path.exists(mp) else {}
    for s in subs:
        views, a0, rho, sel = H14.select(s); print("select", s, json.dumps(sel), flush=True); out[f"sel_{s}"] = sel
        lst = the_list(mass18, s, views, model); print("materials", s, (lst or {}).get("materials"), flush=True); print("size", s, lst.get("size_blocks"), "->", mass18.foot_blocks(lst), "blocks", flush=True)
        if os.environ.get("N26_PHOTO") and lst: import photo26; a0, lst = photo26.adjust(s, a0, lst)   # round 26 (default off)
        if lst: print("list", s, {k: lst[k] for k in ("usd", "usd_plain", "tokens_in", "tokens_out", "seconds", "bad_lines")}, "masses", len(lst["masses"]), "features", len(lst["features"]), flush=True)
        # the sheet's top plan is used (outline, courtyards, roof colours) when split8 kept it and its depth ratio is in the
        # consensus cluster, or when split8 dropped it only for its aspect (it is stretched to the footprint anyway)
        tp = f"{HERE}/views/o5_{s}/top.png"; why = json.load(open(f"{HERE}/split19_report.json"))[f"o5_{s}"]["checks"]["dropped"].get("top", "")
        top_ok = os.path.exists(tp) and (any(e.startswith(f"o5_{s}.top=") and e.endswith("*") for e in sel["estimators"]) or why.startswith("footprint aspect off"))
        if os.environ.get("N23_A"): import r23; top_ok, why = r23.accept_top(s, sel, tp, why, top_ok)   # round 23 track A rule 1
        if os.environ.get("N29_TOPFIX", "").strip() not in ("", "0", "false", "off", "no"): sys.path.insert(0, f"{E}/v29"); import topfix29; top_ok, why, tp = topfix29.decide(s, sel, tp, why, top_ok)   # round 29 fix 2 (default off)
        print("top plan", s, "used" if top_ok else "not used", why, flush=True)
        for v, cfg in (("M18", dict(features=True, mass=True)),):
            vw = dict(views, top=tp) if top_ok and not os.environ.get("N19_NOTOP") else views
            h16.CFG.update(grid="sc", tips=True, animal_thin=True, rescue=True); feat17.CFG.update(features=cfg["features"], recess=False, relief=not os.environ.get("N19_FLAT"), proud=bool(os.environ.get("N19_PROUD")), spires=not os.environ.get("N21_NOSPIRE")); mass18.CFG.update(mass=cfg["mass"], mirror_unseen=True)
            r = mass18.score(f"{v.lower()}_{s}", s, vw, a0, rho, lst if v != "N16" else None); r["list_usd"] = (lst or {}).get("usd") if v != "N16" else 0
            r["depth"] = getattr(lib.depth_carve, "last", None); r["foot"] = mass18.foot_blocks(lst)
            out[f"{v}_{s}"] = r; print(v, s, {k: x for k, x in r.items() if k != "model"}, flush=True); json.dump(out, open(mp, "w"), indent=1, default=float)

def show(subs):
    import render21; MR = render21.mr()
    from PIL import ImageDraw, ImageFont
    def font(n):
        for f in ("arial.ttf", "DejaVuSans.ttf"):
            try: return ImageFont.truetype(f, n)
            except Exception: pass
        return ImageFont.load_default()
    F, FS = font(17), font(13); R = json.load(open(f"{HERE}/run19.json")); cw, ch = 520, 470
    fit = lambda im, w, h: im.resize((max(1, int(im.width * min(w / im.width, h / im.height))), max(1, int(im.height * min(w / im.width, h / im.height)))), Image.LANCZOS)
    for s in subs:
        if f"M18_{s}" not in R: continue                          # round 24: a registered subject not built yet
        r = R[f"M18_{s}"]; im = Image.new("RGB", (cw + 2 * ch + 30, 2 * ch + 60), "white"); d = ImageDraw.Draw(im)
        d.text((10, 6), f"{s}: photo and the generated sheet", fill=(20, 20, 90), font=F)
        im.paste(fit(Image.open(f"{HERE}/inputs/{s}_photo.jpg"), cw - 20, ch - 20), (10, 40)); im.paste(fit(Image.open(f"{HERE}/raw/o5_{s}.png").convert("RGB"), cw - 20, ch - 20), (10, 40 + ch))
        dp = r.get("depth") or {}; dt = ", ".join(f"{v} {q['relief_blocks']:.0f}" if "removed" in q else f"{v} none" for v, q in dp.items() if isinstance(q, dict))
        d.text((cw + 10, 6), f"built start to finish: {r['dims']} blocks ({r['blocks']} placed), {r.get('pieces')} piece", fill=(20, 20, 90), font=F)
        d.text((cw + 10, 28), f"mass parts {r.get('masses_built', 0)}/{r.get('masses_listed', 0)}   features landed {r.get('landed', 0)}/{r.get('placements', 0)}   depth relief carved (blocks): {dt}", fill=(60, 60, 60), font=FS)
        for k, az in enumerate((35, 125, 215, 305)):
            pic, _ = MR.render(f"{E}/{r['model']}", azim=az, elev=22, size=ch - 10); im.paste(fit(pic, ch - 10, ch - 10), (cw + 10 + (k % 2) * ch, 50 + (k // 2) * ch))
        im.save(f"{HERE}/renders/{s}.png"); print(s, im.size, flush=True)

if __name__ == "__main__":
    op = sys.argv[1]; subs = sys.argv[2:] or list(SUBJ)
    if op == "sheet":
        for s in subs: sheet(s)
        print("round-19 fal total", ledger()[1], "cap", CAP)
    elif op == "redraw": redraw(sys.argv[2], sys.argv[3], sys.argv[4])      # redraw <subject> <panel to redraw> <panel it contradicts>
    elif op == "fetch":                                              # round 30 B2: $0, collect a timed-out job by its saved id
        for t in sys.argv[2:]: fetch(t)
    elif op == "split": split(subs)
    elif op == "build": build(subs)
    elif op == "show": show(subs)
