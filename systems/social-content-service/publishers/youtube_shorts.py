"""
YouTube Shorts publisher via YouTube Data API v3.
Requires OAuth 2.0: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN.
Uploads video with metadata (title, description); YouTube treats vertical 9:16 as Shorts.
"""
from pathlib import Path
from .base import PublisherResult

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k): return os.environ.get(k) or ""


def post_short_to_youtube(
    title: str,
    description: str,
    video_path: Path,
    *,
    privacy: str = "public",
    category_id: str = "22",
) -> PublisherResult:
    """
    Upload a video to YouTube (Shorts if 9:16 vertical).
    Uses OAuth2 refresh token to get access token, then resumable upload.
    """
    client_id = get_setting("YOUTUBE_CLIENT_ID")
    client_secret = get_setting("YOUTUBE_CLIENT_SECRET")
    refresh_token = get_setting("YOUTUBE_REFRESH_TOKEN")
    if not all((client_id, client_secret, refresh_token)):
        return PublisherResult(
            platform="youtube_shorts",
            success=False,
            error="YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN must be set in Settings.",
        )

    if not video_path.exists() or not video_path.is_file():
        return PublisherResult(
            platform="youtube_shorts",
            success=False,
            error=f"Video file not found: {video_path}",
        )

    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        return PublisherResult(
            platform="youtube_shorts",
            success=False,
            error="Install google-auth and google-api-python-client for YouTube uploads.",
        )

    try:
        credentials = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
        )
        credentials.refresh(Request())

        youtube = build("youtube", "v3", credentials=credentials)
        body = {
            "snippet": {
                "title": (title or "Short")[:100],
                "description": (description or "")[:5000],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        response = request.execute()
        video_id = response.get("id")
        if not video_id:
            return PublisherResult(
                platform="youtube_shorts",
                success=False,
                error="No video id in YouTube response",
                raw=response,
            )
        return PublisherResult(platform="youtube_shorts", success=True, post_id=video_id, raw=response)
    except Exception as e:
        return PublisherResult(platform="youtube_shorts", success=False, error=str(e))
