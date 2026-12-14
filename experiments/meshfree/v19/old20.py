"""round 20 on the subjects of rounds 11-18 (castle, tavern, ...): the round-18b build (M18, sonnet list) plus this round's
steps: colour from the list's named materials (v19/mat19.py) and relief (v19/relief19.py). Their size stays 40 blocks (the
small-scale test cases); depth19 / plan19 / mirror_unseen are NOT used here (not verified on these subjects).
    python old20.py [subjects]      -> v19/run20.json, models in v18/results/r20_<subject>__V8/   (one new list call per subject)"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
for v in ("v19", "v18", "v17", "v16", "v14"): sys.path.insert(0, f"{MFROOT}/{v}")
import mass18, feat17, h16, hybrid14 as H14, mat19, relief19
mass18._cmp = mat19.wrap(mass18.v4b, mass18.CTX, mass18._cmp); relief19.install(mass18)
if not os.environ.get("N22_NOROOF"): import roof22; roof22.install(mass18)
import new19 as _n19
_gone = [k for k in _n19.REMOVED30 if os.environ.get(k)]
if _gone: raise SystemExit(f"{_gone}: rejected in rounds 23-29, code removed in round 30 W4")
if os.environ.get("N23_A"): sys.path.insert(0, f"{MFROOT}/v23"); import r23; r23.install(mass18)   # round 23 track A
if _n19._on31("N24_FRAME"): sys.path.insert(0, f"{MFROOT}/v24"); import frame24; frame24.install(mass18)   # round 24 (default ON since round 30; N24_FRAME=0 off)
if os.environ.get("N26_WINC"): sys.path.insert(0, f"{MFROOT}/v26"); import detail26; detail26.install_winc()   # round 26 detail (default off)
sys.path.insert(0, f"{MFROOT}/v27"); import palette27; palette27.install(mat19, mass18)   # round 27 palette (LEAK + PAINT calm/two = P_calm_two default ON since 2026-12-10; N27_LEAK=0 N27_PAINT=0 -> A2)
if _n19._on31("N31_KIND"): sys.path.insert(0, f"{MFROOT}/v31"); import kind31; kind31.install(mass18)   # round 31 H2 inside type (paid ~$0.023, cached per sheet; default ON, owner 2026-12-12; N31_KIND=0 off)
if _n19._on31("N31_OPEN"): sys.path.insert(0, f"{MFROOT}/v31"); import open31; open31.install(mass18)   # round 31 H1' OPEN (default ON, owner 2026-12-12; N31_OPEN=0 off)
if _n19._on31("N31_BOWL"): sys.path.insert(0, f"{MFROOT}/v31"); import bowl31; bowl31.install(mass18)   # round 31 H3 bowl (after OPEN; default ON, owner 2026-12-13; N31_BOWL=0 off)
sys.path.insert(0, f"{MFROOT}/v31"); import eave31; eave31.install(mass18)   # round 31 E1 eaves + 45-degree stairs (after BOWL, before loose30; default ON, owner 2026-12-14; N31_EAVE=0 off)
sys.path.insert(0, f"{MFROOT}/v31"); import court31; court31.install(mass18)   # round 31 courtyard floor (after EAVE, before loose30; default ON, owner 2026-12-14; N31_COURT=0 off)
sys.path.insert(0, f"{MFROOT}/v30"); import loose30; loose30.install(mass18.lib)   # round 30 B4: floating loose parts removed, last (default ON; N30_LOOSE=0 off)
subs = sys.argv[1:] or ["castle", "tavern"]; mp = f"{MFROOT}/v19/run20.json"; out = json.load(open(mp)) if os.path.exists(mp) else {}
for s in subs:
    views, a0, rho, _ = H14.select(s); lst = mass18.ask(s, views, "sonnet", "low", materials=not os.environ.get("N19_NOMAT"), spires=not os.environ.get("N21_NOSPIRE"), roofs=not os.environ.get("N22_NOROOF"))
    print("list", s, {k: lst[k] for k in ("usd", "tokens_in", "tokens_out", "bad_lines")}, "masses", len(lst["masses"]), "features", len(lst["features"]), "materials", lst.get("materials"), flush=True)
    h16.CFG.update(grid="sc", tips=True, animal_thin=True, rescue=True); feat17.CFG.update(features=True, recess=False, relief=not os.environ.get("N19_FLAT"), proud=bool(os.environ.get("N19_PROUD")), spires=not os.environ.get("N21_NOSPIRE")); mass18.CFG.update(mass=True)
    r = mass18.score(f"r20_{s}", s, views, a0, rho, lst); r["list_usd"] = lst["usd"]; out[f"R20_{s}"] = r
    print("R20", s, {k: x for k, x in r.items() if k != "model"}, flush=True); json.dump(out, open(mp, "w"), indent=1, default=float)
