"""
LinkedIn publisher: register asset (image) -> upload -> create share.
Credentials from Settings or LINKEDIN_ACCESS_TOKEN, LINKEDIN_PERSON_URN env.
"""
import requests
from pathlib import Path
from .base import PublisherResult

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k): return os.environ.get(k) or ""

API_BASE = "https://api.linkedin.com/v2"


def _download_image(image_url: str, save_dir: Path) -> Path | None:
    """Download image to local file; return path or None."""
    try:
        r = requests.get(image_url, timeout=15)
        r.raise_for_status()
        save_dir.mkdir(parents=True, exist_ok=True)
        path = save_dir / "linkedin_upload.jpg"
        path.write_bytes(r.content)
        return path
    except Exception:
        return None


def post_to_linkedin(caption: str, image_url: str, image_path: Path | None = None) -> PublisherResult:
    """
    Create a LinkedIn share (post) with one image.
    Registers upload URL, uploads binary, then creates share referencing the asset.
    """
    token = get_setting("LINKEDIN_ACCESS_TOKEN")
    person_urn = get_setting("LINKEDIN_PERSON_URN")
    if not token:
        return PublisherResult(
            platform="linkedin",
            success=False,
            error="LINKEDIN_ACCESS_TOKEN not set",
        )
    if not person_urn:
        return PublisherResult(
            platform="linkedin",
            success=False,
            error="LINKEDIN_PERSON_URN not set (e.g. urn:li:person:xxx)",
        )

    path = image_path
    if not path and image_url:
        tmp_dir = Path(__file__).resolve().parent.parent / "tmp"
        path = _download_image(image_url, tmp_dir)
    if not path or not path.exists():
        return PublisherResult(
            platform="linkedin",
            success=False,
            error="No image file available for LinkedIn upload",
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    try:
        # 1. Register upload (initializeUpload)
        register_url = "https://api.linkedin.com/v2/assets?action=registerUpload"
        register_payload = {
            "registerUploadRequest": {
                "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                "owner": person_urn,
                "serviceRelationships": [
                    {"relationshipType": "OWNER", "identifier": "urn:li:userGeneratedContent"},
                ],
            },
        }
        r = requests.post(register_url, json=register_payload, headers=headers, timeout=30)
        r.raise_for_status()
        reg = r.json()
        upload_url = (
            reg.get("value", {})
            .get("uploadMechanism", {})
            .get("com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest", {})
            .get("uploadUrl")
        )
        asset_id = reg.get("value", {}).get("asset")
        if not upload_url or not asset_id:
            return PublisherResult(
                platform="linkedin",
                success=False,
                error="Missing uploadUrl or asset in register response",
                raw=reg,
            )

        # 2. Upload binary
        with open(path, "rb") as f:
            r2 = requests.put(
                upload_url,
                data=f,
                headers={"Authorization": f"Bearer {token}"},
                timeout=60,
            )
        r2.raise_for_status()

        # 3. Create share (post)
        share_url = f"{API_BASE}/ugcPosts"
        share_payload = {
            "author": person_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": caption},
                    "shareMediaCategory": "IMAGE",
                    "media": [{"status": "READY", "media": asset_id}],
                },
            },
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
        }
        r3 = requests.post(share_url, json=share_payload, headers=headers, timeout=30)
        r3.raise_for_status()
        share_data = r3.json()
        post_id = share_data.get("id")

        return PublisherResult(
            platform="linkedin",
            success=True,
            post_id=post_id,
            raw=share_data,
        )
    except requests.RequestException as e:
        return PublisherResult(platform="linkedin", success=False, error=str(e))
