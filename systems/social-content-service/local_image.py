"""
Generate product images using a self-hosted API (e.g. Stable Diffusion WebUI / Automatic1111).
Set USE_SELF_HOSTED_IMAGE_AI=1 and SELF_HOSTED_IMAGE_API_URL (e.g. http://localhost:7860).
Expects /sdapi/v1/txt2img (A1111-compatible) or a simple POST that returns PNG.
"""
import base64
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
GENERATED_DIR = SERVICE_DIR / "data" / "generated"

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k: str) -> str:
        return (os.environ.get(k) or "").strip()


def _use_self_hosted_image() -> bool:
    v = (get_setting("USE_SELF_HOSTED_IMAGE_AI") or "").strip().lower()
    return v in ("1", "true", "yes")


def _aspect_to_size(aspect_ratio: str) -> tuple[int, int]:
    """Map aspect ratio to width, height (SD often uses 512/768 multiples)."""
    ar = (aspect_ratio or "1:1").strip().lower()
    if ar == "16:9":
        return 768, 432
    if ar == "9:16":
        return 432, 768
    if ar == "4:3":
        return 640, 512
    if ar == "3:4":
        return 512, 640
    return 512, 512  # 1:1


def generate_product_image_local(
    product_name: str,
    description: str,
    output_path: str | Path,
    *,
    aspect_ratio: str = "1:1",
    concept: str | None = None,
) -> Path:
    """
    Generate a product image via self-hosted API (e.g. Stable Diffusion) and save to output_path.
    Uses SELF_HOSTED_IMAGE_API_URL + /sdapi/v1/txt2img (Automatic1111-style).
    """
    import requests

    base = (get_setting("SELF_HOSTED_IMAGE_API_URL") or "").strip().rstrip("/")
    if not base:
        raise ValueError("SELF_HOSTED_IMAGE_API_URL is required for self-hosted image generation")

    prompt = f"Professional commercial photography of {product_name}. {description or 'product'}. High resolution, studio lighting, clean background."
    if concept and concept.strip():
        prompt = f"{prompt} Visual style: {concept.strip()}"

    width, height = _aspect_to_size(aspect_ratio)
    url = f"{base}/sdapi/v1/txt2img"
    payload = {
        "prompt": prompt,
        "negative_prompt": "blurry, low quality, distorted, watermark, text",
        "width": width,
        "height": height,
        "steps": 25,
        "cfg_scale": 7,
    }

    try:
        r = requests.post(url, json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise ValueError(f"Self-hosted image API error: {e}") from e

    images = data.get("images")
    if not images or not isinstance(images, list):
        raise ValueError("Self-hosted API returned no images")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = base64.b64decode(images[0])
    out.write_bytes(raw)
    return out
