# Self-Hosted AI (Optional)

Run **text generation** and **image generation** entirely on your own hardware using Docker. No Google Gemini or Vertex AI required for captions or product images.

---

## What the system needs

| Capability | Cloud (default) | Self-hosted option | Purpose |
|------------|-----------------|--------------------|---------|
| **Text generation** | Google Gemini | **Ollama** (LLaMA, Mistral, etc.) | Social post captions, chat, image concepts |
| **Image generation** | Vertex AI (Imagen) | **Stable Diffusion** or compatible API | Product photos for drafts and posts |
| **Video (Shorts)** | Veo 3.1 (Gemini API) | *(optional; not in self-hosted stack)* | YouTube Shorts / TikTok / Reels |

When self-hosted text and image are enabled, the system has everything it needs for **captions + product images** locally. Video remains optional and can stay on Veo or be disabled.

---

## Models you need

### Text generation (captions, chat, image concepts)

Used for: generating post captions, multi-turn chat, and image concept prompts.

| Model | Recommended for | Pull (Ollama) | Notes |
|-------|-----------------|---------------|--------|
| **Llama 3.2** | General use, good quality/speed | `ollama pull llama3.2` | 3B (faster) or 8B+ (better) |
| **Mistral** | Strong quality, EU-friendly | `ollama pull mistral` | Good for professional tone |
| **Phi-3** | Low RAM | `ollama pull phi3` | Smaller footprint |
| **Gemma 2** | Google-style, open weights | `ollama pull gemma2` | Alternative to Gemini |

**Minimum:** One of the above (e.g. `llama3.2` or `mistral`) so that caption and chat endpoints work.

### Image generation (product photos)

Used for: generating product images when you click “With picture” or call `POST /image-generate`.

| Model | Use case | How to run | Notes |
|-------|----------|------------|--------|
| **Stable Diffusion 1.5** | Product shots, fast | SD WebUI / Automatic1111 with `--api` or Docker | Good balance of speed and quality |
| **Stable Diffusion XL** | Higher quality | Same as above, SDXL checkpoint | Heavier on VRAM |
| **FLUX** | Best quality | ComfyUI or FLUX Docker images | Needs more GPU memory |

**Minimum:** One image API that accepts a text prompt and returns a PNG (e.g. Stable Diffusion WebUI API at `http://localhost:7860`).

---

## Docker setup (self-hosted stack)

### 1. Text: Ollama

Ollama serves open-weight LLMs via a simple HTTP API. One container is enough.

```yaml
# See docker-compose.selfhosted.yml
services:
  ollama:
    image: ollama/ollama:latest
    container_name: gemtest-ollama
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    restart: unless-stopped
```

After starting, pull a model:

```bash
docker compose -f docker-compose.selfhosted.yml up -d ollama
docker exec -it gemtest-ollama ollama pull llama3.2
# or: ollama pull mistral
```

### 2. Image: Stable Diffusion (optional)

For product images you need an API that:

- Accepts `POST` with JSON: `{"prompt": "...", "width": W, "height": H}` (or similar).
- Returns an image (e.g. PNG bytes or base64).

**Option A – Automatic1111 / SD WebUI (with `--api`)**

Run the WebUI with API enabled and expose port `7860`. Set:

- `USE_SELF_HOSTED_IMAGE_AI=1`
- `SELF_HOSTED_IMAGE_API_URL=http://localhost:7860` (or your Docker service name).

The backend uses the `/sdapi/v1/txt2img` endpoint when this URL is set.

**Option B – Another Docker image**

Use any container that exposes an HTTP API for text-to-image (e.g. some `stable-diffusion` or `comfyui` images). If it matches the expected request/response (prompt + dimensions → image), configure `SELF_HOSTED_IMAGE_API_URL` to point to it.

---

## Environment variables (self-hosted)

Add to `configs/dev.env` (or Settings) when running locally:

| Variable | Purpose |
|----------|---------|
| **Text** | |
| `USE_SELF_HOSTED_TEXT_AI` | Set to `1` or `true` to use Ollama instead of Gemini. |
| `SELF_HOSTED_TEXT_API_URL` | Ollama API base URL. Default: `http://localhost:11434`. |
| `SELF_HOSTED_TEXT_MODEL` | Model name in Ollama (e.g. `llama3.2`, `mistral`). Default: `llama3.2`. |
| **Image** | |
| `USE_SELF_HOSTED_IMAGE_AI` | Set to `1` or `true` to use local image API instead of Vertex. |
| `SELF_HOSTED_IMAGE_API_URL` | Base URL of your image API (e.g. `http://localhost:7860` for SD WebUI). |

If **both** are set, the app uses **no Google APIs** for text or images (only for optional features like Veo video).

---

## Quick start (fully self-hosted)

1. **Start Ollama and pull a model**
   ```bash
   docker compose -f docker-compose.selfhosted.yml up -d ollama
   docker exec -it gemtest-ollama ollama pull llama3.2
   ```

2. **Optional: start an image API** (e.g. Stable Diffusion WebUI with `--api` on port 7860).

3. **Configure env**
   ```bash
   export USE_SELF_HOSTED_TEXT_AI=1
   export SELF_HOSTED_TEXT_API_URL=http://localhost:11434
   export SELF_HOSTED_TEXT_MODEL=llama3.2

   export USE_SELF_HOSTED_IMAGE_AI=1
   export SELF_HOSTED_IMAGE_API_URL=http://localhost:7860
   ```

4. **Run the app** (same as usual: `./setup.sh`, then start API + dashboard). Caption and image generation will use your local models.

---

## Request/response contracts

### Text (Ollama)

- **Endpoint:** `POST {SELF_HOSTED_TEXT_API_URL}/api/generate`
- **Body:** `{"model": "<SELF_HOSTED_TEXT_MODEL>", "prompt": "...", "stream": false}`
- **Response:** `{"response": "..."}` — the backend uses the `response` field as the caption or chat reply.

### Image (Stable Diffusion / compatible API)

- **Endpoint:** `POST {SELF_HOSTED_IMAGE_API_URL}/sdapi/v1/txt2img` (Automatic1111-style).
- **Body:** JSON with `"prompt"`, `"width"`, `"height"`, and optionally `"negative_prompt"`, `"steps"`, etc.
- **Response:** JSON with `"images": ["<base64 PNG>"]` — the backend decodes the first image and saves it to `data/generated/`.

If your image API uses a different path or schema, you can add an adapter in `local_image.py` (e.g. a query param or env to select “sd” vs “custom”).

---

## Summary: models needed

| For | Models you need | Where |
|-----|-----------------|--------|
| **Pictures** | Stable Diffusion 1.5/XL (or FLUX) | Docker or local SD WebUI with `--api` |
| **Text generation** | LLaMA 3.2, Mistral, Phi-3, or Gemma 2 | Ollama in Docker (`ollama pull <model>`) |

With these in place and the env vars set, the system can run **fully self-hosted** for text and images; only video (Veo) remains cloud-based if you use it.
