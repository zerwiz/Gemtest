# Admin Dashboard

Content review UI: generate drafts, edit captions, publish to Instagram / X / LinkedIn. **Mobile-friendly** (responsive, touch targets). See **docs/UI_PLANNING.md** and **docs/STYLE_GUIDE.md**.

## Run (two terminals)

1. **API** (from `systems/social-content-service`):
   ```bash
   source .venv/bin/activate   # or use venv
   uvicorn api:app --reload --port 5000
   ```

2. **Dev server** (from repo root):
   ```bash
   python scripts/dev_server.py
   ```
   Opens **http://127.0.0.1:8000** – dashboard talks to API at `http://127.0.0.1:5000`.

## Features

- **Dashboard:** Generate post (sequential product), list drafts, open draft.
- **Draft detail:** Edit caption, Save, Publish (choose platforms), Regenerate caption.
- **Products:** List products; Create draft or Edit (product text + upload reference files). “Create draft” for a specific product.
- **Chat:** Chat with the AI (Gemini). Choose a product to talk about (RAG). General chat when no product is selected.
- **Settings:** Connect Gemini (API key), brand voice, and social accounts (Instagram, X, LinkedIn). Stored in data/settings.json; env vars still override.
