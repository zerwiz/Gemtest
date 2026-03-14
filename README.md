# Gemtest – Social Media AI Content System

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![Google Gemini](https://img.shields.io/badge/Google-Gemini%20%26%20Veo-orange.svg)](https://ai.google.dev/)

**Gemtest** connects **Google Gemini** (and Veo 3.1 for video) with social media to generate and publish product-based content. Use a product catalog, AI-generated captions and images, optional **YouTube Shorts / TikTok / Instagram Reels** video, and one-click publish to **Instagram**, **X (Twitter)**, and **LinkedIn**.

---

## Table of contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Branches](#branches)
- [Important notes](#important-notes)

---

## Features

- **AI captions** – Gemini generates platform-optimized captions from your product data and brand voice.
- **Product images** – Vertex AI (Imagen) generates product shots; use aspect ratios for Instagram, X, or LinkedIn.
- **Video Shorts** – Veo 3.1 creates vertical 9:16 clips (image-to-video with optional product reference). Async: start job → poll status → download or publish.
- **Publish Shorts** – Push generated Shorts to **TikTok**, **Instagram Reels**, and **YouTube** (configure in Settings).
- **Multi-platform publish** – Publish drafts to Instagram, X, and LinkedIn with one action.
- **Scheduling** – Cron-based jobs and one-off scheduled posts (publish a draft at a set time).
- **Dashboard** – Single-page UI: products, drafts, prompts, settings, scheduling, analytics, chat, video.
- **SQLite backend** – Products, drafts, settings, prompts, video tasks, and publish history in `data/app.db` (or file-based when disabled).
- **Self-hosted AI (optional)** – Run **Ollama** (text) and **Stable Diffusion** (images) in Docker for fully local captions and product images; no Gemini/Vertex required. See [docs/SELF_HOSTED_AI.md](docs/SELF_HOSTED_AI.md).

---

## Tech stack

| Layer | Technology |
|--------|------------|
| **AI** | Google Gemini (text), Vertex AI (images), Veo 3.1 (video). Optional: Ollama (text), Stable Diffusion (images) for self-hosted. |
| **Backend** | Python 3.10+, FastAPI, Uvicorn |
| **Storage** | SQLite (`data/app.db`), optional JSON/files |
| **Frontend** | Static dashboard (HTML/JS), served by dev server or any static host |
| **Publish** | Meta Graph API (Instagram), X API v2, LinkedIn API, TikTok Content Posting API, YouTube Data API v3 |

---

## Prerequisites

- **Python 3.10+**
- **Google Gemini API key** ([Google AI Studio](https://aistudio.google.com)) – required for captions and (optionally) Veo video.
- **Optional:** Google Cloud project + Vertex AI (for product images), Meta/X/LinkedIn/TikTok/YouTube credentials (for publishing). See [docs/API_MAP.md](docs/API_MAP.md).

---

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/zerwiz/Gemtest.git
   cd Gemtest
   ```

2. **Run the install script** (creates venv, installs dependencies, copies config example, creates data dirs)
   ```bash
   ./install.sh
   ```
   Or: `make install` or `./setup.sh`

3. **Configure environment**  
   Edit `configs/dev.env` and set at least:
   - `GOOGLE_API_KEY` – from [Google AI Studio](https://aistudio.google.com).

   See `configs/dev.env.example` and [docs/API_MAP.md](docs/API_MAP.md) for all variables (Vertex, Meta, X, LinkedIn, video, Shorts publishing).

---

## Configuration

| What | Where |
|------|--------|
| **Env vars** | `configs/dev.env` (copy from `configs/dev.env.example`). Never commit real keys. |
| **Dashboard settings** | Settings UI stores keys in DB or `data/settings.json` (same keys as env). |
| **Video / Shorts** | `VIDEO_MODEL`, `VIDEO_STORAGE_PATH`, `DEFAULT_VIDEO_DURATION`; for publish: `TIKTOK_ACCESS_TOKEN`, YouTube OAuth, `PUBLIC_VIDEO_BASE_URL`. See [docs/VIDEO_GENERATION.md](docs/VIDEO_GENERATION.md). |

---

## Usage

### Start the API (required for generate/publish)

```bash
source configs/dev.env
cd systems/social-content-service && source .venv/bin/activate
uvicorn api:app --reload --port 5000
```

Leave this running. API base: **http://127.0.0.1:5000**

### Start the dashboard

In another terminal, from repo root:

```bash
./start.sh
```

Opens **http://127.0.0.1:8000** and your browser.

To stop everything (API + dashboard): **`./stop.sh`** or **`make stop`**.

### Quick flow

1. **Settings** → Add **Google Gemini API key** (required for captions).
2. **Products** → Add or import products (JSON/CSV).
3. **Dashboard** → **Generate post** (choose platform; optionally “With picture” for Vertex image).
4. **Drafts** → Review, edit caption, then **Publish** (Instagram / X / LinkedIn).
5. **Video** → Use **Video** to create a Short (prompt + optional reference image), poll until ready, then **Publish** to TikTok / Reels / YouTube if configured.

### CLI (no dashboard)

```bash
source configs/dev.env
cd systems/social-content-service && source .venv/bin/activate
python run.py --draft-only   # generate draft only
python run.py               # generate and publish (if tokens set)
```

Or use the boot script: `./boot/main.sh --draft-only`

---

## Project structure

```
Gemtest/
├── README.md                 # This file
├── setup.sh                  # One-time install (venv, deps, config, dirs)
├── start.sh                  # Start dashboard dev server
├── stop.sh                   # Stop API and dashboard (ports 5000, 8000)
├── .gitignore
├── boot/                     # Entry point & config
│   ├── main.sh
│   ├── env-loader.sh
│   └── services.yaml
├── configs/
│   ├── dev.env.example       # Template (copy to dev.env)
│   └── *.env                 # Not committed
├── docs/                     # Documentation
│   ├── API_MAP.md            # External APIs & env vars
│   ├── ARCHITECTURE.md       # System design & diagrams
│   ├── VIDEO_GENERATION.md   # Veo 3.1 & Shorts publishing
│   ├── IMAGE_GENERATION.md   # Vertex image
│   ├── PLANNING.md, USER_FLOW.md, ...
│   └── CHANGELOG.md
├── scripts/
│   ├── dev_server.py         # Serves dashboard on port 8000
│   ├── deploy.sh
│   └── ...
├── systems/
│   ├── social-content-service/   # Backend (FastAPI, Gemini, Veo, publishers)
│   │   ├── api.py
│   │   ├── database.py
│   │   ├── vertex_video.py      # Veo 3.1 Shorts
│   │   ├── vertex_image.py
│   │   ├── content_generator.py
│   │   ├── publishers/          # Instagram, X, LinkedIn, TikTok, YouTube
│   │   ├── requirements.txt
│   │   └── data/                # app.db, generated/, videos/ (gitignored)
│   ├── admin-dashboard/         # Static UI
│   └── scheduler/               # Optional scheduler service
└── tests/
    ├── integration/
    ├── e2e/
    └── load/
```

---

## Documentation

| Doc | Description |
|-----|--------------|
| [docs/API_MAP.md](docs/API_MAP.md) | All external APIs, endpoints, env vars (Gemini, Veo, Meta, X, LinkedIn, TikTok, YouTube). |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | High-level architecture, Mermaid diagrams, data flow. |
| [docs/SELF_HOSTED_AI.md](docs/SELF_HOSTED_AI.md) | Self-hosted Docker AI: which models for text and images, env vars, fully local setup. |
| [docs/VIDEO_GENERATION.md](docs/VIDEO_GENERATION.md) | Veo 3.1 Shorts: generate, poll status, publish to TikTok/Reels/YouTube. |
| [docs/IMAGE_GENERATION.md](docs/IMAGE_GENERATION.md) | Vertex AI product images. |
| [docs/USER_FLOW.md](docs/USER_FLOW.md) | Step-by-step user flow. |
| [docs/PLANNING.md](docs/PLANNING.md) | Roadmap and planning. |
| [systems/social-content-service/README.md](systems/social-content-service/README.md) | Backend service setup and endpoints. |

---

## Branches

- **`main`** – Default branch; stable, deployable code.
- **`gemini`** – Integration branch for Gemini/Veo and AI content features. Merged into `main` when ready.

---

## Important notes

- **Secrets** – Keep API keys and tokens in `configs/*.env` or Settings only. Never commit real credentials; `configs/*.env` is gitignored.
- **Review before posting** – Prefer draft-only runs or a human review step before enabling live publish.
- **Video** – Veo generation is asynchronous (1–6 minutes). Use `GET /video/status/{task_id}` to poll until `ready`, then download or publish Shorts.

---

## License

See [LICENSE](LICENSE) in the repository (add a license file if needed).

---

**Gemtest** – Powered by [Google Gemini](https://ai.google.dev/) and [Veo 3.1](https://ai.google.dev/gemini-api/docs/video).
