"""
Generate product images using Vertex AI (Imagen / image-generation models).
Requires: Google Cloud project with Vertex AI API enabled, and application default
credentials or GOOGLE_APPLICATION_CREDENTIALS pointing to a service account JSON.

Model: image-generation-006 (or set VERTEX_IMAGE_MODEL, e.g. imagen-3.0-generate-002).
"""
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
GENERATED_DIR = SERVICE_DIR / "data" / "generated"

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k: str) -> str:
        return (os.environ.get(k) or "").strip()


def generate_product_image(
    product_name: str,
    description: str,
    output_path: str | Path,
    *,
    aspect_ratio: str = "1:1",
    concept: str | None = None,
    project_id: str | None = None,
    location: str | None = None,
    model_id: str | None = None,
) -> Path:
    """
    Generate a product image with Vertex AI and save to output_path.
    Returns the path where the image was saved.
    Raises ValueError if project/location not set or if the API returns empty (e.g. safety filters).
    """
    project_id = (project_id or get_setting("GOOGLE_CLOUD_PROJECT") or "").strip()
    location = (location or get_setting("VERTEX_AI_LOCATION") or "us-central1").strip()
    model_id = (model_id or get_setting("VERTEX_IMAGE_MODEL") or "image-generation-006").strip()
    if not project_id:
        raise ValueError("GOOGLE_CLOUD_PROJECT (or Vertex project ID) is required for image generation")

    import vertexai
    from vertexai.preview.vision_models import ImageGenerationModel

    vertexai.init(project=project_id, location=location)
    model = ImageGenerationModel.from_pretrained(model_id)

    desc = (description or "").strip() or "product"
    prompt = f"Professional commercial photography of {product_name}. {desc}. High resolution, studio lighting, clean background."
    if concept and concept.strip():
        prompt = f"{prompt} Visual style: {concept.strip()}"

    images = model.generate_images(
        prompt=prompt,
        number_of_images=1,
        aspect_ratio=aspect_ratio,
    )

    if not images or len(images) == 0:
        raise ValueError(
            "Vertex AI returned no image (e.g. safety filters). Try a different description or check product content."
        )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img = images[0]
    if hasattr(img, "save"):
        img.save(location=str(out), include_generation_parameters=False)
    elif hasattr(img, "_pil_image"):
        img._pil_image.save(str(out))
    elif hasattr(img, "_image_bytes"):
        out.write_bytes(img._image_bytes)
    else:
        raise ValueError("Unsupported image response format from Vertex AI")
    return out
