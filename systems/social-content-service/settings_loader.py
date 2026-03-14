"""
Load and save app settings (Gemini, social accounts).
When USE_SQLITE is enabled, settings are stored in the SQLite database; otherwise in data/settings.json.
Env vars override for deployment.
"""
import os
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = SERVICE_DIR / "data" / "settings.json"

try:
    from database import is_db_enabled, db_get_all_settings, db_save_settings as db_save
except ImportError:
    is_db_enabled = lambda: False
    db_get_all_settings = lambda: {}
    db_save = lambda _: None

# Map frontend field names to storage keys (same as env var names for get_setting)
SETTINGS_KEYS = {
    "gemini_api_key": "GOOGLE_API_KEY",
    "google_cloud_project": "GOOGLE_CLOUD_PROJECT",
    "vertex_ai_location": "VERTEX_AI_LOCATION",
    "vertex_image_model": "VERTEX_IMAGE_MODEL",
    "brand_voice": "BRAND_VOICE",
    "meta_page_access_token": "META_PAGE_ACCESS_TOKEN",
    "meta_app_id": "META_APP_ID",
    "meta_app_secret": "META_APP_SECRET",
    "instagram_account_id": "INSTAGRAM_ACCOUNT_ID",
    "x_api_key": "X_API_KEY",
    "x_api_secret": "X_API_SECRET",
    "x_bearer_token": "X_BEARER_TOKEN",
    "x_access_token": "X_ACCESS_TOKEN",
    "x_access_token_secret": "X_ACCESS_TOKEN_SECRET",
    "linkedin_access_token": "LINKEDIN_ACCESS_TOKEN",
    "linkedin_refresh_token": "LINKEDIN_REFRESH_TOKEN",
    "linkedin_client_id": "LINKEDIN_CLIENT_ID",
    "linkedin_client_secret": "LINKEDIN_CLIENT_SECRET",
    "linkedin_person_urn": "LINKEDIN_PERSON_URN",
    "video_model": "VIDEO_MODEL",
    "video_storage_path": "VIDEO_STORAGE_PATH",
    # Shorts publishing (TikTok, Instagram Reels, YouTube Shorts)
    "tiktok_access_token": "TIKTOK_ACCESS_TOKEN",
    "youtube_client_id": "YOUTUBE_CLIENT_ID",
    "youtube_client_secret": "YOUTUBE_CLIENT_SECRET",
    "youtube_refresh_token": "YOUTUBE_REFRESH_TOKEN",
    "public_video_base_url": "PUBLIC_VIDEO_BASE_URL",
    # Self-hosted AI (Ollama text, local image API)
    "use_self_hosted_text_ai": "USE_SELF_HOSTED_TEXT_AI",
    "self_hosted_text_api_url": "SELF_HOSTED_TEXT_API_URL",
    "self_hosted_text_model": "SELF_HOSTED_TEXT_MODEL",
    "use_self_hosted_image_ai": "USE_SELF_HOSTED_IMAGE_AI",
    "self_hosted_image_api_url": "SELF_HOSTED_IMAGE_API_URL",
}


def _load_raw() -> dict:
    if is_db_enabled():
        return db_get_all_settings()
    if not SETTINGS_FILE.exists():
        return {}
    try:
        import json
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def get_setting(key: str) -> str:
    """Return value from settings file or environment. Env takes precedence."""
    raw = _load_raw()
    val = raw.get(key)
    if val is not None and str(val).strip():
        return str(val).strip()
    return (os.environ.get(key) or "").strip()


def save_settings(updates: dict) -> None:
    """Merge updates into database or settings file. Keys can be frontend names (gemini_api_key) or env names (GOOGLE_API_KEY)."""
    import json
    raw = _load_raw()
    for k, v in updates.items():
        if v is None:
            continue
        storage_key = SETTINGS_KEYS.get(k, k)
        raw[storage_key] = v if isinstance(v, str) else str(v)
    if is_db_enabled():
        db_save(raw)
        return
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(raw, indent=2), encoding="utf-8")


def get_connection_status() -> dict:
    """Return which services are connected (have a value set). No secrets."""
    raw = _load_raw()
    def has(k: str) -> bool:
        v = raw.get(k) or os.environ.get(k)
        return bool(v and str(v).strip())

    # Expose non-secret values so the UI can pre-fill Settings form
    def val(k: str) -> str:
        return (raw.get(k) or os.environ.get(k) or "").strip()

    return {
        "gemini": {"connected": has("GOOGLE_API_KEY")},
        "instagram": {"connected": has("META_PAGE_ACCESS_TOKEN") and has("INSTAGRAM_ACCOUNT_ID")},
        "x": {"connected": has("X_API_KEY") and has("X_API_SECRET") and (has("X_ACCESS_TOKEN") or has("X_BEARER_TOKEN"))},
        "linkedin": {"connected": has("LINKEDIN_ACCESS_TOKEN") and has("LINKEDIN_PERSON_URN")},
        "vertex": {"connected": has("GOOGLE_CLOUD_PROJECT")},
        "brand_voice": get_setting("BRAND_VOICE") or "friendly, professional, enthusiastic",
        "shorts_instagram": {"connected": has("META_PAGE_ACCESS_TOKEN") and has("INSTAGRAM_ACCOUNT_ID")},
        "shorts_tiktok": {"connected": has("TIKTOK_ACCESS_TOKEN")},
        "shorts_youtube": {"connected": has("YOUTUBE_CLIENT_ID") and has("YOUTUBE_CLIENT_SECRET") and has("YOUTUBE_REFRESH_TOKEN")},
        "self_hosted_text": {"connected": has("USE_SELF_HOSTED_TEXT_AI") and (has("SELF_HOSTED_TEXT_API_URL") or True)},
        "self_hosted_image": {"connected": has("USE_SELF_HOSTED_IMAGE_AI") and has("SELF_HOSTED_IMAGE_API_URL")},
        # Pre-fill (non-secret) for Settings UI
        "google_cloud_project": val("GOOGLE_CLOUD_PROJECT"),
        "vertex_ai_location": val("VERTEX_AI_LOCATION"),
        "vertex_image_model": val("VERTEX_IMAGE_MODEL"),
        "use_self_hosted_text_ai": "1" if (val("USE_SELF_HOSTED_TEXT_AI") or "").lower() in ("1", "true", "yes") else "0",
        "self_hosted_text_api_url": val("SELF_HOSTED_TEXT_API_URL"),
        "self_hosted_text_model": val("SELF_HOSTED_TEXT_MODEL"),
        "use_self_hosted_image_ai": "1" if (val("USE_SELF_HOSTED_IMAGE_AI") or "").lower() in ("1", "true", "yes") else "0",
        "self_hosted_image_api_url": val("SELF_HOSTED_IMAGE_API_URL"),
        "video_model": val("VIDEO_MODEL"),
        "video_storage_path": val("VIDEO_STORAGE_PATH"),
        "public_video_base_url": val("PUBLIC_VIDEO_BASE_URL"),
    }
