# UI Planning – Social Media AI Content System

## Purpose

Plan a **user interface** for the social content pipeline: draft review (human-in-the-loop), product selection, trigger generation/publish, and optional analytics. The UI bridges the existing CLI/orchestration layer and operators who need to approve or edit content before it goes live.

## Goals

- **Draft review:** View and edit AI-generated captions (and product/image) before publishing.
- **Approve / reject / publish:** One-click publish to selected platforms after review.
- **Product selection:** Pick which product to generate a post for (manual override of sequential/random).
- **Transparency:** See which platforms will receive the post and past publish results.

## User Roles (Assumed)

| Role | Needs |
|------|--------|
| **Content reviewer** | See drafts, edit caption, approve or reject, choose platforms. |
| **Operator** | Trigger “generate next draft,” view product list, see success/failure per platform. |
| **Admin (future)** | Brand voice, API status, scheduling (optional). |

## Screens / Views

### 1. Dashboard (Home)

- **Generate new draft** – Button: “Generate post” (calls backend: select product → Gemini → save draft).
- **Recent drafts** – List of draft cards (product name, date, caption preview, status: pending / published / rejected).
- **Quick stats (optional)** – Count of drafts this week, last publish time.

### 2. Draft detail (Review)

- **Product:** Name, description, features, price, **product image** (from `image_url`).
- **Caption:** Editable text area (pre-filled with Gemini output).
- **Actions:**  
  - **Publish** – Modal or inline: checkboxes for Instagram, X, LinkedIn → confirm → call publish API.  
  - **Regenerate** – “Generate again” for same product (new caption).  
  - **Reject / discard** – Mark as rejected or delete draft.

### 3. Products

- **List** – Table or cards: id, name, price, image thumbnail; source = `data/products.json` (read-only in v1, or link to future product CRUD).
- **Use for post** – “Create draft for this product” → same flow as “Generate post” with manual product selection.

### 4. Publish history (Optional v1)

- **List** – Post id, product, platforms published, timestamp, link to draft if still available.

## User Flows

1. **Generate and review**  
   Dashboard → “Generate post” → backend creates draft → redirect to Draft detail → user edits caption → Publish (select platforms) → success/error per platform.

2. **Review existing draft**  
   Dashboard → click draft in “Recent drafts” → Draft detail → edit / publish / reject.

3. **Post for a specific product**  
   Products → choose product → “Create draft for this product” → Draft detail → same as above.

## Tech Stack (Options)

- **Option A – Simple:** Static frontend (HTML/JS) or a minimal framework (e.g. Vue/React SPA), talking to a small **backend API** (e.g. FastAPI/Flask) that wraps existing `run.py` logic (generate draft, list drafts, publish by draft id). No DB in v1: drafts = files in `drafts/`, products = JSON.
- **Option B – Full app:** Next.js or similar; API routes call the same Python service (subprocess or HTTP to a small Python API). DB optional later for history and scheduling.
- **Option C – Local-only:** Electron or Tauri app that runs the Python scripts and reads/writes draft files and products JSON; no separate server.

**Recommendation for this repo:** Option A – thin API in `systems/social-content-service` (e.g. `api/` or `server.py`) plus a small frontend under `systems/admin-dashboard/` or `systems/content-dashboard/`, to align with existing `systems/` layout and keep deployment simple.

## Implementation Phases

| Phase | Scope | Deliverables |
|-------|--------|---------------|
| **UI.1** | API for UI | Endpoints: list drafts, get draft by id, generate draft (optional product id), publish draft (with platform flags), list products (read-only). |
| **UI.2** | Draft review UI | Dashboard (recent drafts + “Generate post”), Draft detail (view/edit caption, product + image, Publish / Regenerate / Reject). |
| **UI.3** | Products view | Products list from JSON; “Create draft for this product” → draft flow. |
| **UI.4** | Polish | Publish history, error toasts, loading states, optional scheduling (e.g. “publish at 9am”). |

## Mobile-friendly / responsive

The dashboard is **responsive and mobile-friendly**: it works on phones and tablets as well as desktop. Requirements (see also `docs/STYLE_GUIDE.md`):

- Viewport meta, fluid layout, no horizontal scroll.
- Touch-friendly tap targets (min ~44px).
- Wrapping nav and button groups, readable font sizes, safe-area support for notched devices.
- Inputs use 16px font size to avoid unwanted zoom on mobile.

## UI coverage – architecture guide

The UI must support **every** part of the high-level system architecture and step-by-step guide. Below is the mapping.

| System component | What the UI provides |
|------------------|----------------------|
| **1. Product knowledge base** | **Products** list; **Edit product** (name, description, features, price, image URL); **Reference files** upload/delete per product. Data source: JSON/CSV via loader. |
| **2. Product selector** | **Dashboard** “Generate post” (sequential); **Products** “Create draft” (manual pick). Optional: selector mode (sequential/random) in Settings later. |
| **3. Content generator (AI)** | **Settings**: Gemini API key, **Brand voice**. **Dashboard/Products**: “Generate for” platform (Instagram / X / LinkedIn). **Draft detail**: Regenerate caption, **Suggest image** (image concept text). Prompts are platform-specific in code; optional future: “Prompts” screen to view/edit templates. **Future:** Gemini image generation (e.g. Nano Banana / Gemini 2.5 Flash Image) to create actual pictures and show them in **Chat** and **Draft** UI (see TODO). |
| **4. Social media publisher** | **Settings**: Connect Meta/Instagram, X, LinkedIn (tokens, IDs). **Draft detail**: Publish with platform checkboxes; result per platform. Image: product/draft `image_url` used per API. |
| **5. Automation / orchestration** | **Scheduling** page: “Run draft job now,” “Run publish job now” (with platform checkboxes). Links to Option A (cron/systemd) and Option B (scheduler + schedules.yaml). |
| **Human-in-the-loop** | Drafts → review caption → edit → **Publish** or **Discard draft**. No auto-publish without review from UI. |
| **Auth & tokens** | All keys/tokens in **Settings**; never hardcoded; errors never echo secrets. |
| **Rate limits & errors** | Docs (SCHEDULING_AND_RATE_LIMITS.md); Scheduling UI points to them. Toasts for errors. |
| **Analytics (future)** | Phase 6: fetch engagement from APIs; UI to show per-post stats (likes, comments, shares). |

## Prompts & content

- **Brand voice:** Set in **Settings**; used in all caption and image-concept prompts.
- **Platform prompts:** Instagram, X, LinkedIn each have tone/length/constraints in `content_generator.py`; user chooses “Generate for” when creating a draft.
- **Prompt structure (guide):** Catchy hook, key benefits, CTA (e.g. link in bio), hashtags, brand voice – implemented in generator; optional future: UI to view or edit template text (see TODO).

## Out of Scope (For This Doc)

- Full product CRUD (add/edit/delete products in UI); v1 can remain file-based.
- Native mobile app; responsive web is enough for v1.
- Multi-user auth (single-operator or small team assumed).

## References

- Overall roadmap: `docs/PLANNING.md` (Phase 5 = human-in-the-loop / scheduling).
- Architecture: `docs/ARCHITECTURE.md`.
- Full task list and guide alignment: `docs/TODO.md` (section “Comprehensive guide alignment”).
- Service and APIs: `systems/social-content-service/README.md`, `docs/API_MAP.md`.
- User flows: `docs/USER_FLOW.md`.
