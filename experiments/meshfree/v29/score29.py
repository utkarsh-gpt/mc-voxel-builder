"""round 29 scoring: score27's calibrated measures (BI, hard = visible-step rate, sheet_hard, ...) + valid19 guards on v29/runs/<tag>.
No rule of its own.   python score29.py <tag ...>  -> runs/<tag>/score27.json (photo builds) and score27_small.json (small set)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
sys.path.insert(0, f"{E}/v27")
import score27 as S
SMALL = ("castle", "tavern", "pagoda", "onion_church", "santorini_chapel")
def run(tag):
    rd = f"{HERE}/runs/{tag}"; res = {}; sm = {}
    for s in S.LARGE:
        p = f"{rd}/models/m18_{s}/model.json"
        if os.path.exists(p): res[s] = S.score_model(s, p, S.plan_of(s, rd), S.guards_of(rd, s))
    for s in SMALL:
        p = f"{rd}/models/r20_{s}/model.json"
        try:
            if os.path.exists(p): sm[s] = S.score_model(s, p, S.plan_of(s, rd), S.guards_of(rd, s))
        except Exception as e: sm[s] = {"error": str(e)[:200]}
    json.dump(res, open(f"{rd}/score27.json", "w"), indent=1); json.dump(sm, open(f"{rd}/score27_small.json", "w"), indent=1)
    for s, q in list(res.items()) + list(sm.items()):
        print(tag, s, {k: q.get(k) for k in ("hard", "sheet_hard", "BI", "small_per100", "ids_view_max", "outline", "colour", "detail", "blocks")}, flush=True)
if __name__ == "__main__":
    for t in sys.argv[1:]: run(t)
