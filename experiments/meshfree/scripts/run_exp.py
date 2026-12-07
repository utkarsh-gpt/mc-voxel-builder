#!/usr/bin/env python3
"""usage: run_exp.py <slug> [mode]   (mode: pair_or | strict). Mesh-free run: hull stand-in + unmodified pipeline from 'paint'.
fal_io network calls are disabled (raise), so this can never spend on fal. LLM: claude CLI transport, cached answers reused."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, time, shutil, glob
EXP = f"{MFROOT}"
sys.path.insert(0, EXP); sys.path.insert(0, f"{EXP}/scripts")
os.environ.pop("V2_NO_LLM", None)
from bloxy_pipeline import JobContext, JobSettings, run_pipeline, fal_io
def _nofal(*a, **k): raise RuntimeError("fal disabled in the mesh-free experiment")
fal_io.call = fal_io.upload = fal_io.download = _nofal
import hull

slug = sys.argv[1]; variant = sys.argv[2] if len(sys.argv) > 2 else "rect"   # rect | round | auto (round if parts.json organic)
wd = f"{EXP}/runs/{slug}__{variant}"
if not os.path.exists(wd): shutil.copytree(f"{MFROOT}/seed/run/{slug}", wd, symlinks=True)
organic = bool(json.load(open(f"{wd}/art/final/meta/input_parts.json")).get("organic"))
base_v = variant.split("-")[0]
round_p = 2.5 if base_v == "round" or (base_v == "auto" and organic) else None
if variant.endswith("-bpm2"): os.environ["BPM"] = "2"   # only to match baselines that were built at BPM 2 (tavern, clock_tower, double_decker)
mode = "pair_or"
# remove everything derived from the Tripo mesh (drawings, parts list, views, style/feature LLM caches stay)
for rel in ["out/input_lowpoly.glb", "out/input_lowpoly_paint_report.json", "out/input_shapefit_report.json", "out/v2/input_carve.json",
            "out/proxy", "out/albedo", "out/combined", "out/features", "out/grad", "out/glass", "output",
            "art/input_lowpoly.json", "art/input_lowpoly_rendered.json", "art/input_lowpoly_rendered_toned.json",
            "art/input_shapefit.json", "art/input_shapefit_uncarved.json", "art/final/input_voxels_textured.json",
            "art/final/input_combined_voxels_textured.json", "art/final/input_combined_mc_blocks.json", "art/final/schematics",
            "art/final/meta/input_mesh.json", "art/final/meta/input_features.json", "art/final/meta/input_texture_labels.json",
            "art/final/meta/input_combined_texture_labels.json", "art/final/meta/input_combined_noise.json",
            "art/final/meta/input_combined_shade_gradient.json", "art/final/meta/input_noise.json"]:
    q = f"{wd}/{rel}"
    if os.path.isdir(q): shutil.rmtree(q)
    elif os.path.exists(q): os.remove(q)
st = JobSettings.from_env().with_options(cost_cap_usd=0.25, blocks_per_metre=float(os.environ.get("BPM", "1")))
ctx = JobContext(job_id=slug, work_dir=wd, settings=st)
t0 = time.time()
with ctx.activate():
    rep = hull.build("input", mode=mode, round_p=round_p); rep["organic"] = organic; rep["variant"] = variant
t_hull = time.time() - t0
err = None
try:
    res = run_pipeline(ctx, image_path=None, start="paint")
except Exception as e:
    err = f"{type(e).__name__}: {e}"
tim = json.load(open(f"{wd}/out/timings.json")) if os.path.exists(f"{wd}/out/timings.json") else {}
led = ctx.ledger.to_dict()
out = {"slug": slug, "variant": variant, "mode": mode, "hull": rep, "hull_seconds": round(t_hull, 2), "timings": tim, "error": err,
       "fal_usd": led["fal_usd"], "llm_usd": led["llm_usd"], "items": [(i["item"], i["usd"]) for i in led["items"]],
       "model_json": os.path.exists(f"{wd}/output/model.json")}
json.dump(out, open(f"{wd}/exp_result.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ("slug", "hull_seconds", "timings", "error", "fal_usd", "llm_usd", "model_json")}, default=str))
