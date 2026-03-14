"""
SQLite backend for products, drafts, settings, and prompts.
All UI and API operations persist through this layer when the DB is enabled.
Database file: data/app.db (created on first use).
"""
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

SERVICE_DIR = Path(__file__).resolve().parent
DATA_DIR = SERVICE_DIR / "data"
DB_PATH = DATA_DIR / "app.db"

# Use SQLite when env is set or when DB file exists (so we can enable it and restart)
USE_DB = os.environ.get("USE_SQLITE", "1").strip().lower() in ("1", "true", "yes")


def _conn():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    if not USE_DB:
        return
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                features TEXT,
                price TEXT,
                image_url TEXT,
                created_at INTEGER,
                updated_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY,
                product_id TEXT,
                product_name TEXT,
                caption TEXT,
                image_url TEXT,
                created_at INTEGER NOT NULL,
                status TEXT DEFAULT 'draft'
            );
        """)
    try:
        with _conn() as c:
            c.execute("ALTER TABLE drafts ADD COLUMN status TEXT DEFAULT 'draft'")
    except Exception:
        pass
    try:
        with _conn() as c:
            c.execute("ALTER TABLE scheduled_jobs ADD COLUMN product_id TEXT")
    except Exception:
        pass
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS prompts_store (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                data TEXT
            );
            CREATE TABLE IF NOT EXISTS scheduled_jobs (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                job_type TEXT NOT NULL,
                cron TEXT NOT NULL,
                platforms TEXT,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at INTEGER NOT NULL,
                product_id TEXT
            );
            CREATE TABLE IF NOT EXISTS publish_history (
                id TEXT PRIMARY KEY,
                draft_id TEXT NOT NULL,
                product_name TEXT,
                platform TEXT NOT NULL,
                post_id TEXT NOT NULL,
                published_at INTEGER NOT NULL,
                likes_count INTEGER,
                comments_count INTEGER,
                shares_count INTEGER,
                last_fetched_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS scheduled_posts (
                id TEXT PRIMARY KEY,
                draft_id TEXT NOT NULL,
                scheduled_at INTEGER NOT NULL,
                platforms TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS video_tasks (
                id TEXT PRIMARY KEY,
                product_id TEXT,
                draft_id TEXT,
                prompt TEXT NOT NULL,
                reference_image_path TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                output_filename TEXT,
                error_message TEXT,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS short_publish_history (
                id TEXT PRIMARY KEY,
                video_task_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                post_id TEXT NOT NULL,
                published_at INTEGER NOT NULL,
                FOREIGN KEY (video_task_id) REFERENCES video_tasks(id)
            );
        """)


# --- Products ---

def db_load_products() -> list[dict]:
    if not USE_DB:
        return []
    init_db()
    with _conn() as c:
        rows = c.execute("SELECT id, name, description, features, price, image_url FROM products ORDER BY id").fetchall()
    out = []
    for r in rows:
        p = dict(r)
        if p.get("features"):
            try:
                p["features"] = json.loads(p["features"])
            except (TypeError, json.JSONDecodeError):
                p["features"] = []
        out.append(p)
    return out


def db_get_product(product_id: str) -> dict | None:
    if not USE_DB:
        return None
    init_db()
    with _conn() as c:
        row = c.execute("SELECT id, name, description, features, price, image_url FROM products WHERE id = ?", (product_id,)).fetchone()
    if not row:
        return None
    p = dict(row)
    if p.get("features"):
        try:
            p["features"] = json.loads(p["features"])
        except (TypeError, json.JSONDecodeError):
            p["features"] = []
    return p


def db_save_products(products: list[dict]) -> None:
    if not USE_DB:
        return
    init_db()
    t = int(time.time())
    with _conn() as c:
        c.execute("DELETE FROM products")
        for p in products:
            fid = p.get("id") or ""
            name = p.get("name") or ""
            desc = p.get("description") or ""
            features = p.get("features")
            if isinstance(features, list):
                features = json.dumps(features)
            elif features is not None:
                features = json.dumps(features) if not isinstance(features, str) else features
            else:
                features = "[]"
            price = p.get("price") or ""
            image_url = p.get("image_url") or ""
            c.execute(
                "INSERT OR REPLACE INTO products (id, name, description, features, price, image_url, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                (fid, name, desc, features, price, image_url, t, t),
            )


def db_create_product(
    product_id: str,
    name: str,
    description: str = "",
    features: str | list = "[]",
    price: str = "",
    image_url: str = "",
) -> dict | None:
    """Create a new product. Returns created product or None if id already exists."""
    if not USE_DB:
        return None
    if db_get_product(product_id):
        return None  # id exists
    init_db()
    t = int(time.time())
    if isinstance(features, list):
        feats_json = json.dumps(features)
    else:
        feats_json = features if isinstance(features, str) else "[]"
    with _conn() as c:
        c.execute(
            "INSERT INTO products (id, name, description, features, price, image_url, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            (product_id, name or "", description or "", feats_json, price or "", image_url or "", t, t),
        )
    return db_get_product(product_id)


def db_update_product(product_id: str, data: dict[str, Any]) -> dict | None:
    if not USE_DB:
        return None
    p = db_get_product(product_id)
    if not p:
        return None
    for k in ("name", "description", "features", "price", "image_url"):
        if k in data and data[k] is not None:
            p[k] = data[k]
    if isinstance(p.get("features"), str):
        try:
            p["features"] = json.loads(p["features"])
        except (TypeError, json.JSONDecodeError):
            p["features"] = []
    features = p.get("features")
    feats_json = json.dumps(features) if isinstance(features, list) else (features or "[]")
    t = int(time.time())
    with _conn() as c:
        c.execute(
            "UPDATE products SET name=?, description=?, features=?, price=?, image_url=?, updated_at=? WHERE id=?",
            (p.get("name") or "", p.get("description") or "", feats_json, p.get("price") or "", p.get("image_url") or "", t, product_id),
        )
    return db_get_product(product_id)


def db_delete_product(product_id: str) -> bool:
    """Delete a product by id. Returns True if deleted."""
    if not USE_DB:
        return False
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return c.rowcount > 0


# --- Drafts ---

def db_list_drafts() -> list[dict]:
    if not USE_DB:
        return []
    init_db()
    with _conn() as c:
        rows = c.execute(
            "SELECT id, product_id, product_name, caption, image_url, created_at FROM drafts WHERE (status IS NULL OR status = 'draft') ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def db_get_draft(draft_id: str) -> dict | None:
    if not USE_DB:
        return None
    init_db()
    with _conn() as c:
        row = c.execute(
            "SELECT id, product_id, product_name, caption, image_url, created_at FROM drafts WHERE id = ? AND (status IS NULL OR status = 'draft')", (draft_id,)
        ).fetchone()
    return dict(row) if row else None


def db_save_draft(draft_id: str, payload: dict) -> None:
    if not USE_DB:
        return
    init_db()
    t = int(time.time())
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO drafts (id, product_id, product_name, caption, image_url, created_at, status) VALUES (?,?,?,?,?,?,?)",
            (
                draft_id,
                payload.get("product_id") or "",
                payload.get("product_name") or "",
                payload.get("caption") or "",
                payload.get("image_url") or "",
                payload.get("created_at") or t,
                "draft",
            ),
        )


def db_update_draft_caption(draft_id: str, caption: str) -> None:
    if not USE_DB:
        return
    init_db()
    with _conn() as c:
        c.execute("UPDATE drafts SET caption = ? WHERE id = ?", (caption, draft_id))


def db_update_draft_image_url(draft_id: str, image_url: str) -> None:
    if not USE_DB:
        return
    init_db()
    with _conn() as c:
        c.execute("UPDATE drafts SET image_url = ? WHERE id = ?", (image_url, draft_id))


def db_mark_draft_discarded(draft_id: str) -> bool:
    """Mark draft as discarded (persist status). Draft stays in DB but is hidden from list."""
    if not USE_DB:
        return False
    init_db()
    with _conn() as c:
        c.execute("UPDATE drafts SET status = 'discarded' WHERE id = ?", (draft_id,))
        return c.rowcount > 0


def db_delete_draft(draft_id: str) -> bool:
    if not USE_DB:
        return False
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM drafts WHERE id = ?", (draft_id,))
        return c.rowcount > 0


# --- Settings ---

def db_get_setting(key: str) -> str:
    if not USE_DB:
        return ""
    init_db()
    with _conn() as c:
        row = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return (row[0] or "").strip() if row else ""


def db_get_all_settings() -> dict[str, str]:
    if not USE_DB:
        return {}
    init_db()
    with _conn() as c:
        rows = c.execute("SELECT key, value FROM settings").fetchall()
    return {r[0]: (r[1] or "").strip() for r in rows}


def db_save_settings(updates: dict[str, Any]) -> None:
    if not USE_DB:
        return
    init_db()
    with _conn() as c:
        for k, v in updates.items():
            if v is None:
                continue
            c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, str(v).strip()))


# --- Prompts ---

def db_load_prompts_raw() -> dict:
    if not USE_DB:
        return {}
    init_db()
    with _conn() as c:
        row = c.execute("SELECT data FROM prompts_store WHERE id = 1").fetchone()
    if not row or not row[0]:
        return {}
    try:
        return json.loads(row[0])
    except (TypeError, json.JSONDecodeError):
        return {}


def db_save_prompts_raw(data: dict) -> None:
    if not USE_DB:
        return
    init_db()
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO prompts_store (id, data) VALUES (1, ?)", (json.dumps(data),))


# --- Scheduled jobs (in-UI schedule builder) ---

def db_list_schedules() -> list[dict]:
    if not USE_DB:
        return []
    init_db()
    with _conn() as c:
        rows = c.execute(
            "SELECT id, name, job_type, cron, platforms, enabled, created_at, product_id FROM scheduled_jobs ORDER BY created_at DESC"
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if d.get("product_id") is None:
            d["product_id"] = ""
        if d.get("platforms"):
            try:
                d["platforms"] = json.loads(d["platforms"])
            except (TypeError, json.JSONDecodeError):
                d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
        else:
            d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
        out.append(d)
    return out


def db_get_schedule(job_id: str) -> dict | None:
    if not USE_DB:
        return None
    init_db()
    with _conn() as c:
        row = c.execute(
            "SELECT id, name, job_type, cron, platforms, enabled, created_at, product_id FROM scheduled_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    if d.get("product_id") is None:
        d["product_id"] = ""
    if d.get("platforms"):
        try:
            d["platforms"] = json.loads(d["platforms"])
        except (TypeError, json.JSONDecodeError):
            d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
    else:
        d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
    return d


def db_create_schedule(name: str, job_type: str, cron: str, platforms: dict | None = None, product_id: str | None = None) -> dict:
    if not USE_DB:
        raise RuntimeError("Database not enabled")
    init_db()
    import uuid
    job_id = str(uuid.uuid4())[:8]
    t = int(time.time())
    plat = json.dumps(platforms or {"instagram": True, "x": True, "linkedin": True})
    pid = (product_id or "").strip() or None
    with _conn() as c:
        c.execute(
            "INSERT INTO scheduled_jobs (id, name, job_type, cron, platforms, enabled, created_at, product_id) VALUES (?,?,?,?,?,1,?,?)",
            (job_id, name, job_type, cron, plat, t, pid),
        )
    return db_get_schedule(job_id) or {"id": job_id, "name": name, "job_type": job_type, "cron": cron, "platforms": platforms or {}, "enabled": 1, "created_at": t, "product_id": pid or ""}


def db_update_schedule(job_id: str, name: str | None = None, job_type: str | None = None, cron: str | None = None, platforms: dict | None = None, enabled: int | None = None, product_id: str | None = None) -> dict | None:
    if not USE_DB:
        return None
    init_db()
    row = db_get_schedule(job_id)
    if not row:
        return None
    if name is not None:
        row["name"] = name
    if job_type is not None:
        row["job_type"] = job_type
    if cron is not None:
        row["cron"] = cron
    if platforms is not None:
        row["platforms"] = platforms
    if enabled is not None:
        row["enabled"] = enabled
    if product_id is not None:
        row["product_id"] = (product_id or "").strip() or ""
    plat = json.dumps(row["platforms"])
    pid = row.get("product_id") or ""
    with _conn() as c:
        c.execute(
            "UPDATE scheduled_jobs SET name=?, job_type=?, cron=?, platforms=?, enabled=?, product_id=? WHERE id=?",
            (row["name"], row["job_type"], row["cron"], plat, row.get("enabled", 1), pid or None, job_id),
        )
    return db_get_schedule(job_id)


def db_delete_schedule(job_id: str) -> bool:
    if not USE_DB:
        return False
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM scheduled_jobs WHERE id = ?", (job_id,))
        return c.rowcount > 0


# --- Scheduled posts (one-off: publish this draft at this time) ---

def db_list_scheduled_posts(future_only: bool = False, status: str | None = "pending") -> list[dict]:
    if not USE_DB:
        return []
    init_db()
    t = int(time.time())
    with _conn() as c:
        if future_only:
            rows = c.execute(
                "SELECT id, draft_id, scheduled_at, platforms, status, created_at FROM scheduled_posts WHERE status = ? AND scheduled_at > ? ORDER BY scheduled_at ASC",
                (status or "pending", t),
            ).fetchall()
        else:
            q = "SELECT id, draft_id, scheduled_at, platforms, status, created_at FROM scheduled_posts WHERE 1=1"
            params = []
            if status:
                q += " AND status = ?"
                params.append(status)
            q += " ORDER BY scheduled_at DESC"
            rows = c.execute(q, params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if d.get("platforms"):
            try:
                d["platforms"] = json.loads(d["platforms"])
            except (TypeError, json.JSONDecodeError):
                d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
        else:
            d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
        out.append(d)
    return out


def db_get_scheduled_post(post_id: str) -> dict | None:
    if not USE_DB:
        return None
    init_db()
    with _conn() as c:
        row = c.execute(
            "SELECT id, draft_id, scheduled_at, platforms, status, created_at FROM scheduled_posts WHERE id = ?",
            (post_id,),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    if d.get("platforms"):
        try:
            d["platforms"] = json.loads(d["platforms"])
        except (TypeError, json.JSONDecodeError):
            d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
    else:
        d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
    return d


def db_create_scheduled_post(draft_id: str, scheduled_at: int, platforms: dict) -> dict:
    if not USE_DB:
        raise RuntimeError("Database not enabled")
    init_db()
    import uuid
    post_id = str(uuid.uuid4())[:12]
    t = int(time.time())
    plat = json.dumps(platforms or {"instagram": True, "x": True, "linkedin": True})
    with _conn() as c:
        c.execute(
            "INSERT INTO scheduled_posts (id, draft_id, scheduled_at, platforms, status, created_at) VALUES (?,?,?,?,?,?)",
            (post_id, draft_id, scheduled_at, plat, "pending", t),
        )
    return db_get_scheduled_post(post_id) or {"id": post_id, "draft_id": draft_id, "scheduled_at": scheduled_at, "platforms": platforms or {}, "status": "pending", "created_at": t}


def db_update_scheduled_post(post_id: str, scheduled_at: int | None = None, platforms: dict | None = None) -> dict | None:
    if not USE_DB:
        return None
    init_db()
    row = db_get_scheduled_post(post_id)
    if not row:
        return None
    if scheduled_at is not None:
        row["scheduled_at"] = scheduled_at
    if platforms is not None:
        row["platforms"] = platforms
    plat = json.dumps(row["platforms"])
    with _conn() as c:
        c.execute(
            "UPDATE scheduled_posts SET scheduled_at=?, platforms=? WHERE id=?",
            (row["scheduled_at"], plat, post_id),
        )
    return db_get_scheduled_post(post_id)


def db_mark_scheduled_post_published(post_id: str) -> bool:
    if not USE_DB:
        return False
    init_db()
    with _conn() as c:
        c.execute("UPDATE scheduled_posts SET status = 'published' WHERE id = ?", (post_id,))
        return c.rowcount > 0


def db_get_due_scheduled_posts() -> list[dict]:
    """Return scheduled_posts with status=pending and scheduled_at <= now."""
    if not USE_DB:
        return []
    init_db()
    t = int(time.time())
    with _conn() as c:
        rows = c.execute(
            "SELECT id, draft_id, scheduled_at, platforms, status, created_at FROM scheduled_posts WHERE status = 'pending' AND scheduled_at <= ? ORDER BY scheduled_at ASC",
            (t,),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if d.get("platforms"):
            try:
                d["platforms"] = json.loads(d["platforms"])
            except (TypeError, json.JSONDecodeError):
                d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
        else:
            d["platforms"] = {"instagram": True, "x": True, "linkedin": True}
        out.append(d)
    return out


def db_delete_scheduled_post(post_id: str) -> bool:
    if not USE_DB:
        return False
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM scheduled_posts WHERE id = ?", (post_id,))
        return c.rowcount > 0


# --- Publish history & analytics ---

def db_record_publish(draft_id: str, product_name: str, platform: str, post_id: str) -> str | None:
    """Record a successful publish. Returns record id or None."""
    if not USE_DB or not post_id:
        return None
    init_db()
    import uuid
    rec_id = str(uuid.uuid4())[:12]
    t = int(time.time())
    with _conn() as c:
        c.execute(
            "INSERT INTO publish_history (id, draft_id, product_name, platform, post_id, published_at) VALUES (?,?,?,?,?,?)",
            (rec_id, draft_id, (product_name or "").strip(), platform, str(post_id), t),
        )
    return rec_id


def db_list_publish_history(limit: int = 100) -> list[dict]:
    if not USE_DB:
        return []
    init_db()
    with _conn() as c:
        rows = c.execute(
            """SELECT id, draft_id, product_name, platform, post_id, published_at,
               likes_count, comments_count, shares_count, last_fetched_at
               FROM publish_history ORDER BY published_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def db_update_engagement(record_id: str, likes: int | None, comments: int | None, shares: int | None) -> None:
    if not USE_DB:
        return
    init_db()
    t = int(time.time())
    with _conn() as c:
        c.execute(
            "UPDATE publish_history SET likes_count=?, comments_count=?, shares_count=?, last_fetched_at=? WHERE id=?",
            (likes if likes is not None else 0, comments if comments is not None else 0, shares if shares is not None else 0, t, record_id),
        )


# --- Video tasks (Veo 3.1 long-running jobs) ---


def db_create_video_task(
    task_id: str,
    prompt: str,
    product_id: str | None = None,
    draft_id: str | None = None,
    reference_image_path: str | None = None,
) -> dict:
    """Create a video task with status pending. Returns the task row as dict."""
    if not USE_DB:
        return {"id": task_id, "status": "pending", "prompt": prompt}
    init_db()
    t = int(time.time())
    with _conn() as c:
        c.execute(
            """INSERT INTO video_tasks (id, product_id, draft_id, prompt, reference_image_path, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)""",
            (task_id, product_id, draft_id, prompt, reference_image_path, t, t),
        )
    return db_get_video_task(task_id) or {"id": task_id, "status": "pending"}


def db_get_video_task(task_id: str) -> dict | None:
    """Return video task by id or None."""
    if not USE_DB:
        return None
    init_db()
    with _conn() as c:
        row = c.execute("SELECT * FROM video_tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None


def db_update_video_task_status(
    task_id: str,
    status: str,
    output_filename: str | None = None,
    error_message: str | None = None,
) -> None:
    """Update status (generating|ready|failed) and optional output_filename or error_message."""
    if not USE_DB:
        return
    init_db()
    t = int(time.time())
    with _conn() as c:
        if output_filename is not None and error_message is not None:
            c.execute(
                "UPDATE video_tasks SET status=?, output_filename=?, error_message=?, updated_at=? WHERE id=?",
                (status, output_filename, error_message, t, task_id),
            )
        elif output_filename is not None:
            c.execute(
                "UPDATE video_tasks SET status=?, output_filename=?, updated_at=? WHERE id=?",
                (status, output_filename, t, task_id),
            )
        elif error_message is not None:
            c.execute(
                "UPDATE video_tasks SET status=?, error_message=?, updated_at=? WHERE id=?",
                (status, error_message, t, task_id),
            )
        else:
            c.execute("UPDATE video_tasks SET status=?, updated_at=? WHERE id=?", (status, t, task_id))


# --- Short publish history (Shorts → TikTok, Reels, YouTube) ---


def db_record_short_publish(video_task_id: str, platform: str, post_id: str) -> str | None:
    """Record a successful Short publish. Returns record id."""
    if not USE_DB:
        return None
    init_db()
    record_id = f"short_{video_task_id}_{platform}_{int(time.time())}"
    t = int(time.time())
    with _conn() as c:
        c.execute(
            "INSERT INTO short_publish_history (id, video_task_id, platform, post_id, published_at) VALUES (?,?,?,?,?)",
            (record_id, video_task_id, platform, post_id, t),
        )
    return record_id


def db_list_short_publish_for_task(video_task_id: str) -> list[dict]:
    """List platforms and post_ids for a given video task."""
    if not USE_DB:
        return []
    init_db()
    with _conn() as c:
        rows = c.execute(
            "SELECT id, video_task_id, platform, post_id, published_at FROM short_publish_history WHERE video_task_id = ? ORDER BY published_at DESC",
            (video_task_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def db_list_short_publish_history(limit: int = 50) -> list[dict]:
    """List recent Short publishes across all tasks."""
    if not USE_DB:
        return []
    init_db()
    with _conn() as c:
        rows = c.execute(
            "SELECT id, video_task_id, platform, post_id, published_at FROM short_publish_history ORDER BY published_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def is_db_enabled() -> bool:
    return USE_DB


def migrate_from_files() -> None:
    """If DB is empty, seed from existing JSON/files so nothing is lost when enabling SQLite."""
    if not USE_DB:
        return
    init_db()
    with _conn() as c:
        n_products = c.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        n_settings = c.execute("SELECT COUNT(*) FROM settings").fetchone()[0]
        n_prompts = c.execute("SELECT COUNT(*) FROM prompts_store WHERE id = 1").fetchone()[0]
    # Migrate products from data/products.json
    if n_products == 0:
        products_file = DATA_DIR / "products.json"
        if products_file.exists():
            try:
                raw = json.loads(products_file.read_text(encoding="utf-8"))
                items = raw if isinstance(raw, list) else [raw]
                valid = [p for p in items if isinstance(p, dict) and (p.get("id") or "").strip() and (p.get("name") or "").strip()]
                if valid:
                    db_save_products(valid)
            except Exception:
                pass
    # Migrate settings from data/settings.json
    if n_settings == 0:
        settings_file = DATA_DIR / "settings.json"
        if settings_file.exists():
            try:
                raw = json.loads(settings_file.read_text(encoding="utf-8"))
                if raw:
                    db_save_settings(raw)
            except Exception:
                pass
    # Migrate prompts from data/prompts.json
    if n_prompts == 0:
        prompts_file = DATA_DIR / "prompts.json"
        if prompts_file.exists():
            try:
                raw = json.loads(prompts_file.read_text(encoding="utf-8"))
                if raw:
                    db_save_prompts_raw(raw)
            except Exception:
                pass
    # Migrate drafts from drafts/*.json
    drafts_dir = SERVICE_DIR / "drafts"
    if drafts_dir.exists():
        for f in drafts_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                draft_id = f.stem
                created = int(f.stat().st_mtime)
                db_save_draft(draft_id, {
                    "product_id": data.get("product_id"),
                    "product_name": data.get("product_name", ""),
                    "caption": data.get("caption", ""),
                    "image_url": data.get("image_url", ""),
                    "created_at": created,
                })
            except Exception:
                pass
