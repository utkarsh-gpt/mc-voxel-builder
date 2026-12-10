"""round 29 fix 2 demo: the round-28 TILE-sheet cathedral rebuilt with N29_TOPFIX (its top plan restored instead of removed).
$0: cached list only (M18_OFFLINE=1), v28/build28.build reused unchanged, pointed at a scratch copy v29/tb28 of v28/tb (git-ignored).
  usage: [N29_TOPFIX_STRETCH=x] python demo29.py <variant_dir>
  N29_TOPFIX_STRETCH (default 1.35 = the pre-registered bound) is ONLY for the labelled post-hoc demo; it is not part of the rule."""
import os, sys, json, shutil, math
V29 = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(V29); TB = f"{V29}/tb28"; OUT = sys.argv[1]
sys.path.insert(0, f"{E}/v28"); sys.path.insert(0, V29)
import build28, topfix29
if os.environ.get("N29_TOPFIX_STRETCH"): topfix29.MAX_ERR = math.log(float(os.environ["N29_TOPFIX_STRETCH"]))
if os.path.exists(TB): shutil.rmtree(TB)
shutil.copytree(build28.TB, TB, symlinks=True)
shutil.copy(f"{E}/v28/views/t28_cathedral/top.png", f"{TB}/views/o5_cathedral/top.png")     # the tile sheet's own top cell (round 28 removed it)
rep = json.load(open(f"{TB}/split19_report.json")); c = rep["o5_cathedral"]
c["checks"]["dropped"]["top"] = "round 29 demo: restored for N29_TOPFIX"; c["views"]["top"] = f"{TB}/views/o5_cathedral/top.png"
json.dump(rep, open(f"{TB}/split19_report.json", "w"), indent=1)
topfix29.CACHE = f"{TB}/cache/top"
sys.path.insert(0, f"{E}/v23"); import r23; acc0 = r23.accept_top
def acc(s, sel, tp, why, top_ok):
    top_ok, why = acc0(s, sel, tp, why, top_ok)
    top_ok, why, tp2 = topfix29.decide(s, sel, tp, why, top_ok)
    if tp2 != tp: shutil.copy(tp2, tp)                     # build28's loop uses its own tp; this is the scratch copy, not v19 or v28
    return top_ok, why
r23.accept_top = acc
build28.TB = TB; build28.HERE = OUT; build28.SUBJ = ["cathedral"]; os.makedirs(OUT, exist_ok=True)
build28.build("TILE")
