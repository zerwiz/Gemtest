"""
Generate Shorts/TikTok-style videos using Veo 3.1 via the Gemini API.
Runs as a long-running background task: start generation, poll until done, then save.
Requires: GOOGLE_API_KEY (Gemini). Optional: VIDEO_MODEL, VIDEO_STORAGE_PATH.
"""
import time
import uuid
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k: str) -> str:
        return (os.environ.get(k) or "").strip()


def _get_storage_dir() -> Path:
    raw = get_setting("VIDEO_STORAGE_PATH") or str(SERVICE_DIR / "data" / "videos")
    p = Path(raw)
    if not p.is_absolute():
        p = SERVICE_DIR / raw.lstrip("./")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _veo_generate_and_save(
    task_id: str,
    prompt: str,
    output_path: Path,
    reference_image_path: str | Path | None = None,
) -> tuple[str, str | None]:
    """
    Call Veo 3.1, poll until done, save to output_path. Updates DB via db_update_video_task_status.
    Returns (status, error_message). status is 'ready' or 'failed'.
    """
    from google import genai
    from google.genai import types

    try:
        from database import db_update_video_task_status
    except ImportError:
        def db_update_video_task_status(tid, status, output_filename=None, error_message=None):
            pass

    api_key = (get_setting("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        return "failed", "GOOGLE_API_KEY is not set"

    model = (get_setting("VIDEO_MODEL") or "veo-3.1-generate-preview").strip()
    client = genai.Client(api_key=api_key)

    config = types.GenerateVideosConfig(aspect_ratio="9:16")
    kwargs = {"model": model, "prompt": prompt, "config": config}

    if reference_image_path:
        path = Path(reference_image_path)
        if not path.is_absolute():
            path = SERVICE_DIR / path
        if path.exists():
            try:
                ref_image = types.Image.from_file(path)
                kwargs["image"] = ref_image
            except Exception:
                pass  # proceed without reference image (SDK may vary)

    try:
        db_update_video_task_status(task_id, "generating")
        operation = client.models.generate_videos(**kwargs)
        poll_interval = 20
        while not operation.done:
            time.sleep(poll_interval)
            operation = client.operations.get(operation)

        generated_video = operation.response.generated_videos[0]
        client.files.download(file=generated_video.video)
        generated_video.video.save(str(output_path))
        db_update_video_task_status(task_id, "ready", output_filename=output_path.name)
        return "ready", None
    except Exception as e:
        db_update_video_task_status(task_id, "failed", error_message=str(e))
        return "failed", str(e)


def run_video_task_background(
    task_id: str,
    prompt: str,
    product_id: str | None = None,
    draft_id: str | None = None,
    reference_image_path: str | Path | None = None,
) -> None:
    """
    Intended to be run in a background thread. Creates output path, calls _veo_generate_and_save.
    """
    storage = _get_storage_dir()
    ext = ".mp4"
    out_name = f"{task_id}{ext}"
    output_path = storage / out_name
    _veo_generate_and_save(task_id, prompt, output_path, reference_image_path)


def generate_task_id() -> str:
    return f"vid_{uuid.uuid4().hex[:16]}"
