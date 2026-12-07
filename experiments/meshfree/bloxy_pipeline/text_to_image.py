"""Optional text-to-image step: a prompt -> one reference photo at <work_dir>/refs/input.png (fal nano-banana by default,
the same model and framing the research pipeline used to make its reference photos). Cost is reserved in the job ledger."""
from .context import p as _p, current, PipelineError
from . import fal_io

STYLE = (" Photorealistic, natural daylight from the upper left, soft shadows. The whole subject is fully visible, centred, "
         "seen from a 3/4 front view slightly from above, isolated on a plain seamless light-grey studio background with nothing "
         "else in the frame: no people, no text, no frame, no sky, no horizon.")


def build_prompt(prompt: str) -> str:
    prompt = (prompt or "").strip()
    if not prompt:
        raise PipelineError("empty prompt")
    return prompt.rstrip(".") + "." + STYLE


def generate(prompt: str, dst: str = "refs/input.png") -> str:
    model = current().settings.text_to_image_model
    res = fal_io.call(model, {"prompt": build_prompt(prompt), "num_images": 1, "output_format": "png", "aspect_ratio": "4:3"},
                      "text-to-image")
    try:
        url = res["images"][0]["url"]
    except (KeyError, IndexError, TypeError):
        raise PipelineError(f"text-to-image returned no image: {str(res)[:300]}")
    return fal_io.download(url, _p(dst))
