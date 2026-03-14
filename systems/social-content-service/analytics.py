"""
Fetch engagement (likes, comments, shares) from platform APIs for published posts.
Used by GET /analytics and refresh endpoint.
"""
from typing import Any

try:
    from settings_loader import get_setting
except ImportError:
    import os
    def get_setting(k: str) -> str:
        return (os.environ.get(k) or "").strip()


def fetch_instagram_engagement(media_id: str) -> dict[str, int | None]:
    """
    Fetch like_count and comments_count for an Instagram media post.
    GET /{media-id}?fields=like_count,comments_count
    """
    token = get_setting("META_PAGE_ACCESS_TOKEN")
    if not token:
        return {"likes": None, "comments": None, "shares": None}
    try:
        import requests
        url = f"https://graph.facebook.com/v18.0/{media_id}"
        params = {"fields": "like_count,comments_count", "access_token": token}
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        return {
            "likes": data.get("like_count"),
            "comments": data.get("comments_count"),
            "shares": None,  # IG media endpoint doesn't expose share count simply
        }
    except Exception:
        return {"likes": None, "comments": None, "shares": None}


def fetch_x_engagement(tweet_id: str) -> dict[str, int | None]:
    """
    Fetch public_metrics for a tweet: like_count, retweet_count, reply_count, quote_count.
    GET /2/tweets/:id?tweet.fields=public_metrics. Uses Bearer or OAuth.
    """
    bearer = get_setting("X_BEARER_TOKEN")
    key = get_setting("X_API_KEY")
    secret = get_setting("X_API_SECRET")
    token = get_setting("X_ACCESS_TOKEN")
    token_secret = get_setting("X_ACCESS_TOKEN_SECRET")
    if not bearer and not all((key, secret, token, token_secret)):
        return {"likes": None, "comments": None, "shares": None}
    try:
        import requests
        url = f"https://api.twitter.com/2/tweets/{tweet_id}"
        params = {"tweet.fields": "public_metrics"}
        if bearer:
            headers = {"Authorization": f"Bearer {bearer}"}
            r = requests.get(url, params=params, headers=headers, timeout=15)
        else:
            from requests_oauthlib import OAuth1
            auth = OAuth1(key, secret, token, token_secret)
            r = requests.get(url, params=params, auth=auth, timeout=15)
        r.raise_for_status()
        data = r.json()
        metrics = (data.get("data") or {}).get("public_metrics") or {}
        return {
            "likes": metrics.get("like_count"),
            "comments": metrics.get("reply_count"),
            "shares": metrics.get("retweet_count"),  # treat retweets as shares
        }
    except Exception:
        return {"likes": None, "comments": None, "shares": None}


def fetch_linkedin_engagement(share_id: str) -> dict[str, int | None]:
    """
    Fetch engagement for a LinkedIn share. Requires r_member_postAnalytics and
    memberCreatorPostAnalytics-style APIs; organization stats use different endpoints.
    Returns nulls if the app does not have the required permissions.
    """
    token = get_setting("LINKEDIN_ACCESS_TOKEN")
    if not token:
        return {"likes": None, "comments": None, "shares": None}
    try:
        import requests
        urn = share_id if share_id.startswith("urn:") else f"urn:li:share:{share_id}"
        # Member Post Statistics (memberCreatorPostAnalytics): REACTION, COMMENT, RESHARE
        url = "https://api.linkedin.com/rest/memberCreatorPostAnalytics"
        headers = {
            "Authorization": f"Bearer {token}",
            "LinkedIn-Version": "202401",
        }
        out = {"likes": None, "comments": None, "shares": None}
        for query_type, key in [("REACTION", "likes"), ("COMMENT", "comments"), ("RESHARE", "shares")]:
            params = {"q": "entity", "entity": urn, "queryType": query_type, "aggregation": "TOTAL"}
            r = requests.get(url, params=params, headers=headers, timeout=15)
            if r.status_code != 200:
                continue
            data = r.json()
            elements = data.get("elements") or []
            if elements and isinstance(elements[0], dict):
                out[key] = elements[0].get("count")
        return out
    except Exception:
        return {"likes": None, "comments": None, "shares": None}


def fetch_engagement(platform: str, post_id: str) -> dict[str, int | None]:
    """Dispatch to platform-specific fetcher. Returns dict with likes, comments, shares (values may be None)."""
    if platform == "instagram":
        return fetch_instagram_engagement(post_id)
    if platform == "x":
        return fetch_x_engagement(post_id)
    if platform == "linkedin":
        return fetch_linkedin_engagement(post_id)
    return {"likes": None, "comments": None, "shares": None}
