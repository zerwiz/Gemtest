# System Overview – Social Media AI Content System

This document describes **what the system does**, how it is built, and how its parts work together. It is the main reference for understanding the full system.

---

## 1. Purpose and scope

The **Social Media AI Content System** is an AI-powered pipeline that:

1. **Uses a product catalog** as the source of truth for what to promote.
2. **Generates social media captions** with **Google Gemini**, tailored by platform (Instagram, X, LinkedIn), brand voice, and optional reference documents.
3. **Lets humans review and edit** drafts before anything goes live.
4. **Publishes posts** to **Meta/Instagram**, **X (Twitter)**, and **LinkedIn** via their official APIs.
5. **Supports scheduling** (one-off “publish this draft at this time” and optional recurring jobs).
6. **Tracks publish history and engagement** (likes, comments, shares) from the platforms.
7. **Optionally generates product images** with **Vertex AI (Imagen)** and attaches them to drafts.

**In short:** Product data → AI captions (and optional images) → human review → publish to social channels → analytics. All configurable and controllable from a single **admin dashboard**.

---

## 2. High-level architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ADMIN DASHBOARD (UI)                               │
│  Dashboard | Products | Drafts | Prompts | Scheduling | Analytics | Chat    │
│  Settings: Gemini, Brand voice, Meta/IG, X, LinkedIn, Vertex AI              │
└───────────────────────────────────────┬─────────────────────────────────────┘
                                         │ HTTP (e.g. http://127.0.0.1:5000)
                                         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    SOCIAL CONTENT SERVICE (FastAPI)                          │
│  api.py – REST API for all UI actions                                        │
│  product_loader, content_generator, publishers, references, settings_loader  │
│  prompts_loader, token_refresh, vertex_image, database (SQLite)              │
└───┬─────────────┬─────────────┬─────────────┬─────────────┬──────────────────┘
    │             │             │             │             │
    ▼             ▼             ▼             ▼             ▼
┌────────┐  ┌─────────┐  ┌──────────┐  ┌──────────┐  ┌─────────────┐
│ SQLite │  │ Gemini  │  │ Meta/IG  │  │ X (Tw.)  │  │ LinkedIn    │
│ or     │  │ (AI)    │  │ Graph API│  │ API v2   │  │ Share API   │
│ JSON   │  │         │  │          │  │          │  │             │
└────────┘  └─────────┘  └──────────┘  └──────────┘  └─────────────┘
    │             │
    │             ▼
    │       ┌─────────────┐
    │       │ Vertex AI   │  (optional: Imagen / product images)
    │       └─────────────┘
    ▼
  data/   (products, prompts, settings, generated images when not using DB)
```

- **Dashboard:** Single-page app (HTML/JS) served by a dev server (e.g. port 8000). It talks only to the **Social Content Service** API (port 5000).
- **Social Content Service:** One FastAPI app. It owns products, drafts, settings, prompts, scheduling state, publish history, and orchestration. It calls Gemini, Vertex AI, and the three social platforms.
- **Storage:** By default **SQLite** (`data/app.db`) for products, drafts, settings, prompts, scheduled posts, publish history. With `USE_SQLITE=0`, the service falls back to **file-based** JSON in `data/` and `drafts/`.

---

## 3. Core components and what they do

### 3.1 Product knowledge base

| Aspect | Description |
|--------|-------------|
| **Role** | Single source of truth for product name, description, features, price, and image URL. Used for caption generation, image concepts, and RAG in Chat. |
| **Storage** | SQLite `products` table, or `data/products.json` / `data/products.csv` when DB is off. |
| **Fields** | `id`, `name`, `description`, `features` (list or pipe/semicolon-separated), `price`, `image_url` (must be `http`/`https` if set). Validation on load; invalid rows are skipped. |
| **UI** | **Products** page: list, **Add product**, **Edit** (name, description, features, price, image URL), **Import/Export** (JSON/CSV). **Edit product** also has reference file upload/delete. |
| **API** | `GET /products`, `POST /products` (create), `GET /products/{id}`, `PUT /products/{id}`; `GET/POST/DELETE /products/{id}/references`; `GET /products/export`, `POST /products/import`. |

**Reference files:** Per-product uploads (PDF, DOCX, TXT, images) are stored on disk and used as extra context when generating captions and image concepts for that product (RAG-style).

---

### 3.2 Content generator (Gemini)

| Aspect | Description |
|--------|-------------|
| **Role** | Generates social post captions (and optional image-concept text) from product data, brand voice, platform rules, and optional reference text. |
| **Input** | Product details, platform hint (Instagram / X / LinkedIn), optional reference text from uploaded files. |
| **Output** | Caption text; optionally a short “image concept” prompt for designers or image AI. |
| **Config** | **Brand voice** (global in Settings; per-product in Prompts). **General rules** and **per-platform** tone/constraints/length (Prompts page). Per-product platform overrides in Prompts → select product. See [PROMPTS_AND_CONTENT.md](PROMPTS_AND_CONTENT.md). |
| **UI** | **Dashboard** → “Generate post” (sequential product); **Products** → “Create draft” (chosen product). **Draft detail** → “Regenerate caption”, “Suggest image” (concept). **Prompts** page edits all prompt and brand-voice rules. |
| **API** | Caption generation is used inside `POST /drafts/generate` and `POST /drafts/{id}/regenerate`. `POST /image-concept` returns the image concept text. |

Caption generation uses: product context + reference text + platform (tone, constraints, length) + brand voice (per-product if set, else global) + general content rules. Only the caption text is returned; no direct image generation in this path (image generation is Vertex AI, see below).

---

### 3.3 Drafts (human-in-the-loop)

| Aspect | Description |
|--------|-------------|
| **Role** | Store a product, caption, and optional image URL for review before publishing. User can edit caption, regenerate caption, attach a generated image, then publish or discard. |
| **Storage** | SQLite `drafts` table (with `status`: draft / discarded), or `drafts/*.json` when DB is off. |
| **Fields** | `id`, `product_id`, `product_name`, `caption`, `image_url`, `created_at`, `status`. |
| **UI** | **Dashboard**: list of drafts, click to open **Draft detail**. In draft: edit caption → **Save caption**; **Regenerate caption**; **Suggest image** (concept); **Generate image** (Vertex AI, then set draft image); **Publish** (choose platforms); **Discard draft**. **Scheduling**: “Schedule for later” opens a modal (date, time, platforms) and creates a scheduled post. |
| **API** | `GET /drafts`, `GET /drafts/{id}`, `POST /drafts/generate`, `PUT /drafts/{id}` (caption and/or image_url), `POST /drafts/{id}/regenerate`, `POST /drafts/{id}/publish`, `DELETE /drafts/{id}` (marks discarded when DB is on). |

---

### 3.4 Social media publishers

| Aspect | Description |
|--------|-------------|
| **Role** | Send a post (caption + image) to Instagram, X, and/or LinkedIn using each platform’s official API. |
| **Image** | Product `image_url` or draft `image_url`. Instagram requires a **publicly reachable** URL (Meta fetches it). X and LinkedIn: service can upload binary. |
| **UI** | **Draft detail** → check **Instagram**, **X**, **LinkedIn** → **Publish**. Result per platform is shown. |
| **API** | `POST /drafts/{id}/publish` with body `{ instagram, x, linkedin }` booleans. |
| **Credentials** | Stored in Settings (or env). **Token refresh:** `POST /settings/refresh-token?platform=meta|linkedin` to refresh Meta Page/IG or LinkedIn token. See [TOKEN_REFRESH.md](TOKEN_REFRESH.md). |

---

### 3.5 Scheduled posts

| Aspect | Description |
|--------|-------------|
| **Role** | Publish a **specific draft** at a **chosen date/time** (one-off). Stored in DB; a runner (in-process, every minute when API is up) publishes due posts automatically. |
| **Storage** | SQLite `scheduled_posts` table. |
| **UI** | **Scheduling** page: calendar view and “Scheduled posts” list. From **Draft detail**: “Schedule for later” → date, time, platforms → creates scheduled post. In the list: **Edit** (reschedule/change platforms), **Delete**. |
| **API** | `GET /scheduled-posts`, `POST /scheduled-posts`, `GET /scheduled-posts/{id}`, `PUT /scheduled-posts/{id}`, `DELETE /scheduled-posts/{id}`, `GET /scheduled-posts/upcoming?month=YYYY-MM`. |

---

### 3.6 Recurring jobs (draft / publish)

| Aspect | Description |
|--------|-------------|
| **Role** | Run the pipeline on a schedule: “draft only” (generate and save drafts) or “publish” (publish drafts to selected platforms). Configurable via in-UI schedule builder (name, type, cron, platforms) or external cron/systemd. |
| **Storage** | Schedules in SQLite; runner uses them when API is running. |
| **UI** | **Scheduling** page: “Run draft job now”, “Run publish job now” (with platform checkboxes); optional schedule list and add/edit/delete. |
| **API** | `POST /run/draft`, `POST /run/publish` (optional body: platform flags). Schedule CRUD: `GET/POST/PUT/DELETE /schedules`. |

---

### 3.7 Analytics (publish history and engagement)

| Aspect | Description |
|--------|-------------|
| **Role** | Record when a draft is published (platform, post id, timestamp). Fetch engagement (likes, comments, shares) from Instagram, X, and LinkedIn and store per record. |
| **Storage** | SQLite `publish_history` table. |
| **UI** | **Analytics** page: table of publish history; **Refresh engagement** fetches latest counts from the platforms. |
| **API** | `GET /analytics`, `POST /analytics/refresh` (optional body: refresh a single record by id). |

---

### 3.8 Settings

| Aspect | Description |
|--------|-------------|
| **Role** | Central place for API keys and tokens: Gemini, brand voice, Meta/Instagram, X, LinkedIn. Optional: Vertex AI (project, location, model) for image generation. All used by the service; env vars override stored values. |
| **Storage** | SQLite `settings` table, or `data/settings.json` when DB is off. |
| **UI** | **Settings** page: **Save Gemini** (API key), **Brand voice**, **Save**; **Instagram** (token, account ID), **Refresh token** (Meta), **Save**; **X** (key, secret, tokens), **Save**; **LinkedIn** (token, person URN), **Refresh token**, **Save**; **Vertex AI** card (project ID, location, model), **Save**. Status line shows connection state (Gemini, Instagram, X, LinkedIn, Vertex). |
| **API** | `GET /settings` (connection status and non-sensitive hints), `PUT /settings` (partial update), `POST /settings/refresh-token?platform=meta|linkedin`. |

---

### 3.9 Prompts and brand voice

| Aspect | Description |
|--------|-------------|
| **Role** | Control how captions are generated: general content rules (hook, benefits, CTA, hashtags); per-platform tone, constraints, length; **per-product** overrides (including **per-product brand voice**). |
| **Storage** | SQLite `prompts_store` (single row), or `data/prompts.json` when DB is off. Structure: `general_rules`, `instagram`, `x`, `linkedin` (each with tone, constraints, length), `product_prompts` (product_id → platform overrides + `brand_voice`). |
| **UI** | **Prompts** page: **General rules**; default **Instagram / X / LinkedIn** blocks; **Per-product, per-platform overrides** (select product → Brand voice for this product, then Instagram/X/LinkedIn overrides). **Save prompts**. |
| **API** | `GET /prompts`, `PUT /prompts`. |

See [PROMPTS_AND_CONTENT.md](PROMPTS_AND_CONTENT.md) for where each value is used in the generator.

---

### 3.10 Chat with AI (product RAG)

| Aspect | Description |
|--------|-------------|
| **Role** | Multi-turn chat with Gemini. Optional: attach a **product** so the model uses that product’s catalog data and reference files (RAG). User can also attach docs (PDF, DOCX, TXT) and images; Gemini uses them in the reply. |
| **UI** | **Chat** page: choose product (or “General”); type message; **Send**; optionally **+ Attach docs or images** (max 6 files, 5MB each). |
| **API** | `POST /chat` (message, optional product_id, optional history, optional attachments). |

Chat does **not** use brand voice or platform prompts; it uses product context and attachments only.

---

### 3.11 Vertex AI image generation

| Aspect | Description |
|--------|-------------|
| **Role** | Generate **product images** with Vertex AI (Imagen / image-generation models) and attach them to drafts. Used for posts that need a custom image (e.g. 1:1 for Instagram, 16:9 for X). |
| **Config** | **Settings** → Vertex AI: project ID, location, model. Env: `GOOGLE_CLOUD_PROJECT`, optionally `VERTEX_AI_LOCATION`, `VERTEX_IMAGE_MODEL`. Auth: Application Default Credentials or service account. |
| **UI** | **Draft detail** → **Generate image** → choose aspect ratio (1:1, 16:9, 9:16, etc.) → image is generated and set as draft `image_url`; preview updates. |
| **API** | `POST /image-generate` (body: product_id or product_name+description; optional aspect_ratio, concept). Returns path/url/filename. `GET /generated/{filename}` serves the image. |

See [IMAGE_GENERATION.md](IMAGE_GENERATION.md) for prerequisites, config, and constraints (e.g. public URL for Instagram).

---

## 4. Data storage

| Data | With SQLite (default) | With USE_SQLITE=0 |
|------|------------------------|-------------------|
| Products | `data/app.db` → `products` | `data/products.json` or CSV |
| Drafts | `data/app.db` → `drafts` | `drafts/*.json` |
| Settings | `data/app.db` → `settings` | `data/settings.json` |
| Prompts | `data/app.db` → `prompts_store` | `data/prompts.json` |
| Scheduled posts | `data/app.db` → `scheduled_posts` | N/A (scheduling requires DB) |
| Schedules (recurring) | `data/app.db` → `scheduled_jobs` | N/A |
| Publish history | `data/app.db` → `publish_history` | N/A |
| Reference files | Files in `data/references/{product_id}/` | Same |
| Generated images | Files in `data/generated/` | Same |

On first run with SQLite enabled, the service can **migrate** existing JSON/CSV products and file-based drafts into the database.

---

## 5. External integrations (summary)

| Service | Purpose | Auth / config |
|---------|---------|----------------|
| **Google Gemini** | Caption generation, image concept, chat | `GOOGLE_API_KEY` (Settings or env) |
| **Vertex AI (Imagen)** | Product image generation | GCP project, location, model; ADC or service account; Settings or env |
| **Meta Graph API** | Instagram post (image URL + caption) | Page access token, IG Business account ID; optional refresh with App ID/Secret |
| **X API v2** | Tweet with media | API key, secret, access token(s), bearer token |
| **LinkedIn** | Share with image | Access token, person URN; optional refresh with refresh token + client id/secret |

Details: [API_MAP.md](API_MAP.md), [TOKEN_REFRESH.md](TOKEN_REFRESH.md), [IMAGE_GENERATION.md](IMAGE_GENERATION.md).

---

## 6. Configuration and environment

- **Config files:** `configs/dev.env.example` is the template; copy to `configs/dev.env` (or `prod.env` / `staging.env`) and set secrets. Never commit real keys.
- **Variables:** Gemini key (required for generation); Meta/IG, X, LinkedIn (optional, for publishing); brand voice; Vertex AI (optional); `PUBLISH_DRAFT_ONLY`, `USE_SQLITE`. Full list in [API_MAP.md](API_MAP.md) and `configs/dev.env.example`.
- **Dashboard Settings** override file-based values; **environment variables** override Settings.
- **Deploy:** `scripts/deploy.sh [prod|staging] [--install-only|--start|--stop]` loads the chosen env, installs deps, and starts or stops the API (e.g. in background with a PID file). Dashboard is typically served separately (e.g. `./start.sh` or your web server).

---

## 7. Dashboard UI (section by section)

| Section | What it does |
|---------|----------------|
| **Dashboard** | Summary stats (drafts, products, etc.); list of drafts; **Generate post** (sequential product → new draft). Click a draft → Draft detail. |
| **Products** | List products; **Add product**; **Edit** (fields + reference upload/delete); **Create draft** for a product; Import/Export catalog; platform dropdown for “generate for”. |
| **Draft detail** (from Dashboard or Products) | Show product, caption, image; edit caption → **Save caption**; **Regenerate caption**; **Suggest image** (concept); **Generate image** (Vertex); **Publish** (choose platforms); **Schedule for later**; **Discard draft**. |
| **Prompts** | General rules; default Instagram/X/LinkedIn tone, constraints, length; per-product overrides (select product → Brand voice + platform overrides) → **Save prompts**. |
| **Scheduling** | Calendar and list of scheduled posts; **Edit** / **Delete** scheduled post; **Run draft job now** / **Run publish job now**; optional schedule builder (recurring). |
| **Analytics** | Publish history table; **Refresh engagement** to fetch likes/comments/shares from platforms. |
| **Chat** | Select product (or General); send messages; attach docs/images; Gemini replies with product/attachment context. |
| **Settings** | Gemini key; brand voice; Meta/IG (token, account ID, Refresh token); X (keys/tokens); LinkedIn (token, URN, Refresh token); Vertex AI (project, location, model). Save per section. |

---

## 8. CLI and automation (without the UI)

- **Run pipeline (from service dir):**  
  `python run.py [--draft-only] [--product-id ID] [--no-instagram] [--no-x] [--no-linkedin]`  
  Loads env, selects product (sequential or by id), generates caption, saves draft and optionally publishes.
- **Boot script (from repo root):**  
  `./boot/main.sh --draft-only` (or similar) can install and run the pipeline; see `boot/README.md` and `boot/services.yaml`.
- **Cron / systemd:** Use `POST /run/draft` and `POST /run/publish` or call `run.py` on a schedule. See docs referenced from the Scheduling UI and [TODO.md](TODO.md).

---

## 9. Security and operational notes

- **Secrets:** Only in environment or config files (e.g. `configs/*.env`); never hardcoded. Dashboard does not echo API keys in errors.
- **Human-in-the-loop:** Drafts are created for review; publish is explicit. `PUBLISH_DRAFT_ONLY=1` forces draft-only (no live publish).
- **Token refresh:** Meta and LinkedIn tokens can be refreshed from the UI or via `POST /settings/refresh-token`; see [TOKEN_REFRESH.md](TOKEN_REFRESH.md).
- **Rate limits:** Platform APIs have rate limits; documented in scheduling/rate-limit docs; optional queuing/backoff can be added.

---

## 10. Repository structure (relevant to this system)

| Path | Purpose |
|------|---------|
| **/boot** | Entry scripts: main.sh, env-loader.sh, services.yaml |
| **/systems/social-content-service** | API, product loader, content generator, publishers, references, settings, prompts, token refresh, Vertex image, DB, run.py |
| **/systems/admin-dashboard** | Single-page dashboard (index.html + assets) |
| **/configs** | dev.env.example, dev.env, prod.env, staging.env (secrets; .env files gitignored) |
| **/docs** | This file, PLANNING, ARCHITECTURE, API_MAP, USER_FLOW, PROMPTS_AND_CONTENT, IMAGE_GENERATION, TOKEN_REFRESH, TODO, etc. |
| **/scripts** | deploy.sh, dev server, backup, migrations |

---

## 11. Related documentation

| Document | Contents |
|----------|----------|
| [README.md](../README.md) | First-time setup, quick start, repo structure |
| [USER_FLOW.md](USER_FLOW.md) | Step-by-step user tasks and where to do them in the UI |
| [API_MAP.md](API_MAP.md) | Backend endpoints, external APIs, env vars |
| [PROMPTS_AND_CONTENT.md](PROMPTS_AND_CONTENT.md) | Brand voice and platform prompts, where they are used |
| [IMAGE_GENERATION.md](IMAGE_GENERATION.md) | Vertex AI image generation setup and API |
| [TOKEN_REFRESH.md](TOKEN_REFRESH.md) | Meta and LinkedIn token refresh |
| [ARCHITECTURE.md](ARCHITECTURE.md) | High-level component diagram and data flow |
| [PLANNING.md](PLANNING.md) | Roadmap and phases |
| [TODO.md](TODO.md) | Full task list and status |

This **System Overview** is the main place to understand what the system does end-to-end; use the other docs for setup, flows, APIs, and configuration details.
