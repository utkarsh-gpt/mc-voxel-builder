"""fal.ai calls for one job: per-job API key (fal_client.SyncClient, no process-wide FAL_KEY needed), list-price cost
booked in the job's ledger BEFORE each request (the request is not sent if it would break the cost cap)."""
from __future__ import annotations

import os
import urllib.request

from .context import current, PipelineError

# list prices (USD per call) used for the ledger; keep in sync with fal.ai pricing
COST = {
    "fal-ai/nano-banana": 0.039,
    "fal-ai/nano-banana/edit": 0.0398,
    "tripo3d/tripo/v2.5/multiview-to-3d": 0.30,
    "hyper3d/lowpoly/image-to-3d": 0.40,           # fal pricing 2026-11-29 (was booked at 0.20)
}


def _client():
    import fal_client
    key = current().settings.fal_key
    if not key:
        raise PipelineError("FAL_KEY is not configured for this job")
    return fal_client.SyncClient(key=key)


def price(model: str) -> float:
    if model not in COST:
        raise PipelineError(f"no list price configured for fal model {model}")
    return COST[model]


def can_afford(model: str) -> bool:
    return current().ledger.remaining() >= price(model) - 1e-9


def call(model: str, args: dict, item: str) -> dict:
    """reserve the list price in the job ledger, then run the fal request (blocking until the result is ready)"""
    client = _client()                                   # fails (no key) before anything is booked
    current().ledger.reserve(f"fal {item}", price(model), kind="fal", model=model)
    current().emit("fal", "running", model=model, item=item)
    return client.subscribe(model, arguments=args, interval=1.0)


def upload(path: str) -> str:
    return _client().upload_file(path)


def download(url: str, dst: str) -> str:
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    tmp = dst + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dst)
    return dst
