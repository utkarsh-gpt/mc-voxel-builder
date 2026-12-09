"""round 18b: where should mass parts enter the build, and how is what they replace removed?
    python order18.py [subjects...]          (Sonnet lists from cache; no LLM call, no fal)
variants (all = N16 + features + mass parts):
    late     masses after the colour stage
    mid      masses after fragment rescue, before colour            (round 18 as first run)
    early    masses right after the block grid, before thin fill and fragment rescue
    first    round parts' outlines taken out of the silhouettes before carving, parts added afterwards
    explain  mid + the round 18b cleanup (now the default of mass builds): cells that every drawing shows only as a mass
             part are removed, collars are built as round parts, pixels that show a mass part colour only that part, each
             mass is a colour part of its own, a listed roof the drawings contradict is not painted from the list
-> v18/order18.json, models in v18/results/o_<variant>_<subject>__V8/"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
sys.path.insert(0, f"{MFROOT}/v18"); sys.path.insert(0, f"{MFROOT}/v17"); sys.path.insert(0, f"{MFROOT}/v16"); sys.path.insert(0, f"{MFROOT}/v14")
os.environ["M18_OFFLINE"] = "1"
import mass18, feat17, h16, hybrid14 as H14
VAR = {"late": dict(order="late", explain=False), "mid": dict(order="mid", explain=False), "early": dict(order="early", explain=False),
       "first": dict(order="first", explain=False), "explain": dict(order="mid", explain=True)}
vs = os.environ.get("O18_VARIANTS", "late,mid,early,first,explain").split(",")
subs = sys.argv[1:] or ("castle", "santorini_chapel", "onion_church")
mp = f"{MFROOT}/v18/order18.json"; out = json.load(open(mp)) if os.path.exists(mp) else {}
for s in subs:
    views, a0, rho, _ = H14.select(s); lst = mass18.ask(s, views, "sonnet", "low")
    for v in vs:
        h16.CFG.update(grid="sc", tips=True, animal_thin=True, rescue=True); feat17.CFG.update(features=True, recess=False); mass18.CFG.update(mass=True, **VAR[v])
        r = mass18.score(f"o_{v}_{s}", s, views, a0, rho, lst); out[f"{v}_{s}"] = r
        print(v, s, {k: r[k] for k in ("blocks", "pieces", "slabs", "masses_built", "residue", "explained", "debris_removed", "thin_fair", "match_own", "landed", "missed")}, flush=True)
        json.dump(out, open(mp, "w"), indent=1, default=float)
