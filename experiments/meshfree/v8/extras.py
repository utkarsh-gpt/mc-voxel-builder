"""free extra subjects (existing drawings + Tripo baselines on the box). No cached LLM parts -> offline fallback."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import lib
R0 = f"{MFROOT}/seed/run"; OC = f"{MFROOT}/seed/fd-work/onion-church/job"; CA = f"{MFROOT}/seed/fd-work/cathedral/jobs/c76b83be541a44f5a26a95f3791f9e4c"
EXTRAS = {
    "pagoda": {"views": {v: f"{R0}/pagoda/ortho/input_w1_{v}.png" for v in ("front", "right", "back", "left")}, "base": f"{R0}/pagoda/output/model.json", "organic": False},
    "santorini_chapel": {"views": {v: f"{R0}/santorini_chapel/ortho/input_w1_{v}.png" for v in ("front", "right", "back", "left")}, "base": f"{R0}/santorini_chapel/output/model.json", "organic": False},
    "onion_church": {"views": {v: f"{OC}/ortho/onion_church_w1_{v}.png" for v in ("front", "right", "back", "left")}, "base": f"{OC}/output/model.json", "organic": False},
    "cathedral": {"views": {v: f"{CA}/ortho/input_s1_{v}.png" for v in ("front", "right", "back", "top")}, "base": f"{CA}/output/model.json", "organic": False},
}
for k, v in EXTRAS.items(): lib.SUBJECTS.setdefault(k, {**v, "offline": True})
