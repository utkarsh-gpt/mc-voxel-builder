"""bloxy_pipeline: photo or prompt -> Minecraft build (mc_blocks JSON, .schem, .litematic).

    from bloxy_pipeline import JobContext, JobSettings, run_pipeline
    ctx = JobContext(settings=JobSettings.from_env())
    result = run_pipeline(ctx, image_path="photo.jpg")
"""
from .config import JobSettings
from .context import JobContext, PipelineError
from .ledger import CostCapExceeded, Ledger

__all__ = ["JobContext", "JobSettings", "Ledger", "CostCapExceeded", "PipelineError", "run_pipeline"]
__version__ = "0.1.0"


def run_pipeline(ctx, image_path=None, prompt=None, start="input"):
    from .runner import run_pipeline as _run
    return _run(ctx, image_path=image_path, prompt=prompt, start=start)
