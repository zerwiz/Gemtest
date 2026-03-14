# Vertex AI image generation for social posts

Generate product images using **Vertex AI** (Imagen / image-generation models) and use them in drafts and when publishing to Instagram, X, or LinkedIn.

---

## Prerequisites

1. **Google Cloud project & Vertex AI API**  
   Create or select a project in [Google Cloud Console](https://console.cloud.google.com), then enable the **Vertex AI API**:  
   **[Enable Vertex AI API](https://console.cloud.google.com/apis/library/aiplatform.googleapis.com)** (opens the API library page for your project).

2. **Authentication** (no API key; use one of these)  
   - **Application Default Credentials:** run `gcloud auth application-default login` (uses your user credentials). See [Google Cloud auth docs](https://cloud.google.com/docs/authentication/application-default-credentials).  
   - **Service account:** Create a service account and download a JSON key, then set `GOOGLE_APPLICATION_CREDENTIALS` to the key file path. **[Create service account & key](https://console.cloud.google.com/iam-admin/serviceaccounts)** (IAM → Service accounts → Create → Keys → Add key → JSON).

3. **Python**  
   The backend installs `google-cloud-aiplatform` from `requirements.txt`.

---

## When Vertex vs local image

| Condition | Used for `POST /image-generate` |
|----------|---------------------------------|
| **Vertex AI** | `USE_SELF_HOSTED_IMAGE_AI` is **not** set to `1`/`true`/`yes` (or is unset). Requires `GOOGLE_CLOUD_PROJECT` and Vertex AI API enabled. |
| **Local (self-hosted)** | `USE_SELF_HOSTED_IMAGE_AI` is set to `1` or `true` or `yes`, and `SELF_HOSTED_IMAGE_API_URL` is set (e.g. Stable Diffusion at `http://localhost:7860`). |

So: **Vertex runs when the local image option is off.** Turn off “Use self-hosted image” in Settings (or leave `USE_SELF_HOSTED_IMAGE_AI` unset) to use Vertex/Imagen.

---

## Configuration

Set these in **Settings** (dashboard) or in your env (e.g. `configs/dev.env`):

| Variable | Purpose |
|----------|---------|
| `GOOGLE_CLOUD_PROJECT` | Your GCP project ID (required for image generation). |
| `VERTEX_AI_LOCATION` | Region (default `us-central1`). |
| `VERTEX_IMAGE_MODEL` | Model ID (default `image-generation-006`). Other options may include `imagen-3.0-generate-002`, `imagen-3.0-fast-generate-001`; see [Vertex AI Imagen docs](https://cloud.google.com/vertex-ai/generative-ai/docs/image/generate-images). |

---

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/image-generate` | Generate a product image. Body: `product_id` (to use catalog product) or `product_name` + `description`; optional `aspect_ratio` (`1:1`, `16:9`, `9:16`, `4:3`, `3:4`), `concept` (e.g. from `/image-concept`). Returns `{ path, url, filename }`. |
| GET | `/generated/{filename}` | Serve a generated image (e.g. for draft preview or as image_url when API is same origin). |

**Example**

```bash
# Generate image for product "widget-1" (from catalog), 1:1 for Instagram
curl -X POST http://127.0.0.1:5000/image-generate \
  -H "Content-Type: application/json" \
  -d '{"product_id": "widget-1", "aspect_ratio": "1:1"}'

# Response: {"path": ".../data/generated/widget-1_1234567890.png", "url": "/generated/widget-1_1234567890.png", "filename": "..."}
```

Use `image_url: "http://YOUR_HOST:5000/generated/..."` in drafts when publishing; Instagram requires a **publicly reachable** URL, so in production you must expose the API or upload the file to a public bucket/CDN.

---

## Integration workflow

1. **Extract data** – Product specs from your catalog (or pass name/description in the request).
2. **Generate text** – Use Gemini (e.g. `/drafts/generate`) to create the social caption.
3. **Generate image** – Call `POST /image-generate` with `product_id` (or name + description) and desired `aspect_ratio`:
   - **1:1** – Instagram, LinkedIn.
   - **16:9** – X (Twitter) landscape.
4. **Draft** – Save the caption and set the draft’s `image_url` to the returned URL (e.g. `http://localhost:5000/generated/xxx.png` if the API is reachable at that host).
5. **Publish** – Use the existing publish flow; the image is downloaded from `image_url` when posting to X and LinkedIn; Instagram requires the URL to be publicly accessible.

---

## Constraints

- **Safety filters** – Vertex may return no image for some content (e.g. certain medical or restricted goods). The API responds with an error; adjust the product description or concept if needed.
- **Resolution / aspect ratio** – Always set `aspect_ratio` in the request (e.g. `1:1` for Instagram, `16:9` for X) to avoid manual cropping.
- **Public URL for Instagram** – Meta fetches the image from `image_url`. For local development, use a tunnel (e.g. ngrok) or upload the generated file to a public URL and set that as `image_url` before publishing.
