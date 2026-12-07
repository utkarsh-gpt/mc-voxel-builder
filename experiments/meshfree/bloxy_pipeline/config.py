"""Typed per-job settings. Replaces the scattered environment variables of the research pipeline
(V2_LEDGER, V2_CAP, V2_NO_LLM, MC_GLASS, MC_MAP_OUT, SHAPE_FIT_SYM_Z, SHAPE_FIT_ASPECT_STRETCH, LLM, LLM_MODEL, MC_BLOCKS).

Settings are immutable for the lifetime of a job and travel with its JobContext, so two jobs in the same process never
see each other's options. `JobSettings.from_env()` builds the process defaults (API keys, caps) from the environment;
per-job options from the API are layered on top with `settings.with_options(...)`."""
from __future__ import annotations

import dataclasses
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent
DEFAULT_DATA_DIR = REPO_DIR / "data"
# block dataset (derived colour statistics only): process-wide, loaded once at import by mc_map / mc_render
DATA_DIR = os.environ.get("BLOXY_DATA_DIR") or str(DEFAULT_DATA_DIR)


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _env_float(name: str, default: Optional[float]) -> Optional[float]:
    v = os.environ.get(name)
    return float(v) if v not in (None, "") else default


@dataclass(frozen=True)
class JobSettings:
    # --- credentials (never serialised into job outputs) ---
    fal_key: Optional[str] = field(default=None, repr=False)
    anthropic_api_key: Optional[str] = field(default=None, repr=False)

    # --- spend guard ---
    cost_cap_usd: float = 0.80

    # --- vision LLM (Anthropic SDK) ---
    llm_model: str = "claude-haiku-5-5"
    llm_input_usd_per_mtok: float = 0.10       # Haiku 5.5, prompts <= 100k tokens
    llm_output_usd_per_mtok: float = 0.50
    llm_long_input_usd_per_mtok: float = 0.50  # prompts > 100k tokens
    llm_long_output_usd_per_mtok: float = 2.50
    llm_max_tokens: int = 4096
    llm_timeout_s: float = 300.0
    no_llm: bool = False                       # image-only feature detection ($0 rebuilds); parts list still needs the LLM

    # --- fal.ai ---
    text_to_image_model: str = "fal-ai/nano-banana"
    sheet_model: str = "fal-ai/nano-banana/edit"
    sheet_mode: str = "views"                  # "views": four single-view drawings assembled into a sheet; "sheet": one 4-panel sheet
    single_subject: bool = True                # one subject per drawing: cut a multi-figure photo down to one, count figures per generated view
    single_subject_redraws: int = 2            # extra redraws of a view that still shows several figures (each ~one sheet_model call)
    single_subject_strict: bool = False        # a view still showing several figures after the redraws fails the job (default: keep the largest figure)
    mesh_model: str = "tripo3d/tripo/v2.5/multiview-to-3d"   # or "hyper3d/lowpoly/image-to-3d"
    mesh_faces: int = 4000                     # hyper3d only

    # --- geometry / mapping options ---
    subject_hint: Optional[str] = None         # e.g. "stone mosque"; defaults to "building"
    glass: bool = True                         # glass panes only inside detected window openings
    sym_z: bool = False                        # also repair front/back symmetry noise (off for structures)
    aspect_stretch: bool = False               # legacy drawing-aspect x/z stretch (diagnostic only by default)
    peaks: bool = True                         # rebuild clipped tower caps / spires drawn above the mesh
    stencil_templates: str = "default"         # stamp_v2 templates: "default" (not flagged), "all", or a comma list
    stencil_guard: bool = True                 # undo a template whose result fails its runtime acceptance check
    blocks_per_metre: float = 1.0              # 1 = player scale (1 block = 1 m); 2 doubles the resolution of small subjects
    max_height_m: float = 150.0                # height ceiling in blocks (shape_fit.load_scale; never above the world limit)
    subvoxel_budget: float = 4e7               # shape_fit halves its sub-voxel R (8 -> 4 -> 2) until W*H*D*R^3 <= this

    # --- data ---
    bake_table_path: Optional[str] = None      # optional {block_id: {top|side|bottom: [16 hex|null]}}; else flat colours
    rembg_model: str = "isnet-general-use"

    # --- runtime ---
    release_rembg: bool = True                 # drop the rembg ONNX session after each stage (frees ~0.9 GB between uses)
    render_workers: int = 1                    # >1 forks a process pool for camera-fit renders (only from a single-threaded worker)

    def with_options(self, **opts: Any) -> "JobSettings":
        known = {f.name for f in dataclasses.fields(self)}
        clean = {k: v for k, v in opts.items() if k in known and v is not None}
        return dataclasses.replace(self, **clean)

    def public_dict(self) -> dict:
        """settings without credentials (safe to write into job metadata)"""
        d = dataclasses.asdict(self)
        d.pop("fal_key", None)
        d.pop("anthropic_api_key", None)
        return d

    @classmethod
    def from_env(cls) -> "JobSettings":
        base = cls()
        return dataclasses.replace(
            base,
            fal_key=os.environ.get("FAL_KEY") or None,
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
            cost_cap_usd=_env_float("COST_CAP_USD", base.cost_cap_usd),
            llm_model=os.environ.get("BLOXY_LLM_MODEL", base.llm_model),
            llm_input_usd_per_mtok=_env_float("BLOXY_LLM_INPUT_USD_PER_MTOK", base.llm_input_usd_per_mtok),
            llm_output_usd_per_mtok=_env_float("BLOXY_LLM_OUTPUT_USD_PER_MTOK", base.llm_output_usd_per_mtok),
            no_llm=_env_bool("BLOXY_NO_LLM", base.no_llm),
            text_to_image_model=os.environ.get("BLOXY_TEXT_TO_IMAGE_MODEL", base.text_to_image_model),
            sheet_mode=os.environ.get("BLOXY_SHEET_MODE", base.sheet_mode),
            mesh_model=os.environ.get("BLOXY_MESH_MODEL", base.mesh_model),
            single_subject=_env_bool("BLOXY_SINGLE_SUBJECT", base.single_subject),
            single_subject_redraws=int(os.environ.get("BLOXY_SINGLE_SUBJECT_REDRAWS", base.single_subject_redraws)),
            single_subject_strict=_env_bool("BLOXY_SINGLE_SUBJECT_STRICT", base.single_subject_strict),
            bake_table_path=os.environ.get("BLOXY_BAKE_TABLE") or None,
            render_workers=int(os.environ.get("BLOXY_RENDER_WORKERS", base.render_workers)),
            blocks_per_metre=_env_float("BLOXY_BLOCKS_PER_METRE", base.blocks_per_metre),
            max_height_m=_env_float("BLOXY_MAX_HEIGHT_M", base.max_height_m),
            subvoxel_budget=_env_float("BLOXY_SUBVOXEL_BUDGET", base.subvoxel_budget),
            release_rembg=_env_bool("BLOXY_RELEASE_REMBG", base.release_rembg),
        )
