# To-Do – Social Media AI Content System

Single list of planned work across the project. Update this doc as items are completed or reprioritized.

**References:** [PLANNING.md](PLANNING.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [UI_PLANNING.md](UI_PLANNING.md) · [API_MAP.md](API_MAP.md) · [USER_FLOW.md](USER_FLOW.md)

---

## Comprehensive guide alignment (UI + prompts + everything)

This section maps the “high-level system architecture” and step-by-step guide to concrete UI and backend work. **Every user-facing capability and prompt-related item must have UI where applicable.**

### 1. Product knowledge base

- [x] **Structured product data (JSON/CSV)** – Fields: id, name, description, features, price, image_url. Loader supports both; validation on load.
- [x] **UI: Products list** – Show products from catalog; link to edit and “Create draft.”
- [x] **UI: Edit product** – Form for name, description, features, price, image URL; save to `data/products.json`.
- [x] **UI: Reference files** – Upload/delete PDF, DOCX, TXT, images per product for RAG and image concepts.
- [x] **Optional:** UI to import/export product catalog (CSV/JSON upload or download) – Products page: Export JSON, Export CSV, Import file (.json or .csv); API: GET /products/export?format=json|csv, POST /products/import.
- [ ] **Optional (future):** Database or direct e‑commerce site integration; document in API_MAP or PLANNING when pursued. No implementation in current scope (doc/planning only).

### 2. Product selector

- [x] **UI: Sequential selection** – Dashboard “Generate post” (no product chosen → backend picks next).
- [x] **UI: Manual selection** – Products → “Create draft” for a specific product.
- [ ] **Optional:** UI to choose selector mode (sequential vs random) in Settings or Scheduling.

### 3. Content generator (AI / prompts)

- [x] **UI: Gemini API key** – Settings → Google Gemini; key stored securely, never echoed in errors.
- [x] **UI: Brand voice** – Settings → Brand voice text (e.g. “friendly, professional, enthusiastic”); Global: Settings. Per product: Prompts → select product → Brand voice (this product). Caption generation uses per-product when set, else global.
- [x] **Platform-specific prompts** – Instagram, X, LinkedIn variants in code; UI: “Generate for” dropdown when generating.
- [x] **UI: Generate draft** – From Dashboard or Products; optional “use reference files” (automatic when product has refs).
- [x] **UI: Regenerate caption** – Draft detail → “Regenerate caption.”
- [x] **UI: Suggest image concept** – Draft detail → “Suggest image” (AI visual brief for the product).
- [x] **Optional:** UI to view or edit prompt templates (hook, benefits, CTA, hashtags rules) – Prompts screen: general rules + per-platform tone, constraints, length; GET/PUT /prompts; data/prompts.json.

### 4. Social media publisher

- [x] **UI: Connect accounts** – Settings: Meta/Instagram (token + account ID), X (key, secret, tokens), LinkedIn (token + person URN).
- [x] **UI: Publish** – Draft detail → checkboxes Instagram, X, LinkedIn → “Publish”; show result per platform.
- [x] **Image handling** – Product `image_url` (or draft image) used; platforms receive URL or upload as per their API.
- [ ] Token refresh (Meta, LinkedIn, X) – see “Token refresh” under Core pipeline.

### 5. Automation / orchestration

- [x] **UI: Run now** – Scheduling page: “Run draft job now,” “Run publish job now” with platform checkboxes.
- [x] **Docs: Option A** – Cron / systemd (scripts/cron.example, infra/systemd); linked from Scheduling UI.
- [x] **Docs: Option B** – Scheduler service (run_scheduler.py, schedules.yaml); SCHEDULING_AND_RATE_LIMITS.md.
- [x] **Optional:** In-UI schedule builder (e.g. “publish at 9am”) – Scheduling page: add schedule (name, type draft/publish, time, repeat daily/weekdays/weekly); stored in DB; API runs jobs in-process (APScheduler). See Option “Schedule builder” on Scheduling.

### 6. Crucial considerations (guide)

- [x] **Auth/tokens** – All credentials in Settings UI; never hardcoded; env vars override.
- [x] **Error handling** – Toasts and generic messages; no secrets in error text.
- [x] **Rate limits** – Documented in SCHEDULING_AND_RATE_LIMITS.md; UI mentions in Scheduling.
- [x] **Human-in-the-loop** – Drafts → review/edit caption → approve → Publish; “Discard draft” to reject.
- [x] **Analytics** – Publish history stored on publish; engagement (likes, comments, shares) fetched from Instagram Graph, X API v2, LinkedIn; **Analytics** view in dashboard with Refresh; GET /analytics, POST /analytics/refresh (Phase 6).

### 7. Docs and prompts

- [x] **Doc: Prompt reference** – [docs/PROMPTS_AND_CONTENT.md](PROMPTS_AND_CONTENT.md): where brand voice is used, platform prompt variants (Instagram vs X vs LinkedIn), how to change them (UI: Settings/Prompts; code: content_generator, prompts_loader).
- [x] **Doc: First-time setup** – README **First-time setup** section: clone, venv, configs, start API + dashboard, add Gemini key, add products, generate draft, publish; USER_FLOW §1 expanded with prerequisites and link to README.

---

## Core pipeline (content service)

- [x] **Phase 5 – Human-in-the-loop**  
  - [x] API for UI: list drafts, get draft by id, generate draft (optional product id), publish draft (platform flags), list products.  
  - [x] Optional: mark draft as rejected/discarded and persist status.

- [ ] **Phase 6 – Reliability & analytics**  
  - [ ] Rate limiting: respect Meta / X / LinkedIn limits; queue or backoff when near limits.  
  - [ ] Retries: retry transient failures (network, 5xx) with backoff.  
  - [x] Analytics: fetch engagement (likes, comments, shares) from platform APIs; publish_history table; Analytics UI and GET /analytics, POST /analytics/refresh.

- [x] **Token refresh**  
  - [x] Meta: implement refresh for Page/IG access token before expiry (`token_refresh.refresh_meta_token`, `POST /settings/refresh-token?platform=meta`).  
  - [x] LinkedIn: implement OAuth refresh for access token (`token_refresh.refresh_linkedin_token`, `POST /settings/refresh-token?platform=linkedin`).  
  - [x] X: document or implement token refresh if using OAuth 2.0 (documented in `docs/TOKEN_REFRESH.md`; OAuth 1.0a tokens do not expire).

- [x] **Content generator**  
  - [x] Migrate to `google.genai` with fallback to `google.generativeai`.  
  - [x] Platform-specific prompt variants (Instagram, X, LinkedIn).  
  - [x] Image-concept generation API POST /image-concept; Suggest image in draft UI.

- [x] **Product knowledge base**  
  - [x] Optional: CSV loader in addition to JSON (`product_loader.py`, `data/products.csv` example).  
  - [x] Optional: validate product schema (required: id, name; image_url must be http(s); invalid rows skipped) on load.

---

## Dashboard / UI

- [x] **UI.1 – API for UI**  
  - [x] Thin backend (FastAPI) in `systems/social-content-service` (`api.py`):  
    - [x] `GET /drafts` – list drafts (from `drafts/` dir).  
    - [x] `GET /drafts/:id` – get one draft.  
    - [x] `POST /drafts/generate` – body: optional `product_id`; returns new draft.  
    - [x] `PUT /drafts/:id` – update caption.  
    - [x] `POST /drafts/:id/publish` – body: `{ "instagram", "x", "linkedin" }`.  
    - [x] `GET /products` – list products (read from `data/products.json`).  
  - [x] CORS and basic error responses.

- [x] **UI.2 – Draft review UI**  
  - [x] Dashboard: “Generate post” button, list of recent drafts (product name, caption preview).  
  - [x] Draft detail: product info + image, editable caption, Save, Publish (platform checkboxes), Regenerate.  
  - [x] Wire to API (generate, fetch draft, save caption, publish).

- [x] **UI.3 – Products view**  
  - [x] Products list (cards): name, price, features.  
  - [x] “Create draft” per product → generate draft → redirect to draft detail.

- [ ] **UI.4 – Polish**  
  - [x] Publish history view (post id, product, platforms, timestamp) – **Analytics** view: table of published posts with engagement (likes, comments, shares).  
  - [ ] Loading states and error toasts.  
  - [x] Optional: schedule publish (e.g. “publish at 9am”) – Schedule builder on Scheduling page; DB + in-process runner (APScheduler).

---

## Scheduling & automation

- [x] **Scheduler**  
  - [x] Option A: cron example (`scripts/cron.example`) and systemd timer + service (`infra/systemd/social-content-draft.timer` / `.service`) that run `run.py` / `boot/main.sh` on a schedule.  
  - [x] Option B: scheduler service (`systems/scheduler/run_scheduler.py`) with `schedules.yaml` (cron-style jobs: `draft-only` or `publish`).  
  - [x] Document recommended cadence and rate limits: `docs/SCHEDULING_AND_RATE_LIMITS.md`.  
  - [x] **Calendar view** – Scheduling page: month calendar showing when scheduled jobs run; `GET /schedules/upcoming?month=YYYY-MM`; prev/next month.

- [x] **Deploy script**  
  - [x] Complete `scripts/deploy.sh` for your environment: `./scripts/deploy.sh [prod|staging] [--install-only|--start|--stop]` (copy prod env from example if missing, install deps, start API in background or stop by PID). For containers, wrap or replace with your own image/run.

---

## Infrastructure & config

- [ ] **Docker (optional)**  
  - [ ] Add or update `docker-compose.yml` if services should run in containers (content service, future API/dashboard).  
  - [ ] Document ports and env vars for each service.

- [ ] **Configs**  
  - [ ] Add `staging.env.example` and `prod.env.example` if needed (no secrets).  
  - [ ] Document which vars are required per run mode (draft-only vs publish per platform).

---

## Tests

- [ ] **Integration**  
  - [ ] Test product selector (sequential, random, manual).  
  - [ ] Test content generator with mocked Gemini (or fixture).  
  - [ ] Test each publisher with mocked HTTP (or sandbox tokens).

- [ ] **E2E**  
  - [ ] Flow: generate draft → read draft file → (optional) publish with mocks.  
  - [ ] Optional: E2E for API + UI once API exists.

- [ ] **Load (optional)**  
  - [ ] Respect rate limits in tests; optional load script for publish path.

---

## Documentation & repo hygiene

- [ ] **Docs**  
  - [ ] Keep PLANNING.md phases in sync with TODO and CHANGELOG.  
  - [ ] Add TEAM_ROLES.md if multiple people work on the repo.  
  - [ ] Document “first-time setup” (clone, venv, configs, run draft-only) in README if not already clear.

- [ ] **READMEs**  
  - [ ] Ensure every major directory (boot, systems/*, configs, docs, scripts, tests) has a README with purpose and usage.  
  - [ ] Update root README when new systems (scheduler, dashboard backend) are added.

- [ ] **CHANGELOG**  
  - [ ] Update CHANGELOG.md when completing phases or shipping features.

---

## Security & ops

- [ ] **Secrets**  
  - [ ] Audit: no API keys or tokens in code or committed env files; use env vars or secret manager.  
  - [ ] Document how to rotate keys (Gemini, Meta, X, LinkedIn).

- [ ] **Backups (optional)**  
  - [ ] Add `scripts/backup.sh` if drafts or product data need backup (e.g. before bulk edits).

---

## Completed (for reference)

- [x] Product knowledge base (JSON), configs, env template.  
- [x] Gemini integration, content generation.  
- [x] Social API connectors (Meta/IG, X, LinkedIn).  
- [x] Orchestration CLI (`run.py`), draft-only, platform toggles, product selector.  
- [x] Boot layer (main.sh, env-loader, services.yaml).  
- [x] Dev webserver that serves dashboard and opens browser (`scripts/dev_server.py`).  
- [x] **UI.1** FastAPI API (`api.py`): drafts list/get/generate/update, publish, products list.  
- [x] **UI.2 & UI.3** Dashboard: generate post, drafts list, draft detail (edit caption, publish, regenerate), products view with “Create draft.”  
- [x] Docs: PLANNING, ARCHITECTURE, API_MAP, UI_PLANNING, CHANGELOG, STYLE_GUIDE, TODO.
