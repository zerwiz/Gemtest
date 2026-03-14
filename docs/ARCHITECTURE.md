# Architecture – Social Media AI Content System

This document describes the **whole system** using **Mermaid** diagrams. For a narrative overview, see [SYSTEM_OVERVIEW.md](SYSTEM_OVERVIEW.md).

---

## 1. System context (high-level)

Who uses the system and which external systems it talks to.

```mermaid
flowchart LR
  subgraph Users
    U[User]
  end
  subgraph System["Social Media AI Content System"]
    UI[Admin Dashboard]
    API[Social Content Service]
  end
  subgraph External["External Services"]
    G[Google Gemini]
    V[Vertex AI]
    M[Meta / Instagram]
    X[X Twitter]
    L[LinkedIn]
  end
  U -->|"HTTP (browser)"| UI
  UI -->|"REST (port 5000)"| API
  API --> G
  API --> V
  API --> M
  API --> X
  API --> L
```

- **User** uses the **Admin Dashboard** (single-page app) in the browser.
- The **Dashboard** calls the **Social Content Service** (FastAPI) over HTTP.
- The **Service** calls **Gemini** (captions, chat, image concepts), **Vertex AI** (product images), and **Meta**, **X**, **LinkedIn** (publish and analytics). Optionally, self-hosted **Ollama** (text) and **Stable Diffusion** (images) replace Gemini/Vertex for fully local operation; see [SELF_HOSTED_AI.md](SELF_HOSTED_AI.md).

---

## 2. Containers and components

What runs inside the system and how it is layered.

```mermaid
flowchart TB
  subgraph Frontend["Frontend"]
    Dashboard["Admin Dashboard\n(HTML/JS, hash routing)\nDashboard | Products | Drafts | Prompts\nScheduling | Analytics | Chat | Settings"]
  end

  subgraph Backend["Social Content Service (FastAPI)"]
    API["api.py\nREST endpoints"]
    ProductLoader["product_loader"]
    ContentGen["content_generator\n(Gemini)"]
    PromptsLoader["prompts_loader"]
    SettingsLoader["settings_loader"]
    Publishers["publishers\n(IG, X, LinkedIn)"]
    Refs["references"]
    TokenRefresh["token_refresh"]
    VertexImg["vertex_image"]
    VertexVideo["vertex_video\n(Veo 3.1)"]
    DB["database\n(SQLite)"]
  end

  subgraph Storage["Storage"]
    SQLite[("SQLite\napp.db")]
    DataDir["data/\nproducts, prompts, settings\nreferences, generated, videos"]
    DraftsDir["drafts/"]
  end

  Dashboard -->|"HTTP"| API
  API --> ProductLoader
  API --> ContentGen
  API --> PromptsLoader
  API --> SettingsLoader
  API --> Publishers
  API --> Refs
  API --> TokenRefresh
  API --> VertexImg
  API --> VertexVideo
  API --> DB
  ProductLoader --> SQLite
  ProductLoader --> DataDir
  PromptsLoader --> SQLite
  PromptsLoader --> DataDir
  SettingsLoader --> SQLite
  SettingsLoader --> DataDir
  DB --> SQLite
  Refs --> DataDir
  VertexImg --> DataDir
  VertexVideo --> DataDir
  ContentGen --> PromptsLoader
  ContentGen --> SettingsLoader
```

- **Admin Dashboard**: single-page app; all UI (drafts, products, prompts, scheduling, analytics, chat, settings).
- **Social Content Service**: one FastAPI app; `api.py` plus product_loader, content_generator, prompts_loader, settings_loader, publishers, references, token_refresh, vertex_image, database.
- **Storage**: by default SQLite (`data/app.db`); file-based fallback uses `data/` and `drafts/` when `USE_SQLITE=0`.

---

## 3. End-to-end data flow (pipeline)

From product catalog to published post.

```mermaid
flowchart LR
  subgraph Input
    P[Product catalog]
    Refs[Reference files]
  end
  subgraph Generate
    S[Product selector]
    G[Gemini\ncaption]
    V[Vertex AI\nimage]
  end
  subgraph Review
    D[Draft]
  end
  subgraph Publish
    IG[Instagram]
    X[X]
    LI[LinkedIn]
  end
  subgraph Track
    H[Publish history\n+ engagement]
  end
  P --> S
  S --> G
  P --> V
  Refs --> G
  G --> D
  V --> D
  D --> IG
  D --> X
  D --> LI
  IG --> H
  X --> H
  LI --> H
```

- **Product catalog** and **reference files** feed the **product selector** and **Gemini** (and optionally **Vertex** for images).
- **Draft** holds caption and optional image; human reviews then **publish** to **Instagram**, **X**, **LinkedIn**.
- **Publish history** records each post and can fetch **engagement** from the platforms.

---

## 4. Draft creation flow (sequence)

What happens when the user creates a new draft (with optional product image).

```mermaid
sequenceDiagram
  participant U as User
  participant UI as Dashboard
  participant API as Social Content Service
  participant DB as Database
  participant Gemini as Google Gemini
  participant Vertex as Vertex AI

  U->>UI: Generate post (Optimize for X, With picture: Yes)
  UI->>API: POST /drafts/generate { platform_hint, with_picture }
  API->>API: get_next_product()
  API->>DB: get product (or sequential)
  DB-->>API: product
  API->>Gemini: generate_social_post(product, platform, refs)
  Gemini-->>API: caption
  alt with_picture
    API->>Vertex: generate_product_image(product, aspect_ratio)
    Vertex-->>API: image file
    API->>API: set image_url = /generated/xxx.png
  end
  API->>DB: db_save_draft(id, caption, image_url, ...)
  DB-->>API: ok
  API-->>UI: { id, product_name }
  UI->>UI: loadDrafts(), show draft detail
```

- User chooses platform and “With picture” in the UI; Dashboard calls `POST /drafts/generate`.
- Service loads product, gets **caption** from Gemini, optionally gets **image** from Vertex, then saves the **draft** and returns its id.

---

## 5. Publish flow (sequence)

What happens when the user publishes a draft to one or more platforms.

```mermaid
sequenceDiagram
  participant U as User
  participant UI as Dashboard
  participant API as Social Content Service
  participant DB as Database
  participant IG as Meta/Instagram
  participant X as X API
  participant LI as LinkedIn

  U->>UI: Publish (Instagram, X checked)
  UI->>API: POST /drafts/{id}/publish { instagram, x, linkedin }
  API->>DB: db_get_draft(id)
  DB-->>API: draft (caption, image_url)
  par Instagram
    API->>IG: create container (image_url, caption) → publish
    IG-->>API: post_id
  and X
    API->>API: fetch image from image_url if needed
    API->>X: upload media → create tweet
    X-->>API: post_id
  end
  API->>DB: db_record_publish(draft_id, platform, post_id, ...)
  API-->>UI: { instagram: { success, post_id }, x: { ... } }
  UI->>U: show result per platform
```

- User selects platforms and clicks Publish; Dashboard calls `POST /drafts/{id}/publish`.
- Service loads the draft, then calls each selected platform API (Meta/IG, X, LinkedIn), records the result in **publish_history**, and returns per-platform success/post_id to the UI.

---

## 5a. Video generation (Veo 3.1 Shorts)

Video is a **long-running background task** (about 1–6 minutes). The API returns a `task_id` immediately; the dashboard polls `GET /video/status/{task_id}` until status is `ready` or `failed`, then uses `output_url` to play or download.

```mermaid
sequenceDiagram
  participant U as User
  participant UI as Dashboard
  participant API as Social Content Service
  participant DB as Database
  participant Veo as Veo 3.1 (Gemini API)

  U->>UI: Create Short (prompt, optional reference image)
  UI->>API: POST /video/generate { prompt, product_id?, reference_image_path? }
  API->>DB: db_create_video_task(pending)
  API->>API: Start background thread
  API-->>UI: { task_id, status: "pending" }

  loop Poll every 10–20s
    UI->>API: GET /video/status/{task_id}
    API->>DB: db_get_video_task
    DB-->>API: task
    API-->>UI: { status, output_url? }
  end

  par Background thread
    API->>Veo: generate_videos (9:16, 8s)
    loop Poll operation
      API->>Veo: operations.get(operation)
      Veo-->>API: not done / done
    end
    Veo-->>API: generated video
    API->>API: save to VIDEO_STORAGE_PATH
    API->>DB: db_update_video_task_status(ready, output_filename)
  end

  UI->>API: GET /videos/{filename}
  API-->>UI: video file
```

- **Orchestration**: FastAPI + background thread (no blocking). Status stored in **video_tasks** (pending → generating → ready | failed).
- **Media**: Generated clips saved under `VIDEO_STORAGE_PATH` (e.g. `data/videos`); served at `GET /videos/{filename}`.
- **Shorts publishing**: Once a task is `ready`, `POST /video/publish` can push the same Short to **TikTok**, **Instagram Reels**, and **YouTube**. Reels and TikTok require a public video URL (`PUBLIC_VIDEO_BASE_URL`); YouTube uploads the file directly. Connection status for Shorts (shorts_instagram, shorts_tiktok, shorts_youtube) is exposed in **Settings**.
- See [VIDEO_GENERATION.md](VIDEO_GENERATION.md) for config, API details, reference-image/audio prompting, and Shorts publishing.

---

## 6. Scheduled posts (sequence)

One-off “publish this draft at this time” and how the runner works.

```mermaid
sequenceDiagram
  participant U as User
  participant UI as Dashboard
  participant API as Social Content Service
  participant DB as Database
  participant Runner as Scheduled runner (every minute)
  participant Platforms as IG / X / LinkedIn

  U->>UI: Schedule for later (date, time, platforms)
  UI->>API: POST /scheduled-posts { draft_id, scheduled_at, platforms }
  API->>DB: db_create_scheduled_post(...)
  API-->>UI: ok

  loop Every minute
    Runner->>API: (in-process tick)
    API->>DB: db_get_due_scheduled_posts()
    DB-->>API: list of due posts
    loop For each due post
      API->>DB: db_get_draft(draft_id)
      API->>Platforms: publish (same as manual publish)
      API->>DB: db_mark_scheduled_post_published(id)
    end
  end
```

- User creates a **scheduled post** (draft + datetime + platforms); API stores it in the DB.
- A **runner** (in-process, every minute) loads **due** scheduled posts, publishes each draft to the selected platforms, then marks the scheduled post as published.

---

## 7. Data model (conceptual)

Main entities and how they relate.

```mermaid
erDiagram
  products ||--o{ references : "has"
  products ||--o{ drafts : "used in"
  products ||--o{ video_tasks : "optional"
  drafts ||--o{ scheduled_posts : "can be"
  drafts ||--o{ publish_history : "results in"
  settings }o--|| products : "config for"
  prompts_store }o--o{ products : "product_prompts"

  products {
    string id PK
    string name
    string description
    string features
    string price
    string image_url
  }

  drafts {
    string id PK
    string product_id FK
    string product_name
    string caption
    string image_url
    int created_at
    string status
  }

  scheduled_posts {
    string id PK
    string draft_id FK
    int scheduled_at
    string platforms
  }

  publish_history {
    string id PK
    string draft_id FK
    string platform
    string post_id
    int published_at
  }

  video_tasks {
    string id PK
    string product_id FK
    string draft_id FK
    string prompt
    string status
    string output_filename
    int created_at
    int updated_at
  }

  settings {
    string key PK
    string value
  }

  prompts_store {
    int id PK
    string data
  }

  references {
    string product_id FK
    string filename
  }
```

- **products**: catalog; optional **references** (files) per product.
- **drafts**: one product, caption, optional image_url, status (draft/discarded).
- **scheduled_posts**: one draft, scheduled_at (Unix), platforms (JSON).
- **publish_history**: one draft, per platform, post_id and optional engagement.
- **settings**: key/value (tokens, Gemini key, Vertex config, etc.).
- **prompts_store**: single row with JSON (general_rules, instagram, x, linkedin, product_prompts).

---

## 8. External integrations (overview)

How the service connects to third-party APIs.

```mermaid
flowchart TB
  subgraph Service["Social Content Service"]
    API[api.py]
  end
  subgraph Google["Google"]
    Gemini["Gemini\ncaptions, chat, image concept"]
    Vertex["Vertex AI\nImagen / product images"]
  end
  subgraph Social["Social Platforms"]
    Meta["Meta Graph API\nInstagram publish"]
    XAPI["X API v2\nTweet + media"]
    LinkedIn["LinkedIn Share API"]
  end

  API -->|"GOOGLE_API_KEY"| Gemini
  API -->|"GOOGLE_CLOUD_PROJECT\nVertex config"| Vertex
  API -->|"META_PAGE_ACCESS_TOKEN\nINSTAGRAM_ACCOUNT_ID"| Meta
  API -->|"X_* tokens"| XAPI
  API -->|"LINKEDIN_ACCESS_TOKEN\nLINKEDIN_PERSON_URN"| LinkedIn
```

- **Gemini**: caption generation, chat, image-concept text (API key).
- **Vertex AI**: product image generation (GCP project, location, model; ADC or service account).
- **Meta**: Instagram publish (Page token + IG account ID; optional token refresh).
- **X**: tweet with media (API key, secret, access tokens).
- **LinkedIn**: share with image (access token, person URN; optional refresh).

See [API_MAP.md](API_MAP.md), [TOKEN_REFRESH.md](TOKEN_REFRESH.md), [IMAGE_GENERATION.md](IMAGE_GENERATION.md) for details.

---

## 9. Deployment (simplified)

How the pieces are run in a typical setup.

```mermaid
flowchart LR
  subgraph Dev["Development"]
    Browser["Browser\n:8000 or file"]
    DevServer["Dev server\n(e.g. port 8000)"]
    API["uvicorn api:app\nport 5000"]
    SQLite[("data/app.db")]
  end
  subgraph Config["Config"]
    Env["configs/dev.env\n(secrets)"]
  end
  Browser --> DevServer
  DevServer -->|"static"| Browser
  Browser -->|"REST"| API
  API --> SQLite
  API --> Env
```

- **Dashboard**: static files served by a dev server (e.g. `./start.sh`) or any web server; browser loads the SPA and calls the API.
- **Social Content Service**: run with `uvicorn api:app --port 5000`; loads env from `configs/*.env`; uses SQLite by default.
- **Production**: use `scripts/deploy.sh` (or similar) to start the API in the background; serve the dashboard via your own web server or CDN.

---

## 10. Security and operations (summary)

```mermaid
flowchart LR
  subgraph Secrets["Secrets"]
    Env["Environment variables"]
    Config["configs/*.env\n(gitignored)"]
    Settings["Settings in DB\n(overridable by env)"]
  end
  subgraph Safety["Safety"]
    Draft["Draft review\nbefore publish"]
    DraftOnly["PUBLISH_DRAFT_ONLY\nflag"]
    Refresh["Token refresh\nMeta / LinkedIn"]
  end
  Env --> Config
  Config --> Settings
  Draft --> DraftOnly
  Refresh --> Settings
```

- **Secrets**: only in env or `configs/*.env`; never hardcoded; Settings in DB can be overridden by env.
- **Safety**: human reviews drafts; optional `PUBLISH_DRAFT_ONLY`; token refresh for Meta and LinkedIn.

---

## Related docs

| Document | Purpose |
|----------|---------|
| [SYSTEM_OVERVIEW.md](SYSTEM_OVERVIEW.md) | What the system does (narrative) |
| [API_MAP.md](API_MAP.md) | Endpoints and external APIs |
| [USER_FLOW.md](USER_FLOW.md) | User tasks and UI mapping |
| [IMAGE_GENERATION.md](IMAGE_GENERATION.md) | Vertex AI image setup |
| [TOKEN_REFRESH.md](TOKEN_REFRESH.md) | Meta / LinkedIn token refresh |
