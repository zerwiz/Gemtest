# Video generation (Veo 3.1 Shorts / TikTok)

Generate **vertical 9:16**, **~8-second** clips with **Veo 3.1** via the Gemini API for YouTube Shorts or TikTok. Video runs as a **long-running background task** (about 1–6 minutes); the API returns a `task_id` and the dashboard polls for status until the video is ready.

---

## Prerequisites

1. **Gemini API key**  
   Same as for captions/chat: set `GOOGLE_API_KEY` in Settings or env (e.g. `configs/dev.env`).

2. **Python**  
   The backend uses `google-genai` from `requirements.txt` for Veo.

---

## Configuration

Set in **Settings** (dashboard) or env:

| Variable | Purpose |
|----------|---------|
| `GOOGLE_API_KEY` | Required for Veo (Gemini API). |
| `GOOGLE_CLOUD_PROJECT` | Required for Vertex AI Veo access when using Vertex; Gemini API uses `GOOGLE_API_KEY`. |
| `VIDEO_MODEL` | Model ID. Default: `veo-3.1-generate-preview`. For faster/cheaper use `veo-3.1-fast-generate-preview`. Vertex AI: `veo-3.1-generate-001` / `veo-3.1-fast-generate-001`. |
| `VIDEO_STORAGE_PATH` | Path to save generated MP4s (e.g. `data/videos/`). Default: `./data/videos`. |
| `DEFAULT_VIDEO_DURATION` | Set to `8` (standard for Veo Shorts). |

---

## Workflow: Image-to-Video

The most effective way to create high-quality Shorts that match your product is the **Image-to-Video** flow:

1. **Generate image** – Use Vertex (e.g. `POST /image-generate`) or your image pipeline to get a high-quality product shot.
2. **Generate video** – Send that image to Veo as a reference frame via `reference_image_path` in `POST /video/generate`. Veo animates from that image so the product looks consistent.
3. **Add audio in the prompt** – Include a short description of the desired **natively generated audio**, e.g. *"upbeat lo-fi track with coffee shop background noise"* or *"soft product reveal with subtle whoosh"*.

Example body for step 2:

```json
{
  "prompt": "Smooth 360° rotation on a clean surface, soft studio lighting. Upbeat lo-fi track with subtle product reveal.",
  "product_id": "widget-1",
  "reference_image_path": "data/generated/widget-1_123.png"
}
```

---

## Shorts publishing (TikTok, Instagram Reels, YouTube)

Generated Shorts can be **stored** (under `VIDEO_STORAGE_PATH`) and **published** to:

- **Instagram Reels** – same Meta credentials as image posts (`META_PAGE_ACCESS_TOKEN`, `INSTAGRAM_ACCOUNT_ID`). Video must be at a **public URL** (`PUBLIC_VIDEO_BASE_URL`).
- **TikTok** – Content Posting API; set `TIKTOK_ACCESS_TOKEN` in **Settings**. Video is sent via PULL_FROM_URL (public URL required).
- **YouTube Shorts** – YouTube Data API v3 upload; set `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` in **Settings**.

### Settings (dashboard)

In **Settings**, the API returns connection status for Shorts:

- `shorts_instagram` – Reels (uses same Meta/IG credentials).
- `shorts_tiktok` – TikTok (requires `TIKTOK_ACCESS_TOKEN`).
- `shorts_youtube` – YouTube (requires YouTube OAuth credentials).

Configure these in the Settings UI or in `configs/dev.env` (see `configs/dev.env.example`). For Reels and TikTok, **PUBLIC_VIDEO_BASE_URL** must be set to a base URL where `/videos/{filename}` is publicly reachable (e.g. `https://your-domain.com` or your server’s public URL).

### Publish flow

1. Generate a Short: `POST /video/generate` → poll `GET /video/status/{task_id}` until `ready`.
2. Ensure `PUBLIC_VIDEO_BASE_URL` is set (for Reels and TikTok).
3. Call `POST /video/publish` with `task_id`, optional `caption`, and `instagram`, `tiktok`, `youtube` as needed.
4. Check `GET /video/publish-history` for per-task or global Short publish history.

---

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/video/generate` | Start a video job. Body: `prompt` (required), optional `product_id`, `draft_id`, `reference_image_path`. Returns `{ task_id, status: "pending" }`. |
| GET | `/video/status/{task_id}` | Poll until `status` is `ready` or `failed`. When ready, response includes `output_url` and `output_filename`. |
| GET | `/videos/{filename}` | Serve the generated video file (e.g. for playback or download). |
| POST | `/video/publish` | Publish a **ready** Short to TikTok, Instagram Reels, and/or YouTube. Body: `task_id`, optional `caption`, `instagram`, `tiktok`, `youtube` (booleans). |
| GET | `/video/publish-history` | List Short publish history. Optional `?task_id=...` for one task; `?limit=50` for recent. |

**Example: start and poll**

```bash
# Start generation
curl -X POST http://127.0.0.1:5000/video/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "A barista pouring latte art in a cozy café, upbeat jazz and soft espresso hiss"}'
# -> {"task_id": "vid_abc123...", "status": "pending", "message": "Poll GET /video/status/vid_abc123..."}

# Poll status (every 10–20 seconds)
curl http://127.0.0.1:5000/video/status/vid_abc123...
# -> {"task_id": "vid_abc123...", "status": "ready", "output_url": "/videos/vid_abc123....mp4", "output_filename": "vid_abc123....mp4"}

# Play or download
curl -O http://127.0.0.1:5000/videos/vid_abc123....mp4
```

---

## Status flow

| Status | Meaning |
|--------|--------|
| `pending` | Task created; background job not yet started or queued. |
| `generating` | Veo is rendering; poll again in 10–20 s. |
| `ready` | Video saved; use `output_url` to serve or download. |
| `failed` | Error; check `error_message` in the status response. |

---

## Reference image (product → Short)

To keep visual consistency with a product image (e.g. from Vertex Imagen), pass its path as `reference_image_path` in `POST /video/generate`. The service uses it as the **starting frame** for image-to-video (Veo animates from that image). Path can be relative to the service (e.g. `data/generated/product_xyz.png`) or absolute.

**Example**

```json
{
  "prompt": "The product spins slowly on a clean surface with soft studio lighting and subtle ambient music",
  "product_id": "widget-1",
  "reference_image_path": "data/generated/widget-1_123.png"
}
```

---

## Audio prompting

Veo generates **natively synchronized** background music and SFX. Describe the sound you want in the **text prompt**, e.g.:

- *"Upbeat jazz background music with a soft espresso machine hiss"*
- *"Calm piano and light rain ambience"*
- *"Short punchy beat with a satisfying click when the product is revealed"*

---

## Cost (2026)

Rough API pricing: **Fast** (~$0.15/s) and **Standard** (~$0.40/s) per second of generated video. Use `veo-3.1-fast-generate-preview` to reduce cost when appropriate.

---

## Architecture

- **Orchestration**: FastAPI starts the job in a **background thread** so the server does not block. Status is stored in the **video_tasks** table (SQLite).
- **Flow**: `POST /video/generate` → create row (`pending`) → start thread → Veo `generate_videos` (9:16, 8s) → poll `operations.get` every 20s → save file to `VIDEO_STORAGE_PATH` → update row (`ready` or `failed`).
- See [ARCHITECTURE.md](ARCHITECTURE.md) section **5a. Video generation (Veo 3.1 Shorts)** for the sequence diagram.

---

## Prompt template for Shorts

You can combine your **product description** with **cinematic camera movements** in the Veo prompt. Store templates in your prompts system or use this structure when calling `POST /video/generate`:

| Part | Example |
|------|--------|
| **Product/scene** | *"[Product name] on a minimal white surface"* or use the first frame from `reference_image_path`. |
| **Camera/motion** | *"Slow 360° rotation"*, *"Close-up pull back to reveal full product"*, *"Gentle parallax, shallow depth of field"*. |
| **Audio** | *"Upbeat lo-fi background music"*, *"Soft ambient with subtle product reveal sound"*. |

**Example full prompt:**  
*"Premium coffee bag rotating slowly on a marble counter, morning light. Smooth camera orbit. Upbeat jazz with soft espresso machine hiss."*

Use your existing product fields (name, description) from the catalog or from `data/app.db` to fill the scene part; append camera and audio to get consistent, on-brand Shorts.
