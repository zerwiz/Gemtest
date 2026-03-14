"""
Token refresh for Meta (Page/IG) and LinkedIn.
X (Twitter): OAuth 1.0a tokens do not expire; OAuth 2.0 refresh is documented in docs/TOKEN_REFRESH.md.
"""
import logging
from typing import Literal

logger = logging.getLogger(__name__)

try:
    from settings_loader import get_setting, save_settings
except ImportError:
    def get_setting(k: str) -> str:
        import os
        return (os.environ.get(k) or "").strip()
    def save_settings(_: dict) -> None:
        pass

GRAPH_BASE = "https://graph.facebook.com/v18.0"
LINKEDIN_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"


def refresh_meta_token() -> dict:
    """
    Exchange current Meta token for long-lived and update Page token for IG.
    Requires: META_APP_ID, META_APP_SECRET, and either META_PAGE_ACCESS_TOKEN (user or page token)
    and INSTAGRAM_ACCOUNT_ID (to pick the right page).
    Saves new long-lived Page access token to settings.
    """
    app_id = get_setting("META_APP_ID")
    app_secret = get_setting("META_APP_SECRET")
    current_token = get_setting("META_PAGE_ACCESS_TOKEN")
    ig_account_id = get_setting("INSTAGRAM_ACCOUNT_ID")

    if not app_id or not app_secret:
        return {"success": False, "error": "META_APP_ID and META_APP_SECRET required for refresh"}
    if not current_token:
        return {"success": False, "error": "META_PAGE_ACCESS_TOKEN not set"}

    try:
        import requests
    except ImportError:
        return {"success": False, "error": "requests required"}

    # 1) Exchange for long-lived user token
    exchange_url = f"{GRAPH_BASE}/oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": current_token,
    }
    r = requests.get(exchange_url, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    long_lived_token = data.get("access_token")
    if not long_lived_token:
        return {"success": False, "error": "No access_token in exchange response", "raw": data}

    # 2) Get Page tokens; pick the one for our Instagram account
    accounts_url = f"{GRAPH_BASE}/me/accounts"
    acc_params = {
        "fields": "id,name,access_token,instagram_business_account",
        "access_token": long_lived_token,
    }
    r2 = requests.get(accounts_url, params=acc_params, timeout=30)
    r2.raise_for_status()
    acc_data = r2.json()
    pages = acc_data.get("data") or []

    page_token_to_save = None
    for page in pages:
        ig_info = page.get("instagram_business_account")
        if ig_info and isinstance(ig_info, dict) and ig_info.get("id") == ig_account_id:
            page_token_to_save = page.get("access_token")
            break
        if ig_info and isinstance(ig_info, str) and ig_info == ig_account_id:
            page_token_to_save = page.get("access_token")
            break
    if not page_token_to_save and pages:
        # Fallback: use first page token if we don't have IG id or no match
        page_token_to_save = pages[0].get("access_token")

    if page_token_to_save:
        save_settings({"META_PAGE_ACCESS_TOKEN": page_token_to_save})
        return {"success": True, "message": "Page access token updated"}
    # No pages or no matching page; still save long-lived user token so API calls can use it if they accept user token
    save_settings({"META_PAGE_ACCESS_TOKEN": long_lived_token})
    return {"success": True, "message": "Long-lived token saved (no matching Page for INSTAGRAM_ACCOUNT_ID)"}


def refresh_linkedin_token() -> dict:
    """
    Exchange LinkedIn refresh_token for new access_token and save it.
    Requires: LINKEDIN_REFRESH_TOKEN, LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET.
    Note: Refresh tokens are only issued to approved Marketing Developer Platform partners.
    """
    refresh_token = get_setting("LINKEDIN_REFRESH_TOKEN")
    client_id = get_setting("LINKEDIN_CLIENT_ID")
    client_secret = get_setting("LINKEDIN_CLIENT_SECRET")

    if not refresh_token or not client_id or not client_secret:
        return {
            "success": False,
            "error": "LINKEDIN_REFRESH_TOKEN, LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET required for refresh",
        }

    try:
        import requests
    except ImportError:
        return {"success": False, "error": "requests required"}

    payload = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
        "client_secret": client_secret,
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    r = requests.post(LINKEDIN_TOKEN_URL, data=payload, headers=headers, timeout=30)
    if r.status_code != 200:
        try:
            err = r.json()
        except Exception:
            err = r.text
        return {"success": False, "error": f"LinkedIn token API error: {r.status_code}", "raw": err}

    data = r.json()
    new_access = data.get("access_token")
    if not new_access:
        return {"success": False, "error": "No access_token in response", "raw": data}

    save_settings({"LINKEDIN_ACCESS_TOKEN": new_access})
    new_refresh = data.get("refresh_token")
    if new_refresh:
        save_settings({"LINKEDIN_REFRESH_TOKEN": new_refresh})
    return {"success": True, "message": "Access token updated"}


def refresh_platform_token(platform: Literal["meta", "linkedin"]) -> dict:
    if platform == "meta":
        return refresh_meta_token()
    if platform == "linkedin":
        return refresh_linkedin_token()
    return {"success": False, "error": f"Unknown platform: {platform}"}
