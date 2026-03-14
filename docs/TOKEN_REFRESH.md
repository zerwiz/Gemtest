# Token refresh (Meta, LinkedIn, X)

How to refresh or extend access tokens for each platform so publishing and analytics keep working.

---

## Meta (Facebook / Instagram)

**Token types:** Short-lived (~1–2 h) and long-lived user (~60 days). Page access tokens obtained from a long-lived user token **do not expire** for pages you manage.

**Implemented:** The service can exchange the current token for a long-lived one and update the stored Page token used for Instagram.

### Requirements

- **META_APP_ID** – Facebook App ID  
- **META_APP_SECRET** – Facebook App Secret  
- **META_PAGE_ACCESS_TOKEN** – Current token (short-lived user token or existing page token)  
- **INSTAGRAM_ACCOUNT_ID** – Instagram Business account ID (so the correct Page token is chosen)

Set these in **Settings** (dashboard) or as environment variables (e.g. `configs/dev.env`).

### Flow

1. Call `POST /settings/refresh-token?platform=meta` (or run the refresh logic from a cron job).
2. The backend exchanges the current token with the Graph API (`grant_type=fb_exchange_token`), gets a long-lived user token, then calls `GET /me/accounts` with `fields=id,name,access_token,instagram_business_account`.
3. The page whose `instagram_business_account.id` matches **INSTAGRAM_ACCOUNT_ID** is selected and its `access_token` is saved as **META_PAGE_ACCESS_TOKEN**.

If no matching page is found, the long-lived user token is saved instead (you can still use it for Graph calls that accept a user token).

### When to refresh

- After first connecting: if you pasted a **short-lived** user token from the Graph API Explorer or Facebook Login, run refresh once to get a long-lived Page token.
- Optionally: schedule refresh (e.g. every 30 days) if you use a long-lived **user** token and want to extend it; Page tokens from long-lived user tokens do not expire.

---

## LinkedIn

**Token lifespan:** Access tokens last **60 days**. Refresh tokens (when available) last **365 days**.

**Implemented:** The service can exchange a stored refresh token for a new access token and persist it.

**Note:** LinkedIn only issues refresh tokens to approved **Marketing Developer Platform (MDP)** partners. If your app is not in the program, you must re-run the OAuth authorization flow when the access token expires.

### Requirements (for refresh)

- **LINKEDIN_REFRESH_TOKEN** – Refresh token from the initial OAuth flow  
- **LINKEDIN_CLIENT_ID** – OAuth app client ID  
- **LINKEDIN_CLIENT_SECRET** – OAuth app client secret  

Set these in **Settings** or as environment variables. The dashboard does not expose refresh-token flow; obtain the refresh token from your OAuth callback and store it (e.g. via env or Settings API).

### Flow

1. Call `POST /settings/refresh-token?platform=linkedin`.
2. The backend sends `POST https://www.linkedin.com/oauth/v2/accessToken` with `grant_type=refresh_token`, `refresh_token`, `client_id`, `client_secret`.
3. The new **access_token** (and optionally new **refresh_token**) is saved to settings.

### When to refresh

- Before the access token expires (e.g. run refresh every 30–45 days), or on a 401 from the LinkedIn API.

---

## X (Twitter)

**Implemented:** No automatic refresh in code. Behaviour is documented below.

### OAuth 1.0a (current publishing path)

- **X_API_KEY**, **X_API_SECRET**, **X_ACCESS_TOKEN**, **X_ACCESS_TOKEN_SECRET**  
- Access token and secret **do not expire** until the user revokes app access in X settings.  
- **No refresh needed** for 1.0a; just ensure credentials are set.

### OAuth 2.0 (e.g. Bearer or PKCE)

- If you use **X_BEARER_TOKEN** (App-only or OAuth 2.0):  
  - App-only Bearer tokens do not expire.  
  - OAuth 2.0 user tokens can have refresh tokens depending on product tier.  
- To refresh OAuth 2.0 user tokens, use X’s token endpoint and store the new access (and refresh) token. This is not implemented in this service; implement in your own flow or see [X API OAuth 2.0 documentation](https://developer.x.com/en/docs/authentication/oauth-2-0).

### Summary

| Auth type        | Expiry        | Action in this repo        |
|------------------|---------------|----------------------------|
| OAuth 1.0a       | No expiry     | None; document only        |
| OAuth 2.0 Bearer | No expiry     | None; document only        |
| OAuth 2.0 user   | Depends       | Document; implement elsewhere if needed |

---

## API

| Method | Endpoint                          | Description                    |
|--------|-----------------------------------|--------------------------------|
| POST   | `/settings/refresh-token?platform=meta`    | Refresh Meta Page/IG token    |
| POST   | `/settings/refresh-token?platform=linkedin` | Refresh LinkedIn access token |

Responses: `200` with `{"success": true, "message": "..."}` or `400` with `{"detail": "..."}` on failure.
