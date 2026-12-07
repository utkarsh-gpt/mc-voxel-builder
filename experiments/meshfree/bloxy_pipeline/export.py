"""Final deliverables: <out_dir>/model.json (mc_blocks JSON), model.schem (Sponge v3) and model.litematic."""
import json, os, shutil
from .context import p as _p, current, PipelineError
from . import mc_render


def final_model_path(n: str) -> str:
    return _p(f"art/final/{n}_combined_mc_blocks.json")


def export(n: str) -> dict:
    src = final_model_path(n)
    if not os.path.exists(src):
        raise PipelineError(f"no final model {src}")
    out = current().out_dir; out.mkdir(parents=True, exist_ok=True)
    model_json = str(out / "model.json")
    shutil.copyfile(src, model_json)
    written = mc_render.export(model_json, str(out / "model"))
    failed = [w for w in written if "failed" in w]
    files = {"model_json": model_json, "schem": str(out / "model.schem"), "litematic": str(out / "model.litematic")}
    missing = [k for k, v in files.items() if not os.path.exists(v) or os.path.getsize(v) == 0]
    if failed or missing:
        raise PipelineError(f"export failed: {failed or missing}")
    d = json.load(open(model_json))
    summary = {"size": d.get("size"), "blocks": len(d.get("voxels", [])), "palette": len(d.get("palette", {})),
               "bake_source": d.get("bake_source")}
    return {"files": files, "summary": summary}
