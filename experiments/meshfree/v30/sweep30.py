"""round 30 W3: sensitivity of the round-23 track A constants (they were set while debugging St James and University College,
then frozen; HANDOFF r23 caveat). Pre-registered 2026-12-11 before any sweep build:
  For each constant in SWEEP, build the 9 roofed test builds (4 photo builds + castle, tavern, pagoda, onion church, Santorini)
  with the constant x0.75 and x1.25 (default env otherwise, cached lists, $0) and compare model.json with the default build.
  Verdict per constant: ROBUST if no build changes either way; SENSITIVE if any build changes. Every changed build is rendered
  default | variant, and by eye: if a variant is better on a build the default was NOT tuned on (anything but St James and UC),
  the constant is flagged for a general re-derivation (report only, nothing is changed by this script).
usage: python sweep30.py <out_dir> <NAME> <factor>      (one variant per process: the stage wrappers are per process)
       python sweep30.py <out_dir> base"""
import os, sys, json, hashlib, runpy, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
SWEEP = {"roof23": ["LINE_DE", "LINE_WIN", "RIDGE_K", "SWAP", "EAVE_OFF", "SQUARE", "ELONG", "HIP_GAP", "TALL_DE", "TRUNC", "TRUNC_MAX"],
         "plan23": ["MAX_STRETCH"]}
PHOTO = ["robarts", "university_college", "mississauga_ss", "st_james"]
SMALL = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel"]


def main(out, name, factor=None):
    sys.path[:0] = [f"{MF}/v23", f"{MF}/v19"]; os.chdir(f"{MF}/v19")
    import roof23, plan23
    if name != "base":
        mod = roof23 if name in SWEEP["roof23"] else plan23; v0 = getattr(mod, name); v = v0 * float(factor)
        if name == "MAX_STRETCH": v = 1 + (v0 - 1) * float(factor)          # a ratio bound: scale its excess over 1
        setattr(mod, name, v); tag = f"{name}_x{factor}"; print("SWEEP", name, v0, "->", v, flush=True)
    else: tag = "base"
    od = f"{out}/{tag}"; os.makedirs(od, exist_ok=True)
    import new19; new19.build(PHOTO)
    sys.argv = ["old20.py"] + SMALL; runpy.run_path("old20.py", run_name="__main__")
    res = {}
    for s in PHOTO + SMALL:
        d = f"{MF}/v18/results/{'m18' if s in PHOTO else 'r20'}_{s}__V8"; p = f"{d}/model.json"
        os.makedirs(f"{od}/{s}", exist_ok=True); shutil.copy(p, f"{od}/{s}/model.json")
        m = json.load(open(p)); res[s] = dict(sha=hashlib.sha256(open(p, "rb").read()).hexdigest()[:12], blocks=len(m["voxels"]))
    json.dump(res, open(f"{od}/res.json", "w"), indent=1); print("DONE", tag, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
