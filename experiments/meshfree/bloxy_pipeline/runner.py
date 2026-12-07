"""run_pipeline(ctx, image_path=None, prompt=None): the whole photo/prompt -> Minecraft build flow for ONE job, in-process.

Every stage is a direct Python call inside `ctx.activate()`; files live under ctx.work_dir (research layout) and the
deliverables land in ctx.out_dir. Waits overlap where the research driver overlapped them:
  parts-verify || sheet 1,  mesh || style prefetch,  albedo+noise || features.
Progress goes to ctx.emit(stage, status); timings to <work_dir>/out/timings.json; spend to <work_dir>/out/ledger.json."""
from __future__ import annotations

import json
import os
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from .common import release_rembg, trim_memory
from .context import JobContext, PipelineError, submit, settings as ctx_settings

ORDER = ["input", "prep", "parts", "sheets", "materials", "mesh", "paint", "shape", "carve", "palette", "albedo", "combined", "export"]


def _write_input_photo(ctx: JobContext, src: str) -> str:
    """normalise any uploaded / generated image to the canonical refs/<subject>.jpg the stages read"""
    dst = ctx.path(f"refs/{ctx.subject}.jpg")
    try:
        im = Image.open(src)
        im.load()
    except Exception as e:
        raise PipelineError(f"input image could not be read: {e}")
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[-1]); im = bg
    else:
        im = im.convert("RGB")
    if max(im.size) > 2048:
        im.thumbnail((2048, 2048), Image.LANCZOS)
    im.save(dst, quality=95)
    return dst


def _stage_parts_and_sheets(n: str, timings: dict):
    """parts list (generate + verify) and the ortho sheet. Single-view sheets (4-6 paid drawings) are drawn after the verify,
    once, from the final list; a multi-panel sheet is drawn while the verify runs and redrawn only if it changed visible parts."""
    from . import parts_list, stages
    t0 = time.time()
    existing = parts_list.load(n)
    if existing and existing.get("parts") is not None:
        timings["parts_generate"] = 0.0
        t1 = time.time(); stages.stage_sheets(n); timings["sheets"] = round(time.time() - t1, 3)
        return existing
    P, _ = parts_list.generate(n)                         # LLM cost booked by llm.ask
    timings["parts_generate"] = round(time.time() - t0, 3)
    os.makedirs(os.path.dirname(parts_list.path_of(n)), exist_ok=True)
    json.dump(P, open(parts_list.path_of(n), "w"), indent=1)
    t_sheet = time.time(); t1 = stages.sheet_tags()[0]
    if ctx_settings().sheet_mode == "views":
        P2, _ = parts_list.verify(n, P)
        P2 = parts_list._preserve_hand(existing, P2)
        json.dump(P2, open(parts_list.path_of(n), "w"), indent=1)
        stages.gen_sheet(n, t1, None)
        P = P2                                           # nothing left for visible_delta to redraw
    else:
        with ThreadPoolExecutor(2) as ex:
            f_ver = submit(ex, parts_list.verify, n, P)
            f_sh = submit(ex, stages.gen_sheet, n, t1, None)
            P2, _ = f_ver.result(); f_sh.result()
    timings["parts_verify_and_sheet1"] = round(time.time() - t_sheet, 3)
    P2 = parts_list._preserve_hand(existing, P2)
    json.dump(P2, open(parts_list.path_of(n), "w"), indent=1)
    if parts_list.visible_delta(P, P2):                  # the verify pass changed what the sheet must show
        src = stages._p(f"ortho/{n}{t1}_sheet.png")
        if os.path.exists(src): os.replace(src, stages._p(f"ortho/{n}{t1}_preverify_sheet.png"))
        stages.gen_sheet(n, t1, None)
    t1 = time.time(); stages.stage_sheets(n, with_photo=None); timings["sheets_select"] = round(time.time() - t1, 3)
    return P2


def run_pipeline(ctx: JobContext, image_path: str | None = None, prompt: str | None = None, start: str = "input") -> dict:
    """Run the pipeline for this job. Default `start="input"` writes refs/<subject>.jpg from the upload or prompt.
    Pass a later `start` to resume when earlier stages' files are already in ctx.work_dir. Returns the result dict
    (also written to <out_dir>/result.json). Raises on failure after emitting a `failed` event."""
    if start not in ORDER:
        raise ValueError(f"unknown start stage {start!r}; one of {ORDER}")
    if prompt and not ctx.settings.subject_hint and not image_path:
        ctx.settings = ctx.settings.with_options(subject_hint=prompt.strip()[:200])
    n = ctx.subject
    go = lambda st: ORDER.index(st) >= ORDER.index(start)
    timings: dict = {}
    cur = {"stage": "input"}

    def step(name, fn, *a, **k):
        cur["stage"] = name
        ctx.emit(name, "running")
        t0 = time.time()
        try:
            r = fn(*a, **k)
        finally:
            if ctx.settings.release_rembg:
                release_rembg()          # no ~0.9 GB ONNX session resident between stages
            trim_memory()                # hand the stage's freed arrays back to the OS
        timings[name] = round(time.time() - t0, 3)
        ctx.emit(name, "done", seconds=timings[name])
        return r

    t_all = time.time()
    with ctx.activate():
        from . import stages
        try:
            if go("input"):
                def _input():
                    if image_path:
                        return _write_input_photo(ctx, image_path)
                    if prompt:
                        from . import text_to_image
                        return _write_input_photo(ctx, text_to_image.generate(prompt))
                    if not os.path.exists(ctx.path(f"refs/{n}.jpg")):
                        raise PipelineError("a photo or a prompt is required")
                step("input", _input)
            if go("prep"):
                def _prep():
                    from . import prep, ortho_gen
                    if not os.path.exists(ctx.path(f"refs/{n}_fal_in.png")):
                        prep.prep(n)
                    ortho_gen.ensure_crop(n)
                step("prep", _prep)
            if go("parts") or go("sheets"):
                if ctx.settings.no_llm and not os.path.exists(ctx.path(f"art/final/meta/{n}_parts.json")):
                    raise PipelineError("no_llm jobs must start at 'mesh' or later (the parts list and sheet need the vision LLM)")
                step("sheets", _stage_parts_and_sheets, n, timings)
            if go("materials"):
                step("materials", stages.ensure_annotations, n, stages.chosen_tag(n))
            if go("mesh"):
                def _mesh():
                    with ThreadPoolExecutor(2) as ex:
                        fm = submit(ex, stages.stage_mesh, n); fp = submit(ex, stages.prefetch, n)
                        fm.result(); fp.result()
                step("mesh", _mesh)
            if go("paint"):
                step("paint", stages.stage_paint, n)
            if go("shape"):
                step("shape", stages.stage_shape, n)
            if go("carve"):
                step("carve", stages.stage_carve, n)
            if go("palette"):
                step("palette", stages.stage_palette, n)
            if go("albedo"):
                def _albedo_features():
                    with ThreadPoolExecutor(2) as ex:
                        fa = submit(ex, stages.stage_albedo, n); ff = submit(ex, stages.stage_features, n)
                        fa.result(); ff.result()
                step("albedo", _albedo_features)
            report = step("combined", stages.stage_combined, n) if go("combined") else None
            from . import export as _export
            exp = step("export", _export.export, n)
        except Exception as e:
            ctx.emit(cur["stage"], "failed", error=f"{type(e).__name__}: {e}")
            _dump(ctx, {"job_id": ctx.job_id, "status": "failed", "stage": cur["stage"], "error": f"{type(e).__name__}: {e}",
                        "traceback": traceback.format_exc()[-4000:], "timings": timings, "cost": ctx.ledger.to_dict()})
            raise
    timings["all"] = round(time.time() - t_all, 3)
    result = {"job_id": ctx.job_id, "status": "succeeded", "files": exp["files"], "summary": exp["summary"],
              "audit": (report or {}).get("audit"), "organic": (report or {}).get("organic"), "timings": timings,
              "cost": ctx.ledger.to_dict(), "settings": ctx.settings.public_dict()}
    _dump(ctx, result)
    ctx.emit("job", "succeeded")
    return result


def _dump(ctx: JobContext, d: dict):
    json.dump(d.get("timings", {}), open(ctx.path("out/timings.json"), "w"), indent=1)
    json.dump(d, open(str(ctx.out_dir / "result.json"), "w"), indent=1, default=str)
