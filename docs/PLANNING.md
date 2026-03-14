# Social Media AI Content System – Planning & Roadmap

## Overview

This project implements an AI-powered pipeline that connects **Google Gemini** with social media accounts to generate and publish product-related content. The system uses a product knowledge base, an optional product selector, a Gemini-based content generator, and platform-specific publishers (Meta/Instagram, X, LinkedIn).

## High-Level Workflow

1. **Product Knowledge Base** → Structured product data (JSON/CSV).
2. **Product Selector** → Chooses which product to post (loop, random, or manual).
3. **Content Generator (Gemini)** → Generates caption and optional image concepts from product details.
4. **Social Media Publisher** → Publishes via platform APIs (Graph API, X API, LinkedIn API).
5. **Orchestration** → Script/service that runs the pipeline and optional scheduling.

## Phases & Status

| Phase | Description | Status |
|-------|-------------|--------|
| **Phase 1** | Product knowledge base (JSON), configs, env | Done |
| **Phase 2** | Gemini integration, content generation | Done |
| **Phase 3** | Social API connectors (Meta/IG, X, LinkedIn) | Done |
| **Phase 4** | Orchestration script, CLI, draft-before-publish | Done |
| **Phase 5** | Human-in-the-loop (draft review), scheduling | Planned |
| **Phase 6** | Analytics integration, rate limiting, retries | Planned |

## Integration Notes

- **Gemini:** API key from [aistudio.google.com](https://aistudio.google.com); use `google-generativeai` (Python).
- **Meta/Instagram:** Facebook App, Business Page, IG account linked; Graph API; App Review for `instagram_content_publish`.
- **X (Twitter):** Developer account; v2 API for media upload + tweet.
- **LinkedIn:** App on LinkedIn Developer Portal; register asset → upload → create share.

## Timelines & Dependencies

- Boot and configs: no external deps.
- Content service: depends on `GOOGLE_API_KEY` in env.
- Publishers: each platform requires its own app, tokens, and (where applicable) App Review.

## References

- **Full task list:** `docs/TODO.md`
- **User flows (how to use the system):** `docs/USER_FLOW.md`
- Architecture details: `docs/ARCHITECTURE.md`
- API endpoints and auth: `docs/API_MAP.md`
- **UI (draft review, dashboard):** `docs/UI_PLANNING.md`
- Service setup: `systems/social-content-service/README.md`
