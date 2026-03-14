"""
TikTok Content Posting API: publish short-form video to TikTok.
Requires TIKTOK_ACCESS_TOKEN (user access token from TikTok for Developers).
Supports PULL_FROM_URL: TikTok fetches video from a public URL.
"""
import time
import requests
from .base import PublisherResult

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k): return os.environ.get(k) or ""

# TikTok Content Posting API (v2)
TIKTOK_API_BASE = "https://open.tiktokapis.com/v2"


def post_short_to_tiktok(caption: str, video_url: str, privacy_level: str = "PUBLIC_TO_EVERYONE") -> PublisherResult:
    """
    Publish a Short to TikTok using PULL_FROM_URL.
    video_url must be publicly accessible. Requires TIKTOK_ACCESS_TOKEN.
    """
    token = get_setting("TIKTOK_ACCESS_TOKEN")
    if not token:
        return PublisherResult(
            platform="tiktok",
            success=False,
            error="TIKTOK_ACCESS_TOKEN not set. Add it in Settings (Shorts / TikTok).",
        )

    try:
        # Initialize upload: TikTok pulls video from URL
        init_url = f"{TIKTOK_API_BASE}/post/publish/inbox/video/init/"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        body = {
            "post_info": {
                "title": (caption or "Short")[:150],
                "privacy_level": privacy_level,
                "disable_duet": False,
                "disable_comment": False,
            },
            "source_info": {
                "source": "PULL_FROM_URL",
                "video_url": video_url,
            },
        }
        r = requests.post(init_url, headers=headers, json=body, timeout=30)
        data = r.json() if r.text else {}

        if r.status_code != 200:
            err = data.get("error", {}).get("message", r.text) or str(r.status_code)
            return PublisherResult(platform="tiktok", success=False, error=err, raw=data)

        publish_id = data.get("data", {}).get("publish_id")
        if not publish_id:
            return PublisherResult(
                platform="tiktok",
                success=False,
                error="No publish_id in response",
                raw=data,
            )

        # Poll publish status (optional; TikTok processes async)
        status_url = f"{TIKTOK_API_BASE}/post/publish/status/fetch/"
        for _ in range(30):
            time.sleep(2)
            sr = requests.post(
                status_url,
                headers=headers,
                json={"publish_id": publish_id},
                timeout=15,
            )
            sdata = sr.json() if sr.text else {}
            status = (sdata.get("data") or {}).get("status")
            if status == "SUCCEED":
                post_id = (sdata.get("data") or {}).get("publish_id") or publish_id
                return PublisherResult(platform="tiktok", success=True, post_id=post_id, raw=sdata)
            if status in ("FAILED", "CANCELLED"):
                return PublisherResult(
                    platform="tiktok",
                    success=False,
                    error=f"TikTok publish {status}",
                    raw=sdata,
                )

        return PublisherResult(
            platform="tiktok",
            success=True,
            post_id=publish_id,
            raw=data,
        )
    except requests.RequestException as e:
        return PublisherResult(platform="tiktok", success=False, error=str(e))
