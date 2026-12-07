"""Vision-LLM calls through the Anthropic Python SDK (no local `claude` / `codex` CLI).

    text, usd = llm.ask(prompt, images=[paths], item="parts")
    data, usd, text = llm.ask_json(prompt, images=[paths], item="features")

Images are attached as base64 content blocks, each preceded by a short "Image k (name)" label so prompts can refer to
"attached image 1". Cost is computed from the returned token usage (settings.llm_* prices) and booked in the job's
ledger; the call is refused up front if a conservative estimate would break the job's cost cap."""
from __future__ import annotations

import base64
import io
import json
import os
import re
import threading
from typing import Iterable, Optional, Sequence

from .context import current

MAX_IMAGE_SIDE = 2000          # px; larger images are downscaled before upload
MAX_IMAGE_BYTES = 4_500_000    # API limit is 5 MB per image (base64-decoded)
LONG_PROMPT_TOKENS = 100_000   # Haiku 5.5 long-prompt price tier

_CLIENTS: dict = {}
_LOCK = threading.Lock()


class LLMUnavailable(RuntimeError):
    pass


def model_name(model: Optional[str] = None) -> str:
    return model or current().settings.llm_model


def _client(api_key: str, timeout: float):
    with _LOCK:
        c = _CLIENTS.get((api_key, timeout))
        if c is None:
            import anthropic
            c = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=2)
            _CLIENTS[(api_key, timeout)] = c
        return c


def image_block(path: str) -> dict:
    """base64 image content block (downscaled / re-encoded when too large)"""
    from PIL import Image
    ext = os.path.splitext(path)[1].lower()
    media = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}.get(ext)
    raw = open(path, "rb").read()
    im = None
    if media is None or len(raw) > MAX_IMAGE_BYTES:
        im = Image.open(io.BytesIO(raw))
    else:
        with Image.open(io.BytesIO(raw)) as probe:
            if max(probe.size) > MAX_IMAGE_SIDE:
                im = Image.open(io.BytesIO(raw))
    if im is not None:
        im = im.convert("RGB")
        if max(im.size) > MAX_IMAGE_SIDE:
            s = MAX_IMAGE_SIDE / max(im.size)
            im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        buf = io.BytesIO(); fmt, media = ("PNG", "image/png") if ext == ".png" else ("JPEG", "image/jpeg")
        im.save(buf, fmt, **({"quality": 92} if fmt == "JPEG" else {"optimize": True}))
        if buf.tell() > MAX_IMAGE_BYTES:
            buf = io.BytesIO(); im.save(buf, "JPEG", quality=85); media = "image/jpeg"
        raw = buf.getvalue()
    return {"type": "image", "source": {"type": "base64", "media_type": media, "data": base64.b64encode(raw).decode("ascii")}}


def price(usage, settings) -> float:
    """USD for one response from its token usage"""
    inp = int(getattr(usage, "input_tokens", 0) or 0)
    cw = int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
    cr = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
    out = int(getattr(usage, "output_tokens", 0) or 0)
    long = (inp + cw + cr) > LONG_PROMPT_TOKENS
    pin = settings.llm_long_input_usd_per_mtok if long else settings.llm_input_usd_per_mtok
    pout = settings.llm_long_output_usd_per_mtok if long else settings.llm_output_usd_per_mtok
    return (inp * pin + cw * pin * 1.25 + cr * pin * 0.1 + out * pout) / 1e6


def estimate(prompt: str, n_images: int, max_tokens: int, settings) -> float:
    """conservative pre-call estimate: ~3.5 chars/token, ~1600 tokens per image, full max_tokens of output"""
    tin = len(prompt) / 3.5 + 1600 * n_images
    return (tin * settings.llm_input_usd_per_mtok + max_tokens * settings.llm_output_usd_per_mtok) / 1e6


def ask(prompt: str, images: Sequence[str] = (), model: Optional[str] = None, item: str = "llm",
        max_tokens: Optional[int] = None, timeout: Optional[float] = None) -> tuple[str, float]:
    ctx = current(); st = ctx.settings
    if not st.anthropic_api_key:
        import shutil
        if shutil.which("claude"):
            return _ask_cli(ctx, st, prompt, images, model, item, max_tokens, timeout)
        raise LLMUnavailable("ANTHROPIC_API_KEY is not configured for this job")
    model = model_name(model); max_tokens = int(max_tokens or st.llm_max_tokens)
    images = [p for p in images if p and os.path.exists(p)]
    ctx.ledger.require(estimate(prompt, len(images), max_tokens, st), f"llm {item}")
    content: list[dict] = []
    for i, p in enumerate(images, 1):
        content.append({"type": "text", "text": f"Image {i} ({os.path.basename(p)}):"})
        content.append(image_block(p))
    content.append({"type": "text", "text": prompt})
    resp = _client(st.anthropic_api_key, float(timeout or st.llm_timeout_s)).messages.create(
        model=model, max_tokens=max_tokens, messages=[{"role": "user", "content": content}])
    text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
    usd = price(resp.usage, st)
    ctx.ledger.record(f"llm {item}", usd, kind="llm", model=model,
                      input_tokens=int(resp.usage.input_tokens or 0), output_tokens=int(resp.usage.output_tokens or 0))
    return text, usd


def _ask_cli(ctx, st, prompt, images, model, item, max_tokens, timeout):
    """LOCAL TRANSPORT ONLY (seed run): same model + prompts through the `claude` CLI when no API key is set; cost = CLI total_cost_usd."""
    import subprocess
    model = model_name(model); max_tokens = int(max_tokens or st.llm_max_tokens)
    images = [os.path.abspath(p) for p in images if p and os.path.exists(p)]
    ctx.ledger.require(estimate(prompt, len(images), max_tokens, st), f"llm {item}")
    lead = "".join(f"Image {i} ({os.path.basename(p)}): view it with the Read tool at {p}\n" for i, p in enumerate(images, 1))
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", lead + prompt, "--allowedTools", "Read"]
    for d in sorted({os.path.dirname(p) for p in images}):
        cmd += ["--add-dir", d]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=float(timeout or st.llm_timeout_s), cwd="/tmp")
    try:
        env = json.loads(r.stdout); text = env.get("result", "") or ""; usd = float(env.get("total_cost_usd") or 0.0)
    except Exception:
        raise LLMUnavailable("claude CLI failed: " + (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ["no output"])[-1][:200])
    ctx.ledger.record(f"llm {item}", usd, kind="llm", model=model, input_tokens=0, output_tokens=0)
    return text, usd


def parse_json(text: str) -> Optional[dict]:
    """first {...} object in a reply (tolerates ```json fences and prose around it)"""
    if not text:
        return None
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I | re.S).strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        return json.loads(t[i:j + 1])
    except Exception:
        return None


def ask_json(prompt: str, images: Iterable[str] = (), **kw) -> tuple[Optional[dict], float, str]:
    text, usd = ask(prompt, list(images), **kw)
    return parse_json(text), usd, text
