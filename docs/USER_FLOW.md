# User Flow – Social Media AI Content System

This document maps **every step a user needs** to use the system end-to-end, and where each function lives in the UI.

**Devices:** The dashboard UI is **mobile-friendly**: you can use it on a phone or tablet (responsive layout, touch-friendly controls). See `docs/STYLE_GUIDE.md` for UI guidelines.

---

## 1. First-time setup (required to use the system)

**Prerequisites (one-time):** Clone the repo, create a Python venv in `systems/social-content-service`, run `pip install -r requirements.txt`, and copy `configs/dev.env.example` to `configs/dev.env` with at least `GOOGLE_API_KEY`. See the root [README](../README.md) **First-time setup** for the full clone → venv → config → start sequence.

| Step | Where | What the user does |
|------|--------|---------------------|
| 1.1 | **Start the app** | Run `./start.sh` (opens dashboard). In another terminal run `cd systems/social-content-service && uvicorn api:app --reload --port 5000` (and optionally `source configs/dev.env` first). |
| 1.2 | **Settings → Gemini** | Open **Settings**, enter **Google Gemini API key** (from [aistudio.google.com](https://aistudio.google.com)), click **Save Gemini**. Required for generating captions and chat. |
| 1.3 | **Settings → Brand voice** (optional) | Optionally set **Brand voice** (e.g. “friendly, professional”) and **Save**. Used in caption generation (see [PROMPTS_AND_CONTENT.md](PROMPTS_AND_CONTENT.md)). |
| 1.4 | **Settings → Social accounts** (optional) | To publish live: connect **Instagram** (Page access token + IG account ID), **X** (API key, secret, access token, access token secret), and/or **LinkedIn** (access token + person URN). Save each section. |

**Outcome:** Gemini connected (required). Social accounts connected only if the user wants to publish from the app. After this, add products (section 2), then generate a draft (section 3), review (section 4), and optionally publish (section 5).

---

## 2. Product catalog (content source)

| Step | Where | What the user does |
|------|--------|---------------------|
| 2.1 | **Products** | Open **Products**. See list of products from the catalog (`data/products.json` or CSV). |
| 2.2 | **Edit product** | Click **Edit** on a product. Update **Name**, **Description**, **Features** (one per line or comma), **Price**, **Image URL**. Click **Save product**. |
| 2.3 | **Upload references** | On the same **Edit product** page: choose a file (PDF, image, .docx, .txt) and click **Upload**. Repeat to add more. References are used when generating captions and image concepts for that product. |
| 2.4 | **Delete reference** | In the reference list, click **Delete** next to a file to remove it. |
| 2.5 | **Import / Export catalog** | On **Products**: **Export JSON** or **Export CSV** to download the catalog; **Import file…** to upload a .json or .csv and replace the catalog (invalid rows are skipped). |

**Outcome:** Products are up to date; optional reference files attached for RAG and richer captions; catalog can be imported or exported as JSON/CSV.

---

## 3. Generate a draft (AI caption)

| Step | Where | What the user does |
|------|--------|---------------------|
| 3.1 | **Dashboard** | Click **Generate post**. System picks the next product (round-robin), uses Gemini + any uploaded references, and creates a new draft. User is taken to **Draft detail**. |
| 3.2 | **Products → Create draft** | From **Products**, click **Create draft** on a specific product. Same as above but for that product only; references are included if present. |
| 3.3 | **Platform for caption** (optional) | If the UI offers “Generate for: Instagram / X / LinkedIn”, choose one so the caption style (length, tone, hashtags) matches that platform. |

**Outcome:** A new draft appears in the list and opens in **Draft detail**.

---

## 4. Review and edit draft (human-in-the-loop)

| Step | Where | What the user does |
|------|--------|---------------------|
| 4.1 | **Dashboard → draft** | Click a draft in the list to open **Draft detail**. |
| 4.2 | **View product + image** | See product name and image (if `image_url` is set). |
| 4.3 | **Edit caption** | Change the caption text in the text area. Click **Save caption** to persist. |
| 4.4 | **Regenerate caption** | Click **Regenerate caption** to generate a new caption for the same product (overwrites current). |
| 4.5 | **Suggest image** | Click **Suggest image** to get an AI image concept (visual brief) for this product; it appears below. Uses product + references. |
| 4.6 | **Discard draft** | Click **Discard draft** to delete the draft and return to the list. Use when the draft is not needed. |

**Outcome:** Caption (and optionally image concept) ready; user decides to publish or discard.

---

## 5. Publish to social (optional)

| Step | Where | What the user does |
|------|--------|---------------------|
| 5.1 | **Draft detail → Publish** | Check **Instagram**, **X**, **LinkedIn** as desired. Click **Publish**. |
| 5.2 | **Result** | Success or error per platform is shown (e.g. “instagram: ✓ id …”, “x: failed – …”). |

**Outcome:** Post goes live on selected connected platforms. Requires those accounts to be set in **Settings**.

---

## 6. Chat with AI (product RAG)

| Step | Where | What the user does |
|------|--------|---------------------|
| 6.1 | **Chat** | Open **Chat**. |
| 6.2 | **Choose product** | In “Talk about product”, select a product or **General (no product)**. When a product is selected, the AI uses that product’s catalog data and uploaded reference files (RAG). |
| 6.3 | **Send messages** | Type and **Send**. Ask for caption ideas, rewrites, or questions about the product. |
| 6.4 | **Attach docs or images** | Use **+ Attach docs or images** to add PDFs, DOCX, TXT, or pictures. Gemini will use them in the reply (doc text is injected; images are sent to the model). Max 6 files, 5MB each. |

**Outcome:** Answers and suggestions grounded in the chosen product (and its refs) when a product is selected; with attachments, Gemini can answer from the uploaded docs and images.

---

## 7. Settings (connect / disconnect services)

| Step | Where | What the user does |
|------|--------|---------------------|
| 7.1 | **Settings** | Open **Settings**. Top status shows: Gemini / Instagram / X / LinkedIn **Connected** or **Not connected**. |
| 7.2 | **Gemini** | Enter API key, **Save Gemini**. |
| 7.3 | **Brand voice** | Enter text, **Save**. |
| 7.4 | **Instagram** | Enter Page access token and Instagram account ID, **Save Instagram**. |
| 7.5 | **X** | Enter API key, secret, access token, access token secret (or Bearer if supported), **Save X**. |
| 7.6 | **LinkedIn** | Enter access token and person URN, **Save LinkedIn**. |

**Outcome:** All credentials used by the app (generation, chat, publish) can be managed from one place. Env vars still override file-based settings.

---

## 8. Function ↔ UI map (every function has a UI)

| Backend / capability | UI location | User action |
|----------------------|-------------|-------------|
| List drafts | **Dashboard** | Open Dashboard; list is shown. |
| Get draft | **Draft detail** | Click a draft in the list. |
| Generate draft (sequential) | **Dashboard** | **Generate post**. |
| Generate draft (by product) | **Products** | **Create draft** on a product. |
| Generate draft with references | Same | Automatic when product has refs; optional “Use reference files” if added. |
| Generate for platform (Instagram/X/LinkedIn) | Dashboard / Products | **Platform** dropdown when generating (if added). |
| Update draft caption | **Draft detail** | Edit text, **Save caption**. |
| Regenerate caption | **Draft detail** | **Regenerate caption**. |
| Suggest image concept | **Draft detail** | **Suggest image**. |
| Publish draft | **Draft detail** | Select platforms, **Publish**. |
| Discard draft | **Draft detail** | **Discard draft**. |
| List products | **Products** | Open Products. |
| Get product | **Product edit** | Click **Edit** on a product. |
| Update product | **Product edit** | Edit fields, **Save product**. |
| List references | **Product edit** | “Reference files” list. |
| Upload reference | **Product edit** | Choose file, **Upload**. |
| Delete reference | **Product edit** | **Delete** next to file. |
| Chat (no product) | **Chat** | Select “General”, send messages. |
| Chat (with product RAG) | **Chat** | Select a product, send messages. |
| Get settings (status) | **Settings** | Open Settings; status at top. |
| Update settings | **Settings** | Fill fields, **Save** per section. |
| Run draft job (automation) | **Scheduling** | **Run draft job now**. |
| Run publish job (automation) | **Scheduling** | Select platforms, **Run publish job now**. |

---

## 9. End-to-end flows (summary)

1. **Setup once:** Settings → connect Gemini (and optionally social accounts and brand voice).
2. **Prepare products:** Products → Edit → add/update text and upload reference files.
3. **Create content:** Dashboard “Generate post” or Products “Create draft” → review in Draft detail → edit caption / Suggest image / Regenerate as needed.
4. **Publish (optional):** Draft detail → choose platforms → Publish.
5. **Get help from AI:** Chat → choose product (or General) → ask for captions, ideas, or product questions.
6. **Change connections anytime:** Settings → update or add API keys and tokens.

---

## 10. Scheduling & automation (UI + options)

| Step | Where | What the user does |
|------|--------|---------------------|
| 10.1 | **Scheduling** (nav) | Open **Scheduling**. Use **Run draft job now** to run one draft-only cycle. Use **Run publish job now** with platform checkboxes to run one full publish cycle. |
| 10.2 | **Option A** | For recurring runs: set up cron or systemd using `scripts/cron.example` and `infra/systemd/` (see docs in repo). |
| 10.3 | **Option B** | Run `systems/scheduler/run_scheduler.py` with `schedules.yaml`; see `docs/SCHEDULING_AND_RATE_LIMITS.md`. |

**API:** `POST /run/draft`, `POST /run/publish` (optional body: platform flags).

---

## 11. Out of scope (or future)

- **Publish history:** Optional future view (list of published posts with platform and time).
- **Serving reference file:** API can serve a stored reference file; UI could add “View” link per reference if needed.

See **docs/UI_PLANNING.md** and **docs/TODO.md** for more.
