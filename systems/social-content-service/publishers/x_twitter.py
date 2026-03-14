"""
X (Twitter) publisher via API v2.
Credentials from Settings or X_* env vars.
"""
import os
import requests
from pathlib import Path
from .base import PublisherResult

try:
    from settings_loader import get_setting
except ImportError:
    def get_setting(k): return os.environ.get(k) or ""

# X API v2: upload media (1.1 upload endpoint is still used for media), then v2 create tweet
UPLOAD_BASE = "https://upload.twitter.com/1.1"
API_BASE = "https://api.twitter.com/2"


def _download_image(image_url: str, save_dir: Path) -> Path | None:
    """Download image from URL to a local file; return path or None."""
    try:
        r = requests.get(image_url, timeout=15)
        r.raise_for_status()
        save_dir.mkdir(parents=True, exist_ok=True)
        path = save_dir / "twitter_upload.jpg"
        path.write_bytes(r.content)
        return path
    except Exception:
        return None


def _oauth1_headers(method: str, url: str, params: dict | None = None, data: dict | None = None) -> dict:
    """Build OAuth 1.0a Authorization header. Simplified: use requests_oauthlib in production."""
    try:
        from requests_oauthlib import OAuth1
        key = get_setting("X_API_KEY")
        secret = get_setting("X_API_SECRET")
        token = get_setting("X_ACCESS_TOKEN")
        token_secret = get_setting("X_ACCESS_TOKEN_SECRET")
        if not all((key, secret, token, token_secret)):
            return {}
        auth = OAuth1(key, secret, token, token_secret)
        # We'll pass auth to requests; no header built here
        return {}
    except ImportError:
        return {}


def post_to_x(caption: str, image_url: str, image_path: Path | None = None) -> PublisherResult:
    """
    Post a tweet with one image.
    If image_path is provided, use it; otherwise try to use image_url (X may require upload from file).
    For reliability we download image_url to a temp path if image_path is None.
    """
    try:
        from requests_oauthlib import OAuth1
    except ImportError:
        return PublisherResult(
            platform="x",
            success=False,
            error="requests_oauthlib required for X: pip install requests_oauthlib",
        )

    key = get_setting("X_API_KEY")
    secret = get_setting("X_API_SECRET")
    token = get_setting("X_ACCESS_TOKEN")
    token_secret = get_setting("X_ACCESS_TOKEN_SECRET")
    if not all((key, secret, token, token_secret)):
        return PublisherResult(
            platform="x",
            success=False,
            error="X OAuth credentials not set (X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET)",
        )

    path = image_path
    if not path and image_url:
        tmp_dir = Path(__file__).resolve().parent.parent / "tmp"
        path = _download_image(image_url, tmp_dir)
    if not path or not path.exists():
        return PublisherResult(
            platform="x",
            success=False,
            error="No image file available for upload",
        )

    auth = OAuth1(key, secret, token, token_secret)
    try:
        # 1. Upload media
        with open(path, "rb") as f:
            files = {"media": f}
            r = requests.post(
                f"{UPLOAD_BASE}/media/upload.json",
                auth=auth,
                files=files,
                timeout=60,
            )
        r.raise_for_status()
        media_data = r.json()
        media_id = media_data.get("media_id_string")
        if not media_id:
            return PublisherResult(
                platform="x",
                success=False,
                error="No media_id in upload response",
                raw=media_data,
            )

        # 2. Create tweet with media
        tweet_url = f"{API_BASE}/tweets"
        payload = {
            "text": caption[:280],
            "media": {"media_ids": [media_id]},
        }
        # v2 API uses Bearer or OAuth 2.0; for OAuth 1.0a user context we may need different auth
        bearer = get_setting("X_BEARER_TOKEN")
        headers = {"Content-Type": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        r2 = requests.post(
            tweet_url,
            json=payload,
            headers=headers,
            auth=auth if not bearer else None,
            timeout=15,
        )
        r2.raise_for_status()
        created = r2.json()
        tweet_id = created.get("data", {}).get("id")

        return PublisherResult(
            platform="x",
            success=True,
            post_id=tweet_id,
            raw=created,
        )
    except requests.RequestException as e:
        return PublisherResult(platform="x", success=False, error=str(e))
