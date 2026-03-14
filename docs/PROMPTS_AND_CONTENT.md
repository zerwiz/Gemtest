# Prompts and Content – Reference

Where **brand voice** and **platform prompt variants** are used, and how to change them (UI or code).

---

## 1. Brand voice

**What it does:** Injected into every caption-generation prompt so the AI matches your brand (e.g. “friendly, professional, enthusiastic”).

**Where it’s used:**

| Location | Purpose |
|----------|--------|
| **Caption generation** | Per-product brand voice when set (`get_brand_voice_for_product(product_id)`), else global Settings `BRAND_VOICE`. |
| **Global** | Settings → Brand voice (`BRAND_VOICE`); env overrides. **Per product:** Prompts → select product → "Brand voice (this product)" (`product_prompts[product_id].brand_voice`). |

**Default if unset:** `friendly, professional, enthusiastic`.

**How to change:**

- **UI (global):** **Settings** → **Brand voice** → **Save**. **UI (per product):** **Prompts** → select product → **Brand voice (this product)** → **Save prompts**.
- **Code:** Only to change the default fallback: in `content_generator.py`, edit the string in the f-string that contains `get_setting('BRAND_VOICE') or '...'`.
- **Env:** Set `BRAND_VOICE` in `configs/dev.env` (or your env) to override file-based value.

---

## 2. General content rules (hook, benefits, CTA, hashtags)

**What it does:** High-level rules applied to all platforms (e.g. “Include a catchy hook, highlight key benefits, add a clear CTA, use relevant hashtags where appropriate”). Injected as “Content rules” in the caption prompt when non-empty.

**Where it’s used:**

| Location | Purpose |
|----------|--------|
| **Caption generation** | `content_generator.py` → `generate_social_post()` calls `get_general_rules()` from `prompts_loader` and appends `- Content rules: {general_rules}` to the prompt when not empty. |
| **Storage** | `prompts_loader.py`: key `general_rules` in `data/prompts.json` or DB (`prompts_store` when `USE_SQLITE=1`). Default in `DEFAULT_PROMPTS["general_rules"]`. |

**How to change:**

- **UI:** **Prompts** (nav) → **General rules** textarea → **Save prompts**.
- **Code / defaults:** `systems/social-content-service/prompts_loader.py` → `DEFAULT_PROMPTS["general_rules"]`.
- **File (no DB):** Edit `systems/social-content-service/data/prompts.json` → `"general_rules": "..."`.

---

## 3. Platform-specific variants (Instagram, X, LinkedIn)

**What they do:** Per-platform **tone**, **constraints**, and **length** so captions fit each channel. Defaults are aligned with current best practices (Instagram: hook in first 125 chars, 5–15 hashtags; X: 280 chars, punchy hook; LinkedIn: 3–5 hashtags, professional, hook before “see more”).

**Where they’re used:**

| Location | Purpose |
|----------|--------|
| **Caption generation** | `content_generator.py` → `generate_social_post(platform_hint)` calls `get_platform_prompts(platform)` from `prompts_loader` and uses `tone`, `constraints`, `length` in the prompt. |
| **Storage** | `prompts_loader.py`: keys `instagram`, `x`, `linkedin` in `data/prompts.json` or DB; each is `{ "tone": "...", "constraints": "...", "length": "..." }`. Defaults in `DEFAULT_PROMPTS`. |

**Default variants (summary)** — based on platform limits and engagement research:

| Platform | Tone | Constraints | Length |
|----------|------|-------------|--------|
| **Instagram** | Conversational, authentic, visually engaging; match content and audience mood | Hook in first 125 characters; 5–15 hashtags at end (max 30); clear CTA | 2–4 short paragraphs; hook first; caption limit 2,200 chars |
| **X** | Punchy, conversational, authentic; every word counts; strong hook | Strict 280 characters; one CTA; optional single hashtag | One or two short sentences; must fit in 280 chars |
| **LinkedIn** | Professional yet authentic; expertise and value; B2B-friendly | First 3 lines hook before “see more”; 3–5 hashtags; short paragraphs, line breaks | 2–3 short paragraphs; 700–1,300 chars; hook first line; max 3,000 chars |

**How to change:**

- **UI:** **Prompts** (nav) → edit **Instagram**, **X**, **LinkedIn** (tone, constraints, length) → **Save prompts**.
- **Code / defaults:** `systems/social-content-service/prompts_loader.py` → `DEFAULT_PROMPTS["instagram"]`, `DEFAULT_PROMPTS["x"]`, `DEFAULT_PROMPTS["linkedin"]`.
- **File (no DB):** Edit `systems/social-content-service/data/prompts.json` → `"instagram"`, `"x"`, `"linkedin"` objects.

**Code path (no UI):** `content_generator.py` still has a fallback `PLATFORM_PROMPTS` dict; the live prompt uses **prompts_loader** (DB or file), so editing `PLATFORM_PROMPTS` only affects behavior when prompts_loader returns nothing for that platform.

---

## 3.1 Per-product, per-platform overrides

**What they do:** Optional overrides of **tone**, **constraints**, and **length** for a **specific product** on a **specific platform**. When generating a caption for product X on Instagram, the system uses: default Instagram prompts, then merges any overrides from `product_prompts[product_id].instagram`. Blank fields inherit from the default platform rules.

**Where they’re used:**

| Location | Purpose |
|----------|--------|
| **Caption generation** | `content_generator.py` → `generate_social_post()` calls `get_platform_prompts_for_product(platform, product_id)` so each product can have its own tone/constraints/length per platform. |
| **Storage** | `prompts_loader.py`: key `product_prompts` in `data/prompts.json` or DB; shape `{ "product_id": { "instagram": {...}, "x": {...}, "linkedin": {...} } }`. |

**How to change:**

- **UI:** **Prompts** (nav) → **Per-product, per-platform overrides** → select a **Product** → edit Instagram / X / LinkedIn (tone, constraints, length) for that product → **Save prompts**. Leave a field blank to use the default platform value.
- **API:** `GET /prompts` returns `product_prompts`; `PUT /prompts` accepts `product_prompts` in the body.

---

## 4. Chat and image concept

- **Chat:** Does **not** use brand voice or platform prompts; it uses product context (and optional RAG) and the user message. See `content_generator.py` → `chat_with_ai()`.
- **Image concept:** Uses product (+ optional reference text) only; no brand voice or platform prompts. See `content_generator.py` → `generate_image_concept()`.

---

## 5. Quick reference – where to edit

| What | UI | File (no DB) | Code default |
|------|----|--------------|--------------|
| Brand voice (global) | Settings → Brand voice | `data/settings.json` / env `BRAND_VOICE` | `content_generator.py` fallback |
| Brand voice (per product) | Prompts → select product → Brand voice (this product) | `prompts.json` → `product_prompts[id].brand_voice` | — |
| General rules | Prompts → General rules | `data/prompts.json` → `general_rules` | `prompts_loader.py` → `DEFAULT_PROMPTS["general_rules"]` |
| Instagram / X / LinkedIn | Prompts → per-platform fields | `data/prompts.json` → `instagram`, `x`, `linkedin` | `prompts_loader.py` → `DEFAULT_PROMPTS` |

When **USE_SQLITE=1** (default), prompts and settings are stored in the database; the UI (Prompts, Settings) is the main way to change them. File paths above still apply if you use `USE_SQLITE=0`.
