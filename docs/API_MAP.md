# API Map – External Services & Endpoints

## Backend / Dashboard API

| Item | Value |
|------|--------|
| **Service** | `systems/social-content-service` (FastAPI) |
| **Base URL** | `http://127.0.0.1:5000` (dashboard calls this) |
| **Storage** | SQLite `data/app.db` by default (`USE_SQLITE=1`); products, drafts, settings, prompts. Set `USE_SQLITE=0` for file-based JSON. |
| **Wiring** | All dashboard buttons and fields (Products, Drafts, Settings, Prompts, Scheduling, Analytics) call real API endpoints and persist to the backend (DB or files). |
| **Products** | `GET /products`, `POST /products` (create), `GET /products/{id}`, `PUT /products/{id}` (update). Dashboard: Add product, Edit, Import/Export. |
| **Analytics** | `GET /analytics` (publish history + engagement); `POST /analytics/refresh` (fetch likes/comments/shares from platforms). Requires SQLite; publish history recorded when drafts are published. |
| **Token refresh** | `POST /settings/refresh-token?platform=meta` \| `linkedin` – refresh Meta Page/IG or LinkedIn access token. See [TOKEN_REFRESH.md](TOKEN_REFRESH.md). |
| **Scheduled posts** | One-off: publish a specific draft at a chosen date/time. `GET/POST/PUT/DELETE /scheduled-posts`; `GET /scheduled-posts/upcoming?month=YYYY-MM`. Calendar shows these; runner publishes due posts every minute when API is up. |
| **Vertex image generation** | `POST /image-generate` (product_id or name+description; aspect_ratio, concept). `GET /generated/{filename}` serves the image. Enable [Vertex AI API](https://console.cloud.google.com/apis/library/aiplatform.googleapis.com); use Application Default Credentials or a service account (no API key). Set `GOOGLE_CLOUD_PROJECT`. See [IMAGE_GENERATION.md](IMAGE_GENERATION.md). |
| **Video (Veo 3.1 Shorts)** | `POST /video/generate` (prompt; optional product_id, draft_id, reference_image_path). Returns `task_id`; poll `GET /video/status/{task_id}` until ready/failed; then `GET /videos/{filename}` to play or download. **Publish Shorts:** `POST /video/publish` (task_id, caption?, instagram, tiktok, youtube) to push to TikTok, Instagram Reels, YouTube. `GET /video/publish-history` lists Short publishes. See [VIDEO_GENERATION.md](VIDEO_GENERATION.md). |

---

## Google Veo (Video Generation)

| Item | Value |
|------|--------|
| **Model** | `veo-3.1-generate-001` (High Fidelity) or `veo-3.1-fast-generate-001` (Vertex AI); Gemini API: `veo-3.1-generate-preview` / `veo-3.1-fast-generate-preview` |
| **Provider** | Vertex AI / Google AI Studio (Gemini API) |
| **Output** | MP4, 24 FPS, 720p or 1080p |
| **Dimensions** | `9:16` (vertical for Shorts) or `16:9` (landscape) |
| **Features** | Text-to-Video, Image-to-Video, native audio generation |
| **Async** | Video is asynchronous: request → process (1–6 min) → download. Backend runs generation in a **background task**; dashboard polls status. |

**Backend (FastAPI):** `POST /video/generate` starts the job and returns `task_id` immediately (no timeout). Poll `GET /video/status/{task_id}` until `status` is `ready` or `failed`; then use `output_url` or `GET /videos/{filename}` to play or download. See [VIDEO_GENERATION.md](VIDEO_GENERATION.md).

---

## Google Gemini (Content Generation)

| Item | Value |
|------|--------|
| **Provider** | Google AI Studio |
| **Docs** | [ai.google.dev](https://ai.google.dev) |
| **Auth** | API key (`GOOGLE_API_KEY`) |
| **Library** | `google-generativeai` (Python) |
| **Model** | `gemini-pro` (text); `gemini-pro-vision` if using images |

---

## Meta (Facebook / Instagram)

| Item | Value |
|------|--------|
| **API** | Graph API |
| **Base URL** | `https://graph.facebook.com/v18.0` (or current version) |
| **Auth** | Facebook App → OAuth → Access token (Page + IG Business account linked) |
| **Permissions** | `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`, `pages_manage_posts` |
| **Workflow** | Create container (image URL + caption) → Publish container |
| **Setup** | [developers.facebook.com](https://developers.facebook.com) – App, App Review for publish |

---

## X (Twitter)

| Item | Value |
|------|--------|
| **API** | X API v2 |
| **Base URL** | `https://api.twitter.com/2` |
| **Auth** | OAuth 2.0 or 1.0a (API Key, Secret, Bearer Token) |
| **Endpoints** | Media upload → `media_id`; then Create Tweet with `media_ids` |
| **Setup** | [developer.twitter.com](https://developer.twitter.com) |

---

## LinkedIn

| Item | Value |
|------|--------|
| **API** | LinkedIn Marketing / Share API |
| **Base URL** | `https://api.linkedin.com/v2` (and upload endpoints) |
| **Auth** | OAuth 2.0 – App on [LinkedIn Developer Portal](https://www.linkedin.com/developers/) |
| **Workflow** | Register upload (image) → Upload binary → Create share (post) with asset URN |

---

## Environment Variables (Summary)

| Variable | Purpose |
|----------|---------|
| `GOOGLE_API_KEY` | Gemini API key |
| `META_PAGE_ACCESS_TOKEN` | Facebook Page access token (IG publishing) |
| `INSTAGRAM_ACCOUNT_ID` | IG Business account ID (from Graph API) |
| `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET`, `X_BEARER_TOKEN` | X API credentials |
| `LINKEDIN_ACCESS_TOKEN` | LinkedIn OAuth access token |
| `META_APP_ID`, `META_APP_SECRET` | Optional; required for Meta token refresh |
| `LINKEDIN_REFRESH_TOKEN`, `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET` | Optional; required for LinkedIn token refresh |
| `PUBLISH_DRAFT_ONLY` | If set, save draft only (no live publish) |
| `GOOGLE_CLOUD_PROJECT` | Required for Vertex AI (e.g. image generation); used for Vertex Veo when applicable. |
| `VIDEO_MODEL` | Veo model (e.g. `veo-3.1-fast-generate-preview` or Vertex `veo-3.1-generate-001`). See [VIDEO_GENERATION.md](VIDEO_GENERATION.md). |
| `VIDEO_STORAGE_PATH` | Path to save generated MP4s (e.g. `data/videos/`). |
| `DEFAULT_VIDEO_DURATION` | Set to `8` (standard for Veo Shorts). |
| **Shorts publishing** | |
| `TIKTOK_ACCESS_TOKEN` | TikTok Content Posting API user access token (Settings). |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | YouTube OAuth for Shorts upload (Settings). |
| `PUBLIC_VIDEO_BASE_URL` | Public base URL for video files (required for Reels and TikTok; e.g. `https://your-domain.com`). |

| **Self-hosted AI** | |
| `USE_SELF_HOSTED_TEXT_AI`, `SELF_HOSTED_TEXT_API_URL`, `SELF_HOSTED_TEXT_MODEL` | Optional. Ollama for text (captions, chat). See [SELF_HOSTED_AI.md](SELF_HOSTED_AI.md). |
| `USE_SELF_HOSTED_IMAGE_AI`, `SELF_HOSTED_IMAGE_API_URL` | Optional. Stable Diffusion (or compatible) API for product images. |

See `configs/dev.env.example` for a full template. Token refresh: [TOKEN_REFRESH.md](TOKEN_REFRESH.md). Self-hosted: [SELF_HOSTED_AI.md](SELF_HOSTED_AI.md).
