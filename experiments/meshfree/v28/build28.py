"""round 28c: Minecraft models from the round-28b TILE SHEETS (v28/raw/t28_<s>.png) for st_james, robarts, cathedral. $0: no fal, cached
lists only (M18_OFFLINE=1; a missing list stops the build). Pipeline = today's default photo build (new19._build_env + new19.build's loop,
copied, NOT edited) with P_calm_two defaults and the base env N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1.
  variant TILE  : the new sheet's panels, default palette (P_calm_two)
  variant TILECOL: the same + v28/tilecolor28.py (tile dominant colours as must-have anchors)
Panels: the tile sheet's elevation block (tiles28.cut) split by v8/sheet/split8 into v28/tb/views/o5_<s>/ (new19's HERE is pointed at
v28/tb for this process only, so nothing under v19 is written). FALLBACKS (documented in TILEBUILD_RESULTS.md):
  robarts back: split8 dropped it as a copy of the front; the sheet's own back cell (split8 had cut and cleaned it) is put back as kept.
  cathedral top: drawn sideways on a filled tan box (its mask is the whole box), so a rotation alone would not give a footprint; it is
  removed and the build runs without a top plan, as the pipeline does when the top is missing.
Models: v18/results/t28{a,c}_<s>__V8 (git-ignored) copied to v28/runs/<variant>/models/m18_<s>/; exports v28/export28/<s>_<variant>.litematic/.schem.
usage: python build28.py setup | build TILE|TILECOL | export | render"""
import os, sys, json, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); TB = f"{HERE}/tb"; SUBJ = ["st_james", "robarts", "cathedral"]
for v in ("v28", "v27", "v26", "v25", "v24", "v19", "v18", "v17", "v16", "v14"): sys.path.insert(0, f"{E}/{v}")
BASE_ENV = dict(N23_A="1", N24_STATE="1", N19_PROUD="1", M18_LLM_CAP="2.6", M18_OFFLINE="1", PYTHONIOENCODING="utf-8")
for k, v in BASE_ENV.items(): os.environ[k] = v
for k in [k for k in os.environ if k.startswith("N27_") or k.startswith("N26_") or k in ("N24_FRAME",)]: del os.environ[k]   # P_calm_two defaults
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:12] if os.path.exists(p) else None
def ledgers(): return dict(llm=sha(f"{E}/v18/llm_ledger.jsonl"), fal19=sha(f"{E}/v19/fal_ledger.jsonl"), fal24=sha(f"{E}/v24/fal_ledger.jsonl"), fal28=sha(f"{HERE}/fal_ledger.jsonl"))
def setup():
    import numpy as np
    from PIL import Image
    import tiles28
    sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/v2"); sys.path.append(f"{E}/v7/sheet"); sys.path.insert(0, f"{E}/v8")
    import split8, new19
    os.makedirs(f"{TB}/sheets", exist_ok=True); os.makedirs(f"{TB}/inputs", exist_ok=True); split8.V7S = f"{TB}/sheets"; split8.HERE = TB; rep = {}; fb = {}
    for s in SUBJ:
        tag = f"o5_{s}"; a, yb, _ = tiles28.cut(s); Image.fromarray(a[:yb].astype(np.uint8)).save(f"{TB}/sheets/{tag}_sheet.png")
        json.dump({"rows": 2, "cols": 2, "order": ["front", "right", "back", "top"]}, open(f"{TB}/sheets/{tag}_sheet.json", "w"))
        keep, r, iso = split8.process(tag); od = f"{TB}/views/{tag}"
        if s == "robarts" and "back" in r["dropped"]:
            fb[s] = f"back: split8 dropped it ({r['dropped']['back']}); the sheet's own back cell {od}/back.png is kept (front/back of Robarts really are near-identical)"
            r["dropped"].pop("back"); r["kept"].append("back"); keep["back"] = f"{od}/back.png"
        if s == "cathedral" and os.path.exists(f"{od}/top.png"):
            fb[s] = f"top: drawn sideways on a filled tan box (split8: {r['dropped'].get('top', 'kept')}); the mask is the whole box, so it is removed and the build runs without a top plan"
            for f in ("top.png", "top_mask.png"): os.remove(f"{od}/{f}")
            r["dropped"]["top"] = "round 28 fallback: sideways plan on a filled box, removed"; r["kept"] = [v for v in r["kept"] if v != "top"]; keep.pop("top", None)
        rep[tag] = {"views": keep, "iso": iso, "checks": r}
        for p in {new19.SUBJ[s][0], f"{s}_photo.jpg"}:
            if not os.path.exists(f"{TB}/inputs/{p}"): os.symlink(f"{E}/v19/inputs/{p}", f"{TB}/inputs/{p}")
        print(s, "kept", r["kept"], "dropped", r["dropped"], flush=True)
    json.dump(rep, open(f"{TB}/split19_report.json", "w"), indent=1); json.dump(fb, open(f"{TB}/fallbacks.json", "w"), indent=1)
def build(variant):
    assert variant in ("TILE", "TILECOL"); L0 = ledgers()
    import new19
    new19.HERE = TB
    if variant == "TILECOL": os.environ["N28_TILECOL"] = "1"
    mass18, feat17, h16, H14 = new19._build_env(SUBJ)
    ov0 = feat17.overlay
    def ov(*a, **k):                              # debug overlays -> v28/tb/cache/panels (not v17/cache/panels/<s>)
        h0 = feat17.HERE; feat17.HERE = TB
        try: return ov0(*a, **k)
        finally: feat17.HERE = h0
    feat17.overlay = ov
    import palette27; palette27.HERE = TB          # plan json/png caches go to v28/tb/cache, not v27/cache
    if variant == "TILECOL": import tilecolor28; tilecolor28.install()
    lib = mass18.lib; out = {}; rd = f"{HERE}/runs/{variant}"; os.makedirs(f"{rd}/models", exist_ok=True); os.makedirs(f"{rd}/plans", exist_ok=True)
    os.chdir(f"{E}/v19")
    for s in SUBJ:
        views, a0, rho, sel = H14.select(s); print("select", s, json.dumps(sel), flush=True); out[f"sel_{s}"] = sel
        lst = new19.the_list(mass18, s, views)
        if not lst: raise SystemExit(f"STOP: no cached list for {s} (a new LLM call would be needed)")
        print("materials", s, lst.get("materials"), flush=True)
        tp = f"{TB}/views/o5_{s}/top.png"; why = json.load(open(f"{TB}/split19_report.json"))[f"o5_{s}"]["checks"]["dropped"].get("top", "")
        top_ok = os.path.exists(tp) and (any(e.startswith(f"o5_{s}.top=") and e.endswith("*") for e in sel["estimators"]) or why.startswith("footprint aspect off"))
        import r23; top_ok, why = r23.accept_top(s, sel, tp, why, top_ok)
        print("top plan", s, "used" if top_ok else "not used", why, flush=True); out[f"top_{s}"] = dict(used=top_ok, why=why)
        vw = dict(views, top=tp) if top_ok else views
        h16.CFG.update(grid="sc", tips=True, animal_thin=True, rescue=True); feat17.CFG.update(features=True, recess=False, relief=True, proud=True, spires=True); mass18.CFG.update(mass=True, mirror_unseen=True)
        name = f"t28{'a' if variant == 'TILE' else 'c'}_{s}"
        r = mass18.score(name, s, vw, a0, rho, lst); r["list_usd"] = lst.get("usd"); r["depth"] = getattr(lib.depth_carve, "last", None); r["foot"] = mass18.foot_blocks(lst)
        out[f"M18_{s}"] = r; print("M18", s, {k: x for k, x in r.items() if k not in ("model", "colour")}, flush=True)
        md = f"{rd}/models/m18_{s}"; os.makedirs(md, exist_ok=True); src = f"{E}/{r['model']}" if not os.path.isabs(r["model"]) else r["model"]
        shutil.copy(src, f"{md}/model.json"); shutil.copy(os.path.join(os.path.dirname(src), "features.json"), f"{md}/features.json") if os.path.exists(os.path.join(os.path.dirname(src), "features.json")) else None
        for ext in ("json", "png"):
            if os.path.exists(f"{TB}/cache/pal_{s}.{ext}"): shutil.copy(f"{TB}/cache/pal_{s}.{ext}", f"{rd}/plans/pal_{s}.{ext}")
        json.dump(out, open(f"{rd}/run.json", "w"), indent=1, default=float)
    if variant == "TILECOL": json.dump(palette27.CUR.get("tilecol_log"), open(f"{rd}/tilecol_log.json", "w"), indent=1, default=float)
    L1 = ledgers(); json.dump(dict(before=L0, after=L1, same=L0 == L1, env={k: os.environ.get(k) for k in BASE_ENV}), open(f"{rd}/ledgers.json", "w"), indent=1); print("ledgers same:", L0 == L1, flush=True)
def export():
    os.environ["N24_STATE"] = "1"; sys.path[:0] = [E]
    from bloxy_pipeline import mc_render
    import state24
    os.makedirs(f"{HERE}/export28", exist_ok=True); res = {}
    for v in ("TILE", "TILECOL"):
        for s in SUBJ:
            p = f"{HERE}/runs/{v}/models/m18_{s}/model.json"
            if not os.path.exists(p): continue
            mc_render.export(p, f"{HERE}/export28/{s}_{v}"); c = state24.check(p); res[f"{s}_{v}"] = {k: (q.get("exact") if isinstance(q, dict) else q) for k, q in c.items()}; print(s, v, res[f"{s}_{v}"], flush=True)
    json.dump(res, open(f"{HERE}/export28/check28.json", "w"), indent=1)
if __name__ == "__main__":
    op = sys.argv[1]
    if op == "setup": setup()
    elif op == "build": build(sys.argv[2])
    elif op == "export": export()
