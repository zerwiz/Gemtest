"""
Meta / Instagram publisher via Graph API.
Workflow: create media container (image URL + caption) -> publish container.
Credentials from Settings or META_PAGE_ACCESS_TOKEN, INSTAGRAM_ACCOUNT_ID env.
"""
import requests
from .base import PublisherResult

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k): return os.environ.get(k) or ""

GRAPH_BASE = "https://graph.facebook.com/v18.0"


def post_to_instagram(caption: str, image_url: str) -> PublisherResult:
    """
    Publish a single image post to Instagram Business account.
    image_url must be publicly accessible so Meta can fetch it.
    """
    token = get_setting("META_PAGE_ACCESS_TOKEN")
    account_id = get_setting("INSTAGRAM_ACCOUNT_ID")
    if not token or not account_id:
        return PublisherResult(
            platform="instagram",
            success=False,
            error="META_PAGE_ACCESS_TOKEN or INSTAGRAM_ACCOUNT_ID not set",
        )

    try:
        # Step 1: Create media container
        create_url = f"{GRAPH_BASE}/{account_id}/media"
        create_params = {
            "image_url": image_url,
            "caption": caption,
            "access_token": token,
        }
        r = requests.post(create_url, params=create_params, timeout=30)
        r.raise_for_status()
        data = r.json()
        container_id = data.get("id")
        if not container_id:
            return PublisherResult(
                platform="instagram",
                success=False,
                error="No container id in response",
                raw=data,
            )

        # Step 2: Publish container
        publish_url = f"{GRAPH_BASE}/{account_id}/media_publish"
        publish_params = {"creation_id": container_id, "access_token": token}
        r2 = requests.post(publish_url, params=publish_params, timeout=30)
        r2.raise_for_status()
        pub = r2.json()
        post_id = pub.get("id")

        return PublisherResult(
            platform="instagram",
            success=True,
            post_id=post_id,
            raw=pub,
        )
    except requests.RequestException as e:
        return PublisherResult(
            platform="instagram",
            success=False,
            error=str(e),
        )


def post_reel_to_instagram(caption: str, video_url: str) -> PublisherResult:
    """
    Publish a Reel (short-form video) to Instagram Business account.
    video_url must be publicly accessible so Meta can fetch it (set PUBLIC_VIDEO_BASE_URL or use a public URL).
    """
    token = get_setting("META_PAGE_ACCESS_TOKEN")
    account_id = get_setting("INSTAGRAM_ACCOUNT_ID")
    if not token or not account_id:
        return PublisherResult(
            platform="instagram_reels",
            success=False,
            error="META_PAGE_ACCESS_TOKEN or INSTAGRAM_ACCOUNT_ID not set",
        )

    try:
        create_url = f"{GRAPH_BASE}/{account_id}/media"
        create_params = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "access_token": token,
        }
        r = requests.post(create_url, params=create_params, timeout=30)
        r.raise_for_status()
        data = r.json()
        container_id = data.get("id")
        if not container_id:
            return PublisherResult(
                platform="instagram_reels",
                success=False,
                error="No container id in response",
                raw=data,
            )

        publish_url = f"{GRAPH_BASE}/{account_id}/media_publish"
        publish_params = {"creation_id": container_id, "access_token": token}
        r2 = requests.post(publish_url, params=publish_params, timeout=30)
        r2.raise_for_status()
        pub = r2.json()
        post_id = pub.get("id")

        return PublisherResult(
            platform="instagram_reels",
            success=True,
            post_id=post_id,
            raw=pub,
        )
    except requests.RequestException as e:
        return PublisherResult(
            platform="instagram_reels",
            success=False,
            error=str(e),
        )
