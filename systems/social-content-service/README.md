# Social Content Service

Purpose: generate product-based social media captions using **Google Gemini** and optionally publish to **Instagram** (Meta), **X (Twitter)**, and **LinkedIn**.

## Dependencies

- Python 3.10+
- `google-generativeai`, `requests`, `requests_oauthlib` (see `requirements.txt`)

## Setup

1. **Product data**  
   Use **JSON** (`data/products.json`) or **CSV** (`data/products.csv`). Each row/entry: `id`, `name`, `description`, `features` (array in JSON; pipe- or semicolon-separated in CSV), `price`, `image_url`. Schema is validated on load: `id` and `name` required; `image_url` must be `http`/`https` if present. Invalid rows are skipped (see `product_loader.py`).

2. **Backend storage**  
   By default the service uses **SQLite** (`data/app.db`) for products, drafts, settings, and prompts. All dashboard buttons and fields are wired to this backend. Set `USE_SQLITE=0` to use file-based storage (JSON in `data/`) instead. On first run with SQLite, existing `data/*.json` and `drafts/*.json` are migrated into the DB.

3. **Environment**  
   Copy `configs/dev.env.example` to `configs/dev.env` and set:
   - **Required for generation:** `GOOGLE_API_KEY` (from [aistudio.google.com](https://aistudio.google.com)).
   - **Optional per platform:**  
     - Instagram: `META_PAGE_ACCESS_TOKEN`, `INSTAGRAM_ACCOUNT_ID`  
     - X: `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET`, `X_BEARER_TOKEN`  
     - LinkedIn: `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_PERSON_URN`  
   Alternatively, use the dashboard **Settings** page; values are stored in the DB (or `data/settings.json` if `USE_SQLITE=0`). Env vars override.  
   **Token refresh:** Meta and LinkedIn tokens can be refreshed via `POST /settings/refresh-token?platform=meta|linkedin`. See `docs/TOKEN_REFRESH.md` for required env vars (e.g. `META_APP_ID`/`META_APP_SECRET`, `LINKEDIN_REFRESH_TOKEN`/client id/secret).  
   **Vertex AI image generation:** Optional. Set `GOOGLE_CLOUD_PROJECT` (and optionally `VERTEX_AI_LOCATION`, `VERTEX_IMAGE_MODEL`). Enable Vertex AI API and use application default credentials or a service account. Then `POST /image-generate` generates product images (see `docs/IMAGE_GENERATION.md`).

4. **Install**  
   Use a virtual environment (recommended):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # or .venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```

## Usage

From this directory (or via `../boot/main.sh` from repo root):

```bash
# Load env (from repo root)
source ../../configs/dev.env

# Generate draft only (no publish) – recommended first step
python run.py --draft-only

# Publish to all configured platforms
python run.py

# Post for a specific product
python run.py --product-id prod1

# Skip one or more platforms
python run.py --no-x --no-linkedin
```

- **Draft-only:** Caption is saved to the database (or `drafts/*.json` when `USE_SQLITE=0`) for review. Set `PUBLISH_DRAFT_ONLY=1` to always save drafts and never publish.
- **Product selection:** Default is sequential (round-robin). Use `--product-id` for a specific product.

## API (dashboard backend)

For the admin dashboard, run the API server:

```bash
uvicorn api:app --reload --port 5000
```

Endpoints: `GET/POST /drafts`, `GET/PUT/DELETE /drafts/:id`, `POST /drafts/:id/publish`, `GET/PUT /products`, `GET/PUT /settings`, `GET/PUT /prompts`, `GET/POST/PUT/DELETE /schedules`, `GET /analytics`, `POST /analytics/refresh`, `POST /chat`, `POST /run/draft`, `POST /run/publish`, etc. The dashboard calls the API at `http://127.0.0.1:5000`; all UI actions persist through the API to the SQLite database (or file storage when `USE_SQLITE=0`).

## Structure

| Path | Purpose |
|------|---------|
| `api.py` | FastAPI server for dashboard (drafts, products, settings, prompts, schedules, publish) |
| `database.py` | SQLite persistence for products, drafts, settings, prompts, scheduled_jobs, publish_history; migration from JSON on startup |
| `analytics.py` | Fetch engagement (likes, comments, shares) from Instagram Graph, X API v2, LinkedIn for published posts |
| `data/app.db` | SQLite database (when `USE_SQLITE=1`, default); gitignored |
| `data/products.json` | Product catalog when not using DB; also used for import/export |
| `data/products.csv` | Product catalog CSV (optional) |
| `data/references/{id}/` | Uploaded reference files per product (PDFs, images, docs) |
| `product_loader.py` | Load/save products (DB or JSON), validate schema |
| `references.py` | Store references, extract text from PDF/DOCX for prompts |
| `settings_loader.py` | Load/save API keys and tokens (DB or `data/settings.json`); env overrides |
| `prompts_loader.py` | Load/save prompt templates (DB or `data/prompts.json`) |
| `product_selector.py` | Sequential / random / manual product selection |
| `content_generator.py` | Gemini: captions (platform-specific), chat, image-concept |
| `publishers/` | Instagram, X, LinkedIn API clients |
| `run.py` | Orchestration and CLI (writes drafts to DB when USE_SQLITE=1) |
| `drafts/` | Generated drafts when not using DB (gitignored) |

## Ports / APIs

- No local server by default; all calls are outbound to Gemini and social APIs.
- See repo `docs/API_MAP.md` for endpoints and permissions.

## Notes

- **Human-in-the-loop:** Prefer `--draft-only` or a review step before enabling live publish.
- **Rate limits:** Respect each platform’s limits; add retries/backoff as needed.
- **Tokens:** Implement refresh logic for Meta and LinkedIn OAuth tokens when they expire.
