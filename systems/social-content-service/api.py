#!/usr/bin/env python3
"""
API for the dashboard UI: drafts and products.
Run with: uvicorn api:app --reload --port 5000
"""
import json
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

# Import after setting up path so we can run from repo root or service dir
SERVICE_DIR = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(SERVICE_DIR))

from product_selector import get_next_product, load_products
from product_loader import (
    get_product_by_id,
    update_product as persist_product,
    create_product as create_product_fn,
    delete_product as delete_product_fn,
    save_products,
    load_from_json,
    load_from_csv,
    validate_product,
    PRODUCTS_JSON,
)
from content_generator import generate_social_post, chat_with_ai, generate_image_concept
from publishers import (
    post_to_instagram,
    post_to_x,
    post_to_linkedin,
    post_reel_to_instagram,
    post_short_to_tiktok,
    post_short_to_youtube,
)
from references import (
    add_reference,
    delete_reference as ref_delete,
    get_reference_context,
    get_reference_path,
    list_references,
    ref_dir,
)
from settings_loader import get_connection_status, save_settings
from prompts_loader import (
    load_prompts,
    save_prompts,
    list_prompt_library,
    save_to_prompt_library,
    load_from_prompt_library,
    delete_from_prompt_library,
)
from run import run_social_media_automation

try:
    from database import (
        init_db,
        is_db_enabled,
        db_list_drafts,
        db_get_draft,
        db_save_draft,
        db_update_draft_caption,
        db_update_draft_image_url,
        db_mark_draft_discarded,
        db_delete_draft,
        migrate_from_files,
        db_list_schedules,
        db_get_schedule,
        db_create_schedule,
        db_update_schedule,
        db_delete_schedule,
        db_record_publish,
        db_list_publish_history,
        db_update_engagement,
        db_list_scheduled_posts,
        db_get_scheduled_post,
        db_create_scheduled_post,
        db_update_scheduled_post,
        db_mark_scheduled_post_published,
        db_get_due_scheduled_posts,
        db_delete_scheduled_post,
        db_create_video_task,
        db_get_video_task,
        db_record_short_publish,
        db_list_short_publish_for_task,
        db_list_short_publish_history,
    )
except ImportError:
    init_db = lambda: None
    is_db_enabled = lambda: False
    db_list_drafts = lambda: []
    db_get_draft = lambda _: None
    db_save_draft = lambda _id, _p: None
    db_update_draft_caption = lambda _id, _c: None
    db_update_draft_image_url = lambda _id, _u: None
    db_mark_draft_discarded = lambda _: False
    db_delete_draft = lambda _: False
    migrate_from_files = lambda: None
    db_list_schedules = lambda: []
    db_get_schedule = lambda _: None
    db_create_schedule = lambda *a, **k: None
    db_update_schedule = lambda *a, **k: None
    db_delete_schedule = lambda _: False
    db_record_publish = lambda *a, **k: None
    db_list_publish_history = lambda limit=100: []
    db_update_engagement = lambda *a, **k: None
    db_list_scheduled_posts = lambda *a, **k: []
    db_get_scheduled_post = lambda _: None
    db_create_scheduled_post = lambda *a, **k: None
    db_update_scheduled_post = lambda *a, **k: None
    db_mark_scheduled_post_published = lambda _: False
    db_get_due_scheduled_posts = lambda: []
    db_delete_scheduled_post = lambda _: False
    db_create_video_task = lambda *a, **k: {"id": "vid_nodb", "status": "pending"}
    db_get_video_task = lambda _: None
    db_record_short_publish = lambda *a, **k: None
    db_list_short_publish_for_task = lambda _: []
    db_list_short_publish_history = lambda limit=50: []

DRAFTS_DIR = SERVICE_DIR / "drafts"
DRAFTS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Social Content API")


_scheduler = None


def _run_scheduled_job(job_id: str) -> None:
    """Called by APScheduler when a scheduled job is due. Runs draft-only or publish."""
    try:
        job = db_get_schedule(job_id) if is_db_enabled() else None
        if not job or not job.get("enabled", 1):
            return
        job_type = (job.get("job_type") or "draft-only").strip().lower()
        platforms = job.get("platforms") or {}
        draft_only = job_type == "draft-only"
        product_id = (job.get("product_id") or "").strip() or None
        run_social_media_automation(
            draft_only=draft_only,
            product_id=product_id,
            publish_instagram=platforms.get("instagram", True),
            publish_x=platforms.get("x", True),
            publish_linkedin=platforms.get("linkedin", True),
        )
    except Exception:
        pass  # avoid breaking the scheduler thread


def _process_due_scheduled_posts() -> None:
    """Publish drafts that are scheduled for now or past. Runs every minute when DB enabled."""
    if not is_db_enabled():
        return
    try:
        init_db()
        for sp in db_get_due_scheduled_posts():
            plat = sp.get("platforms") or {}
            _publish_draft_impl(
                sp["draft_id"],
                plat.get("instagram", True),
                plat.get("x", True),
                plat.get("linkedin", True),
            )
            db_mark_scheduled_post_published(sp["id"])
    except Exception:
        pass


def _sync_scheduler() -> None:
    """Load scheduled jobs from DB and sync to APScheduler. Only when DB enabled."""
    global _scheduler
    if not is_db_enabled():
        return
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
        from apscheduler.triggers.interval import IntervalTrigger
    except ImportError:
        return
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
        _scheduler.start()
    _scheduler.remove_all_jobs()
    for job in db_list_schedules():
        if not job.get("enabled", 1):
            continue
        cron = (job.get("cron") or "").strip().split()
        if len(cron) != 5:
            continue
        minute, hour, day, month, dow = cron
        try:
            trigger = CronTrigger(minute=minute, hour=hour, day=day, month=month, day_of_week=dow)
            _scheduler.add_job(_run_scheduled_job, trigger, args=[job["id"]], id=job["id"], name=job.get("name") or job["id"])
        except Exception:
            continue
    try:
        _scheduler.add_job(_process_due_scheduled_posts, IntervalTrigger(minutes=1), id="_due_scheduled_posts", name="Due scheduled posts")
    except Exception:
        pass


@app.on_event("startup")
def startup():
    """Initialize DB and migrate from existing JSON/files if DB is empty. Start in-UI schedule runner."""
    migrate_from_files()
    _sync_scheduler()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GenerateBody(BaseModel):
    product_id: str | None = None
    use_references: bool = True  # include uploaded refs in generation when product_id set
    platform_hint: str | None = None  # "instagram" | "x" | "linkedin" for platform-specific caption
    with_picture: bool = False  # if True, generate product image (Vertex AI) and set draft image_url


class ProductUpdateBody(BaseModel):
    name: str | None = None
    description: str | None = None
    features: list[str] | str | None = None
    price: str | None = None
    image_url: str | None = None


class ProductCreateBody(BaseModel):
    id: str
    name: str
    description: str | None = None
    features: list[str] | str | None = None
    price: str | None = None
    image_url: str | None = None


class PublishBody(BaseModel):
    instagram: bool = True
    x: bool = True
    linkedin: bool = True


class DraftUpdateBody(BaseModel):
    caption: str | None = None
    image_url: str | None = None


class CreateDraftBody(BaseModel):
    """Create a draft with given caption (no AI generation). Used e.g. from Chat when pushing AI reply to a draft."""
    product_id: str
    caption: str
    image_url: str | None = None


class ChatAttachment(BaseModel):
    type: str  # "image" | "document"
    mime_type: str
    data_base64: str
    filename: str | None = None


class ChatBody(BaseModel):
    message: str
    history: list[dict] | None = None  # [{"role": "user"|"model", "content": "..."}]
    product_id: str | None = None  # RAG: inject this product + its reference docs into context
    attachments: list[ChatAttachment] | None = None  # docs (PDF, DOCX, TXT) and pictures for Gemini to use


class VideoGenerateBody(BaseModel):
    """Request body for POST /video/generate. Starts a long-running Veo 3.1 Shorts job."""
    product_id: str | None = None
    draft_id: str | None = None
    prompt: str
    reference_image_path: str | None = None  # path to product image for visual consistency


class VideoPublishBody(BaseModel):
    """Request body for POST /video/publish. Publish a ready Short to TikTok, Instagram Reels, YouTube."""
    task_id: str
    caption: str | None = None  # title/caption for the Short (default from task prompt or 'Short')
    instagram: bool = False  # publish to Instagram Reels
    tiktok: bool = False
    youtube: bool = False


class SettingsBody(BaseModel):
    """Optional keys; only provided fields are updated. Use frontend names: gemini_api_key, brand_voice, meta_page_access_token, etc."""
    gemini_api_key: str | None = None
    brand_voice: str | None = None
    meta_page_access_token: str | None = None
    instagram_account_id: str | None = None
    x_api_key: str | None = None
    x_api_secret: str | None = None
    x_bearer_token: str | None = None
    x_access_token: str | None = None
    x_access_token_secret: str | None = None
    linkedin_access_token: str | None = None
    linkedin_person_urn: str | None = None
    google_cloud_project: str | None = None
    vertex_ai_location: str | None = None
    vertex_image_model: str | None = None
    video_model: str | None = None
    video_storage_path: str | None = None
    tiktok_access_token: str | None = None
    youtube_client_id: str | None = None
    youtube_client_secret: str | None = None
    youtube_refresh_token: str | None = None
    public_video_base_url: str | None = None
    use_self_hosted_text_ai: str | None = None
    self_hosted_text_api_url: str | None = None
    self_hosted_text_model: str | None = None
    use_self_hosted_image_ai: str | None = None
    self_hosted_image_api_url: str | None = None


def _draft_path(draft_id: str) -> Path:
    """Path to draft file; id must be safe (no path traversal)."""
    if not draft_id or ".." in draft_id or "/" in draft_id or "\\" in draft_id:
        raise HTTPException(status_code=400, detail="Invalid draft id")
    if not all(c.isalnum() or c in "_-" for c in draft_id):
        raise HTTPException(status_code=400, detail="Invalid draft id")
    return DRAFTS_DIR / f"{draft_id}.json"


@app.get("/drafts")
def list_drafts():
    """List all drafts, newest first. From database when USE_SQLITE enabled, else from drafts/*.json."""
    if is_db_enabled():
        init_db()
        rows = db_list_drafts()
        out = []
        for r in rows:
            full_caption = (r.get("caption") or "")[:]
            cap = full_caption[:120]
            out.append({
                "id": r["id"],
                "product_id": r.get("product_id"),
                "product_name": r.get("product_name", ""),
                "caption_preview": cap + ("…" if len(full_caption) > 120 else ""),
                "caption_length": len(full_caption),
                "image_url": r.get("image_url") or "",
                "created": r.get("created_at") or 0,
            })
        return {"drafts": out}
    files = list(DRAFTS_DIR.glob("*.json"))
    out = []
    for f in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        draft_id = f.stem
        full_caption = data.get("caption") or ""
        caption = full_caption[:120]
        out.append({
            "id": draft_id,
            "product_id": data.get("product_id"),
            "product_name": data.get("product_name", ""),
            "caption_preview": caption + ("…" if len(full_caption) > 120 else ""),
            "caption_length": len(full_caption),
            "image_url": data.get("image_url") or "",
            "created": int(f.stat().st_mtime),
        })
    return {"drafts": out}


@app.get("/drafts/{draft_id}")
def get_draft(draft_id: str):
    """Get one draft by id. From database when USE_SQLITE enabled."""
    _draft_path(draft_id)  # validate id
    if is_db_enabled():
        init_db()
        data = db_get_draft(draft_id)
        if data:
            return {"id": draft_id, **data}
        raise HTTPException(status_code=404, detail="Draft not found")
    path = _draft_path(draft_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Draft not found")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"id": draft_id, **data}


def _aspect_ratio_for_platform(platform_hint: str) -> str:
    h = (platform_hint or "").lower()
    if "x" in h or "twitter" in h:
        return "16:9"
    return "1:1"


@app.post("/drafts/generate")
def generate_draft(body: GenerateBody):
    """Generate a new draft (optional product_id for manual selection). Uses uploaded references if use_references and product_id set. If with_picture=True, generates product image via Vertex AI and sets draft image_url."""
    mode = "manual" if body.product_id else "sequential"
    product = get_next_product(mode=mode, product_id=body.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="No product found")
    reference_text = ""
    if body.use_references and body.product_id:
        reference_text = get_reference_context(body.product_id)
    platform_hint = (body.platform_hint or "Instagram").strip() or "Instagram"
    try:
        caption = generate_social_post(product, platform_hint=platform_hint, reference_text=reference_text or None)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Content generation failed: {e}")
    slug = (product.get("id") or "post")[:20]
    draft_id = f"{slug}_{int(time.time())}"
    image_url = product.get("image_url") or ""

    if body.with_picture:
        try:
            product_name = product.get("name") or product.get("id") or "Product"
            description = (product.get("description") or "").strip() or "product"
            aspect_ratio = _aspect_ratio_for_platform(platform_hint)
            file_slug = "".join(c if c.isalnum() or c in "_-" else "_" for c in product_name)[:30]
            _, filename = _image_generate_impl(product_name, description, aspect_ratio, None, file_slug)
            image_url = f"/generated/{filename}"
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("Draft with_picture: image generation failed: %s", e)

    payload = {
        "product_id": product.get("id"),
        "product_name": product.get("name"),
        "caption": caption,
        "image_url": image_url,
    }
    if is_db_enabled():
        init_db()
        db_save_draft(draft_id, {**payload, "created_at": int(time.time())})
    else:
        path = DRAFTS_DIR / f"{draft_id}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"id": draft_id, "product_name": product.get("name")}


@app.post("/drafts/create")
def create_draft_from_caption(body: CreateDraftBody):
    """Create a draft with the given caption and product (no AI generation). Use e.g. when pushing Chat reply to a draft."""
    product_id = (body.product_id or "").strip()
    caption = (body.caption or "").strip()
    if not product_id:
        raise HTTPException(status_code=400, detail="product_id is required")
    if not caption:
        raise HTTPException(status_code=400, detail="caption is required")
    product = get_product_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    slug = (product.get("id") or "post")[:20]
    draft_id = f"{slug}_{int(time.time())}"
    image_url = (body.image_url or "").strip() or (product.get("image_url") or "")
    payload = {
        "product_id": product.get("id"),
        "product_name": product.get("name"),
        "caption": caption,
        "image_url": image_url,
        "created_at": int(time.time()),
    }
    if is_db_enabled():
        init_db()
        db_save_draft(draft_id, payload)
    else:
        path = DRAFTS_DIR / f"{draft_id}.json"
        path.write_text(json.dumps({k: v for k, v in payload.items() if k != "created_at"}, indent=2), encoding="utf-8")
    return {"id": draft_id, "product_name": product.get("name")}


@app.put("/drafts/{draft_id}")
def update_draft(draft_id: str, body: DraftUpdateBody):
    """Update draft caption and/or image_url. Persisted to database when USE_SQLITE enabled."""
    if body.caption is None and body.image_url is None:
        raise HTTPException(status_code=400, detail="Provide caption and/or image_url")
    _draft_path(draft_id)
    if is_db_enabled():
        init_db()
        draft = db_get_draft(draft_id)
        if draft is None:
            raise HTTPException(status_code=404, detail="Draft not found")
        if body.caption is not None:
            db_update_draft_caption(draft_id, body.caption)
        if body.image_url is not None:
            db_update_draft_image_url(draft_id, body.image_url)
        return {"id": draft_id, "caption": body.caption, "image_url": body.image_url}
    path = _draft_path(draft_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Draft not found")
    data = json.loads(path.read_text(encoding="utf-8"))
    if body.caption is not None:
        data["caption"] = body.caption
    if body.image_url is not None:
        data["image_url"] = body.image_url
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"id": draft_id, "caption": body.caption, "image_url": body.image_url}


@app.delete("/drafts/{draft_id}")
def delete_draft(draft_id: str):
    """Discard a draft. When USE_SQLITE enabled, marks as discarded (persisted); otherwise deletes file."""
    _draft_path(draft_id)
    if is_db_enabled():
        init_db()
        if db_mark_draft_discarded(draft_id):
            return {"id": draft_id, "deleted": True}
        raise HTTPException(status_code=404, detail="Draft not found")
    path = _draft_path(draft_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Draft not found")
    try:
        path.unlink()
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"id": draft_id, "deleted": True}


def _get_draft_data(draft_id: str) -> dict | None:
    """Load draft from DB or file. Returns None if not found."""
    _draft_path(draft_id)
    if is_db_enabled():
        init_db()
        data = db_get_draft(draft_id)
        if data:
            return data
    path = _draft_path(draft_id)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return None


def _publish_draft_impl(draft_id: str, instagram: bool, x: bool, linkedin: bool) -> list[dict]:
    """Publish draft to given platforms. Returns list of {platform, success, post_id, error}. Records to publish_history when DB enabled."""
    data = _get_draft_data(draft_id)
    if not data:
        return []
    caption = data.get("caption") or ""
    image_url = data.get("image_url") or ""
    product_name = (data.get("product_name") or "").strip()
    results = []
    if instagram:
        r = post_to_instagram(caption, image_url)
        results.append({"platform": "instagram", "success": r.success, "post_id": r.post_id, "error": r.error})
        if r.success and r.post_id and is_db_enabled():
            db_record_publish(draft_id, product_name, "instagram", r.post_id)
    if x:
        r = post_to_x(caption, image_url)
        results.append({"platform": "x", "success": r.success, "post_id": r.post_id, "error": r.error})
        if r.success and r.post_id and is_db_enabled():
            db_record_publish(draft_id, product_name, "x", r.post_id)
    if linkedin:
        r = post_to_linkedin(caption, image_url)
        results.append({"platform": "linkedin", "success": r.success, "post_id": r.post_id, "error": r.error})
        if r.success and r.post_id and is_db_enabled():
            db_record_publish(draft_id, product_name, "linkedin", r.post_id)
    return results


@app.post("/drafts/{draft_id}/publish")
def publish_draft(draft_id: str, body: PublishBody):
    """Publish draft to selected platforms. Reads draft from database when USE_SQLITE enabled."""
    data = _get_draft_data(draft_id)
    if not data:
        raise HTTPException(status_code=404, detail="Draft not found")
    results = _publish_draft_impl(draft_id, body.instagram, body.x, body.linkedin)
    return {"results": results}


def _check_product_id(product_id: str) -> None:
    if not product_id or ".." in product_id or "/" in product_id or not all(c.isalnum() or c in "_-" for c in product_id):
        raise HTTPException(status_code=400, detail="Invalid product id")


@app.get("/products")
def list_products():
    """List products from knowledge base."""
    products = load_products()
    return {"products": products}


@app.get("/products/export")
def export_products(format: str = "json"):
    """Export product catalog as JSON or CSV. ?format=json (default) or format=csv."""
    products = load_products()
    if (format or "").strip().lower() == "csv":
        import csv
        import io
        out = io.StringIO()
        if not products:
            out.write("id,name,description,features,price,image_url\n")
        else:
            writer = csv.DictWriter(out, fieldnames=["id", "name", "description", "features", "price", "image_url"], extrasaction="ignore")
            writer.writeheader()
            for p in products:
                row = dict(p)
                if "features" in row and isinstance(row["features"], list):
                    row["features"] = "|".join(str(x) for x in row["features"])
                writer.writerow(row)
        return StreamingResponse(
            iter([out.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=products.csv"},
        )
    return {"products": products}


@app.post("/products/import")
async def import_products(file: UploadFile = File(...)):
    """Import product catalog from JSON or CSV file. Replaces current catalog. Invalid rows are skipped."""
    import tempfile
    name = (file.filename or "").lower()
    if not name.endswith(".json") and not name.endswith(".csv"):
        raise HTTPException(status_code=400, detail="File must be .json or .csv")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 10MB)")
    try:
        with tempfile.NamedTemporaryFile(suffix=Path(name).suffix, delete=False) as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)
        try:
            if tmp_path.suffix.lower() == ".csv":
                raw = load_from_csv(tmp_path)
            else:
                raw = load_from_json(tmp_path)
            valid = []
            for p in raw:
                errs = validate_product(p)
                if not errs:
                    valid.append(p)
            save_products(valid, PRODUCTS_JSON)
            return {"ok": True, "imported": len(valid), "skipped": len(raw) - len(valid)}
        finally:
            tmp_path.unlink(missing_ok=True)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/products")
def create_product_route(body: ProductCreateBody):
    """Create a new product. Requires id and name."""
    _check_product_id(body.id)
    if not (body.name and body.name.strip()):
        raise HTTPException(status_code=400, detail="name is required")
    created = create_product_fn(
        product_id=body.id.strip(),
        name=body.name.strip(),
        description=(body.description or "").strip(),
        features=body.features,
        price=(body.price or "").strip(),
        image_url=(body.image_url or "").strip(),
    )
    if not created:
        raise HTTPException(status_code=400, detail="Product id already exists or validation failed")
    return created


@app.get("/products/{product_id}")
def get_product(product_id: str):
    """Get one product by id."""
    _check_product_id(product_id)
    product = get_product_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.put("/products/{product_id}")
def update_product_route(product_id: str, body: ProductUpdateBody):
    """Update product fields. Persists to products.json."""
    _check_product_id(product_id)
    data = body.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=400, detail="No fields to update")
    updated = persist_product(product_id, data)
    if not updated:
        raise HTTPException(status_code=404, detail="Product not found")
    return updated


@app.delete("/products/{product_id}")
def delete_product_route(product_id: str):
    """Delete a product from the catalog."""
    _check_product_id(product_id)
    if not delete_product_fn(product_id):
        raise HTTPException(status_code=404, detail="Product not found")
    return {"id": product_id, "deleted": True}


@app.get("/products/{product_id}/references")
def list_product_references(product_id: str):
    """List uploaded reference files for a product."""
    _check_product_id(product_id)
    return {"references": list_references(product_id)}


@app.post("/products/{product_id}/references")
async def upload_reference(product_id: str, file: UploadFile = File(...)):
    """Upload a reference file (image, PDF, doc, txt) for a product."""
    _check_product_id(product_id)
    from references import _safe_filename, ALLOWED_EXT, MAX_FILE_MB
    name = file.filename or "file"
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"File type not allowed. Use: {', '.join(ALLOWED_EXT)}")
    content = await file.read()
    if len(content) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large (max {MAX_FILE_MB}MB)")
    safe_name = _safe_filename(name)
    if not safe_name.endswith(ext):
        safe_name = safe_name + ext
    d = ref_dir(product_id)
    path = d / safe_name
    path.write_bytes(content)
    entry = add_reference(product_id, name, path, file.content_type or "")
    return {"ok": True, "file": entry}


@app.get("/products/{product_id}/references/{filename:path}")
def get_reference_file(product_id: str, filename: str):
    """Serve a stored reference file."""
    _check_product_id(product_id)
    path = get_reference_path(product_id, filename)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, filename=path.name)


@app.delete("/products/{product_id}/references/{filename:path}")
def delete_reference_route(product_id: str, filename: str):
    """Delete a reference file."""
    _check_product_id(product_id)
    if ref_delete(product_id, filename):
        return {"ok": True}
    raise HTTPException(status_code=404, detail="File not found")


def _build_product_context(product_id: str) -> str:
    """Build RAG context string for a product: catalog fields + extracted reference text."""
    product = get_product_by_id(product_id)
    if not product:
        return ""
    features = product.get("features") or []
    features_str = ", ".join(features) if isinstance(features, list) else str(features)
    block = (
        f"Product ID: {product.get('id', '')}\n"
        f"Name: {product.get('name', '')}\n"
        f"Description: {product.get('description', '')}\n"
        f"Features: {features_str}\n"
        f"Price: {product.get('price', '')}\n"
        f"Image URL: {product.get('image_url', '')}"
    )
    ref_text = get_reference_context(product_id)
    if ref_text.strip():
        block += f"\n\n--- Reference material (uploaded docs/PDFs) ---\n{ref_text.strip()}"
    return block


CHAT_ATTACHMENT_MAX_BYTES = 5 * 1024 * 1024  # 5MB per file
CHAT_ATTACHMENT_MAX_COUNT = 6
IMAGE_MIMES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
DOC_MIMES = {"application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain"}
DOC_EXT = {".pdf", ".docx", ".doc", ".txt"}


@app.post("/chat")
def chat(body: ChatBody):
    """Send a message to the AI (Gemini) and get a reply. Optional history; optional product_id for RAG; optional attachments (images + docs) for Gemini to use."""
    import base64
    from references import extract_text_from_bytes

    product_context = None
    if body.product_id:
        product_context = _build_product_context(body.product_id)

    image_parts = []
    document_texts = []
    attachments = body.attachments or []
    if len(attachments) > CHAT_ATTACHMENT_MAX_COUNT:
        raise HTTPException(status_code=400, detail=f"At most {CHAT_ATTACHMENT_MAX_COUNT} attachments allowed")
    for att in attachments:
        try:
            raw = base64.standard_b64decode(att.data_base64)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 in attachment")
        if len(raw) > CHAT_ATTACHMENT_MAX_BYTES:
            raise HTTPException(status_code=400, detail="Attachment too large (max 5MB each)")
        if att.type == "image" and (att.mime_type in IMAGE_MIMES or att.mime_type.startswith("image/")):
            image_parts.append({"mime_type": att.mime_type or "image/jpeg", "data": raw})
        elif att.type == "document" or (att.mime_type in DOC_MIMES or (att.filename and Path(att.filename).suffix.lower() in DOC_EXT)):
            name = att.filename or "document"
            text = extract_text_from_bytes(raw, name)
            if text:
                document_texts.append(f"[{name}]\n{text}")
        # else: skip unsupported type

    if not (body.message or "").strip() and not image_parts and not document_texts:
        raise HTTPException(status_code=400, detail="message or at least one attachment is required")

    try:
        reply = chat_with_ai(
            body.message,
            body.history,
            product_context=product_context,
            image_parts=image_parts or None,
            document_texts=document_texts or None,
        )
        return {"reply": reply}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Chat failed: {e}")


class ImageConceptBody(BaseModel):
    product_id: str | None = None
    # Or pass product inline for draft context
    product_name: str | None = None
    description: str | None = None
    features: list[str] | None = None
    price: str | None = None


class ImageGenerateBody(BaseModel):
    """Generate a product image via Vertex AI (Imagen). Requires GOOGLE_CLOUD_PROJECT and Vertex AI API."""
    product_id: str | None = None
    product_name: str | None = None
    description: str | None = None
    aspect_ratio: str = "1:1"  # 1:1 (Instagram), 16:9 (X), etc.
    concept: str | None = None  # Optional image concept from /image-concept


@app.post("/image-concept")
def image_concept(body: ImageConceptBody):
    """Generate an image concept / visual brief for a product. Uses uploaded references when product_id set."""
    if body.product_id:
        products = load_products()
        product = next((p for p in products if p.get("id") == body.product_id), None)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        reference_text = get_reference_context(body.product_id)
    else:
        product = {
            "id": "",
            "name": body.product_name or "Product",
            "description": body.description or "",
            "features": body.features or [],
            "price": body.price or "",
        }
        reference_text = None
    try:
        concept = generate_image_concept(product, reference_text=reference_text)
        return {"concept": concept}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Image concept failed: {e}")


def _image_generate_impl(product_name: str, description: str, aspect_ratio: str, concept: str | None, slug: str):
    """Use self-hosted image API or Vertex; return (output_path, filename)."""
    from pathlib import Path
    from settings_loader import get_setting

    gen_dir = Path(__file__).resolve().parent / "data" / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{slug}_{int(time.time())}.png"
    output_path = gen_dir / filename

    use_local = (get_setting("USE_SELF_HOSTED_IMAGE_AI") or "").strip().lower() in ("1", "true", "yes")
    if use_local:
        from local_image import generate_product_image_local
        generate_product_image_local(
            product_name=product_name,
            description=description,
            output_path=output_path,
            aspect_ratio=aspect_ratio,
            concept=concept,
        )
    else:
        from vertex_image import generate_product_image
        generate_product_image(
            product_name=product_name,
            description=description,
            output_path=output_path,
            aspect_ratio=aspect_ratio,
            concept=concept,
        )
    return output_path, filename


@app.post("/image-generate")
def image_generate(body: ImageGenerateBody):
    """Generate a product image using Vertex AI (Imagen) or self-hosted (Stable Diffusion). Saves to data/generated/; use the returned url as draft image_url."""
    if body.product_id:
        products = load_products()
        product = next((p for p in products if p.get("id") == body.product_id), None)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        product_name = product.get("name") or product.get("id") or "Product"
        description = (product.get("description") or "").strip() or "product"
    else:
        product_name = (body.product_name or "Product").strip() or "Product"
        description = (body.description or "").strip() or "product"
    aspect_ratio = (body.aspect_ratio or "1:1").strip() or "1:1"
    if aspect_ratio not in ("1:1", "16:9", "9:16", "4:3", "3:4"):
        aspect_ratio = "1:1"
    slug = "".join(c if c.isalnum() or c in "_-" else "_" for c in product_name)[:30]
    try:
        output_path, filename = _image_generate_impl(
            product_name, description, aspect_ratio, body.concept, slug
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Image generation failed: {e}")
    url_path = f"/generated/{filename}"
    return {"path": str(output_path), "url": url_path, "filename": filename}


@app.get("/generated/{filename}")
def serve_generated_image(filename: str):
    """Serve a generated image from data/generated/. Use the url from POST /image-generate (e.g. for draft image_url when API is same origin)."""
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    from pathlib import Path
    from fastapi.responses import FileResponse
    gen_dir = Path(__file__).resolve().parent / "data" / "generated"
    path = gen_dir / filename
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, media_type="image/png")


# --- Video (Veo 3.1 Shorts) — long-running; poll status ---

@app.post("/video/generate")
def video_generate(body: VideoGenerateBody):
    """Start a Veo 3.1 Shorts job (9:16, ~8s). Returns task_id; poll GET /video/status/{task_id} until ready."""
    if not body.prompt or not body.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is required")
    try:
        from vertex_video import run_video_task_background, generate_task_id
    except ImportError:
        raise HTTPException(status_code=503, detail="Video generation not available")
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Video tasks require database (USE_SQLITE)")
    task_id = generate_task_id()
    ref_path = (body.reference_image_path or "").strip() or None
    if ref_path and ".." in ref_path:
        ref_path = None
    db_create_video_task(
        task_id=task_id,
        prompt=body.prompt.strip(),
        product_id=(body.product_id or "").strip() or None,
        draft_id=(body.draft_id or "").strip() or None,
        reference_image_path=ref_path,
    )
    thread = threading.Thread(
        target=run_video_task_background,
        args=(task_id, body.prompt.strip()),
        kwargs={
            "product_id": (body.product_id or "").strip() or None,
            "draft_id": (body.draft_id or "").strip() or None,
            "reference_image_path": ref_path,
        },
        daemon=True,
    )
    thread.start()
    return {"task_id": task_id, "status": "pending", "message": "Poll GET /video/status/" + task_id}


@app.get("/video/status/{task_id}")
def video_status(task_id: str):
    """Poll this until status is ready or failed. When ready, use output_url to play or download."""
    if not task_id or ".." in task_id or "/" in task_id:
        raise HTTPException(status_code=400, detail="Invalid task_id")
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Database required")
    task = db_get_video_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    status = task.get("status", "pending")
    out = {"task_id": task_id, "status": status}
    if task.get("error_message"):
        out["error_message"] = task["error_message"]
    if status == "ready" and task.get("output_filename"):
        out["output_url"] = f"/videos/{task['output_filename']}"
        out["output_filename"] = task["output_filename"]
    return out


@app.get("/videos/{filename}")
def serve_generated_video(filename: str):
    """Serve a generated video from VIDEO_STORAGE_PATH (e.g. data/videos)."""
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    try:
        from vertex_video import _get_storage_dir
    except ImportError:
        raise HTTPException(status_code=503, detail="Video storage not available")
    storage = _get_storage_dir()
    path = storage / filename
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, media_type="video/mp4")


@app.post("/video/publish")
def video_publish(body: VideoPublishBody):
    """Publish a ready Short (video task) to TikTok, Instagram Reels, and/or YouTube. Task must have status 'ready'."""
    if not body.task_id or ".." in body.task_id or "/" in body.task_id:
        raise HTTPException(status_code=400, detail="Invalid task_id")
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Database required for video publish")
    task = db_get_video_task(body.task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("status") != "ready":
        raise HTTPException(status_code=400, detail=f"Task not ready (status: {task.get('status')}). Poll GET /video/status until ready.")
    output_filename = task.get("output_filename")
    if not output_filename:
        raise HTTPException(status_code=400, detail="Task has no output filename")

    try:
        from vertex_video import _get_storage_dir
    except ImportError:
        raise HTTPException(status_code=503, detail="Video storage not available")
    from settings_loader import get_setting

    storage = _get_storage_dir()
    video_path = storage / output_filename
    if not video_path.exists() or not video_path.is_file():
        raise HTTPException(status_code=404, detail="Video file not found")

    base_url = (get_setting("PUBLIC_VIDEO_BASE_URL") or "").rstrip("/")
    video_url = f"{base_url}/videos/{output_filename}" if base_url else None
    caption = (body.caption or task.get("prompt") or "Short").strip()[:500]

    results = []
    if body.instagram:
        if not video_url:
            results.append({"platform": "instagram_reels", "success": False, "error": "PUBLIC_VIDEO_BASE_URL required for Reels (Meta must fetch video by URL)"})
        else:
            r = post_reel_to_instagram(caption, video_url)
            results.append({"platform": r.platform, "success": r.success, "post_id": r.post_id, "error": r.error})
            if r.success and is_db_enabled():
                db_record_short_publish(body.task_id, "instagram_reels", r.post_id or "")
    if body.tiktok:
        if not video_url:
            results.append({"platform": "tiktok", "success": False, "error": "PUBLIC_VIDEO_BASE_URL required for TikTok (PULL_FROM_URL)"})
        else:
            r = post_short_to_tiktok(caption, video_url)
            results.append({"platform": r.platform, "success": r.success, "post_id": r.post_id, "error": r.error})
            if r.success and is_db_enabled():
                db_record_short_publish(body.task_id, "tiktok", r.post_id or "")
    if body.youtube:
        r = post_short_to_youtube(title=caption, description=task.get("prompt") or "", video_path=video_path)
        results.append({"platform": r.platform, "success": r.success, "post_id": r.post_id, "error": r.error})
        if r.success and is_db_enabled():
            db_record_short_publish(body.task_id, "youtube_shorts", r.post_id or "")

    return {"task_id": body.task_id, "results": results}


@app.get("/video/publish-history")
def video_publish_history(task_id: str | None = None, limit: int = 50):
    """List Short publish history. If task_id given, return only that task's publishes."""
    if not is_db_enabled():
        return {"items": []}
    if task_id:
        items = db_list_short_publish_for_task(task_id)
    else:
        items = db_list_short_publish_history(limit=limit)
    return {"items": items}


@app.get("/run/draft")
def run_draft_get():
    """Run draft is only available via POST. Use the dashboard 'Run draft job now' button or: curl -X POST http://127.0.0.1:5000/run/draft"""
    raise HTTPException(status_code=405, detail="Use POST to run. Example: curl -X POST http://127.0.0.1:5000/run/draft")


@app.post("/run/draft")
def trigger_run_draft():
    """Run automation once in draft-only mode (sequential product → generate → save draft). Same as CLI: run.py --draft-only."""
    result = run_social_media_automation(draft_only=True)
    if not result.get("success"):
        raise HTTPException(status_code=502, detail=result.get("error", "Run failed"))
    return result


@app.get("/run/publish")
def run_publish_get():
    """Run publish is only available via POST with JSON body {instagram, x, linkedin}."""
    raise HTTPException(status_code=405, detail="Use POST with JSON body. Example: curl -X POST -H 'Content-Type: application/json' -d '{\"instagram\":true,\"x\":true,\"linkedin\":true}' http://127.0.0.1:5000/run/publish")


@app.post("/run/publish")
def trigger_run_publish(body: PublishBody | None = None):
    """Run automation once: sequential product → generate → publish to selected platforms. Same as CLI: run.py (with platform flags)."""
    b = body if body is not None else PublishBody()
    result = run_social_media_automation(
        draft_only=False,
        publish_instagram=b.instagram,
        publish_x=b.x,
        publish_linkedin=b.linkedin,
    )
    if not result.get("success"):
        raise HTTPException(status_code=502, detail=result.get("error", "Run failed"))
    return result


@app.get("/settings")
def get_settings():
    """Return connection status and safe settings (no secrets)."""
    return get_connection_status()


@app.put("/settings")
def put_settings(body: SettingsBody):
    """Update settings (API keys, tokens). Stored in data/settings.json."""
    try:
        updates = body.model_dump(exclude_none=True)
        if not updates:
            raise HTTPException(status_code=400, detail="No settings to update")
        save_settings(updates)
        return get_connection_status()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to save settings. Check that the key is valid and try again.",
        ) from e


@app.post("/settings/refresh-token")
def refresh_token(platform: str):
    """
    Refresh platform access token (meta or linkedin).
    Meta: exchange for long-lived and update Page token (needs META_APP_ID, META_APP_SECRET).
    LinkedIn: exchange refresh_token for new access_token (needs LINKEDIN_REFRESH_TOKEN, LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET).
    X: not supported (OAuth 1.0a tokens do not expire); see docs/TOKEN_REFRESH.md.
    """
    try:
        from token_refresh import refresh_platform_token
    except ImportError:
        raise HTTPException(status_code=501, detail="Token refresh not available")
    p = (platform or "").strip().lower()
    if p not in ("meta", "linkedin"):
        raise HTTPException(status_code=400, detail="platform must be 'meta' or 'linkedin'")
    result = refresh_platform_token(p)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Refresh failed"))
    return result


class PlatformPromptsBody(BaseModel):
    tone: str | None = None
    constraints: str | None = None
    length: str | None = None


class PromptsBody(BaseModel):
    general_rules: str | None = None
    instagram: PlatformPromptsBody | dict | None = None
    x: PlatformPromptsBody | dict | None = None
    linkedin: PlatformPromptsBody | dict | None = None
    product_prompts: dict | None = None  # { product_id: { "instagram": {tone, constraints, length}, "x": {...}, "linkedin": {...} } }


@app.get("/prompts")
def get_prompts():
    """Return current prompt templates (caption rules, platform tone/constraints/length)."""
    return load_prompts()


@app.put("/prompts")
def put_prompts(body: PromptsBody):
    """Update prompt templates. Stored in data/prompts.json."""
    data = body.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=400, detail="No prompts to update")
    # Normalize platform blocks to dicts
    for key in ("instagram", "x", "linkedin"):
        if key in data and data[key] is not None:
            if hasattr(data[key], "model_dump"):
                data[key] = data[key].model_dump(exclude_none=True)
    save_prompts(data)
    return load_prompts()


class PromptLibrarySaveBody(BaseModel):
    name: str


@app.get("/prompts/library")
def get_prompt_library():
    """List saved prompt sets (id, name, created_at)."""
    return {"items": list_prompt_library()}


@app.post("/prompts/library")
def post_prompt_library(body: PromptLibrarySaveBody):
    """Save current prompts to the library with the given name. Returns the new item."""
    name = (body.name or "").strip() or "Unnamed"
    item = save_to_prompt_library(name)
    return item


@app.post("/prompts/library/{item_id}/load")
def load_prompt_library_item(item_id: str):
    """Load a library item into active prompts. Returns updated prompts."""
    if not load_from_prompt_library(item_id):
        raise HTTPException(status_code=404, detail="Library item not found")
    return load_prompts()


@app.delete("/prompts/library/{item_id}")
def delete_prompt_library_item(item_id: str):
    """Remove a saved prompt set from the library."""
    if not delete_from_prompt_library(item_id):
        raise HTTPException(status_code=404, detail="Library item not found")
    return {"id": item_id, "deleted": True}


# --- In-UI schedule builder (persisted in DB, runner in-process) ---

class ScheduleCreateBody(BaseModel):
    name: str
    job_type: str  # "draft-only" | "publish"
    cron: str  # 5-part: minute hour day month day_of_week (e.g. "0 9 * * *" = 9am daily)
    platforms: dict | None = None  # {"instagram": true, "x": true, "linkedin": true} for publish
    product_id: str | None = None  # optional: use this product when job runs; empty = sequential


class ScheduleUpdateBody(BaseModel):
    name: str | None = None
    job_type: str | None = None
    cron: str | None = None
    platforms: dict | None = None
    enabled: bool | None = None
    product_id: str | None = None


class ScheduledPostCreateBody(BaseModel):
    draft_id: str
    scheduled_at: str | int  # ISO 8601 "2025-03-20T09:00:00" or Unix timestamp
    platforms: dict | None = None  # {"instagram": true, "x": true, "linkedin": true}


class ScheduledPostUpdateBody(BaseModel):
    scheduled_at: str | int | None = None
    platforms: dict | None = None


def _parse_scheduled_at(v: str | int) -> int:
    """Convert ISO 8601 or Unix to Unix timestamp."""
    if isinstance(v, int):
        return v
    s = (v or "").strip()
    if not s:
        raise ValueError("scheduled_at required")
    from datetime import datetime
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return int(dt.timestamp())
    except Exception:
        pass
    try:
        return int(float(s))
    except Exception:
        raise ValueError("scheduled_at must be ISO 8601 (e.g. 2025-03-20T09:00:00) or Unix timestamp")


@app.get("/schedules")
def list_schedules():
    """List all scheduled jobs (in-UI schedule builder). Requires SQLite."""
    if not is_db_enabled():
        return {"schedules": []}
    return {"schedules": db_list_schedules()}


@app.get("/schedules/upcoming")
def schedules_upcoming(days: int = 42, month: str | None = None):
    """Return calendar events: when each scheduled job will run. Query: days=N (default 42) or month=YYYY-MM. For calendar view."""
    if not is_db_enabled():
        return {"events": []}
    from datetime import datetime, timedelta
    try:
        from croniter import croniter
    except ImportError:
        return {"events": []}
    now = datetime.now()
    if month:
        parts = month.strip().split("-")
        if len(parts) == 2:
            y, m = int(parts[0]), int(parts[1])
            start = datetime(y, m, 1)
            if m == 12:
                end = datetime(y + 1, 1, 1) - timedelta(seconds=1)
            else:
                end = datetime(y, m + 1, 1) - timedelta(seconds=1)
        else:
            start, end = now, now + timedelta(days=days)
    else:
        start = now
        end = now + timedelta(days=max(1, min(365, days)))
    events = []
    for job in db_list_schedules():
        if not job.get("enabled", 1):
            continue
        cron_str = (job.get("cron") or "").strip()
        if len(cron_str.split()) != 5:
            continue
        try:
            it = croniter(cron_str, start)
            for _ in range(200):
                dt = it.get_next(datetime)
                if dt > end:
                    break
                events.append({
                    "date": dt.strftime("%Y-%m-%d"),
                    "time": dt.strftime("%H:%M"),
                    "job_id": job.get("id"),
                    "job_name": job.get("name") or job.get("id"),
                    "job_type": job.get("job_type") or "draft-only",
                    "type": "schedule",
                })
        except Exception:
            continue
    start_ts = int(start.timestamp())
    end_ts = int(end.timestamp())
    for sp in db_list_scheduled_posts(future_only=False, status="pending"):
        ts = sp.get("scheduled_at") or 0
        if not (start_ts <= ts <= end_ts):
            continue
        try:
            dt = datetime.fromtimestamp(ts)
            events.append({
                "date": dt.strftime("%Y-%m-%d"),
                "time": dt.strftime("%H:%M"),
                "scheduled_post_id": sp.get("id"),
                "draft_id": sp.get("draft_id"),
                "job_name": "Post: " + (sp.get("draft_id") or ""),
                "job_type": "scheduled_post",
                "type": "scheduled_post",
            })
        except Exception:
            continue
    events.sort(key=lambda e: (e["date"], e["time"]))
    return {"events": events}


@app.get("/schedules/{job_id}")
def get_schedule(job_id: str):
    """Get one scheduled job by id."""
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Schedules require database (USE_SQLITE=1)")
    job = db_get_schedule(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return job


@app.post("/schedules")
def create_schedule(body: ScheduleCreateBody):
    """Create a scheduled job. Cron: 5 parts (minute hour day month day_of_week). Syncs in-process runner."""
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Schedules require database (USE_SQLITE=1)")
    job_type = (body.job_type or "draft-only").strip().lower()
    if job_type not in ("draft-only", "publish"):
        raise HTTPException(status_code=400, detail="job_type must be draft-only or publish")
    parts = (body.cron or "").strip().split()
    if len(parts) != 5:
        raise HTTPException(status_code=400, detail="cron must have 5 parts: minute hour day month day_of_week (e.g. 0 9 * * *)")
    try:
        product_id = (body.product_id or "").strip() or None
        job = db_create_schedule(
            name=(body.name or "Unnamed").strip() or "Unnamed",
            job_type=job_type,
            cron=body.cron.strip(),
            platforms=body.platforms,
            product_id=product_id,
        )
        _sync_scheduler()
        return job
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/schedules/{job_id}")
def update_schedule(job_id: str, body: ScheduleUpdateBody):
    """Update a scheduled job. Syncs in-process runner."""
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Schedules require database (USE_SQLITE=1)")
    job = db_get_schedule(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Schedule not found")
    updates = body.model_dump(exclude_none=True)
    if not updates:
        return job
    if "job_type" in updates:
        t = (updates["job_type"] or "").strip().lower()
        if t not in ("draft-only", "publish"):
            raise HTTPException(status_code=400, detail="job_type must be draft-only or publish")
    if "cron" in updates:
        parts = (updates["cron"] or "").strip().split()
        if len(parts) != 5:
            raise HTTPException(status_code=400, detail="cron must have 5 parts")
    if "enabled" in updates:
        updates["enabled"] = 1 if updates["enabled"] else 0
    updated = db_update_schedule(
        job_id,
        name=updates.get("name"),
        job_type=updates.get("job_type"),
        cron=updates.get("cron"),
        platforms=updates.get("platforms"),
        enabled=updates.get("enabled"),
        product_id=updates.get("product_id"),
    )
    _sync_scheduler()
    return updated or job


@app.delete("/schedules/{job_id}")
def delete_schedule(job_id: str):
    """Delete a scheduled job. Syncs in-process runner."""
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Schedules require database (USE_SQLITE=1)")
    if not db_delete_schedule(job_id):
        raise HTTPException(status_code=404, detail="Schedule not found")
    _sync_scheduler()
    return {"id": job_id, "deleted": True}


# --- Scheduled posts (one-off: publish this draft at this time) ---

@app.get("/scheduled-posts")
def list_scheduled_posts(status: str | None = "pending"):
    """List scheduled posts. ?status=pending|published|all (default pending)."""
    if not is_db_enabled():
        return {"scheduled_posts": []}
    status_filter = None if (status and status.lower() == "all") else (status or "pending")
    posts = db_list_scheduled_posts(future_only=False, status=status_filter)
    return {"scheduled_posts": posts}


@app.get("/scheduled-posts/upcoming")
def scheduled_posts_upcoming(month: str | None = None):
    """Scheduled posts in a month. ?month=YYYY-MM. For calendar."""
    if not is_db_enabled():
        return {"scheduled_posts": []}
    from datetime import datetime
    if month and len(month.strip().split("-")) == 2:
        y, m = map(int, month.strip().split("-"))
        start = datetime(y, m, 1)
        end_ts = int((datetime(y + (m == 12), (m % 12) + 1, 1) - datetime.resolution).timestamp())
        start_ts = int(start.timestamp())
    else:
        return {"scheduled_posts": []}
    out = [sp for sp in db_list_scheduled_posts(future_only=False, status="pending") if start_ts <= (sp.get("scheduled_at") or 0) <= end_ts]
    return {"scheduled_posts": out}


@app.get("/scheduled-posts/{post_id}")
def get_scheduled_post(post_id: str):
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Scheduled posts require database")
    sp = db_get_scheduled_post(post_id)
    if not sp:
        raise HTTPException(status_code=404, detail="Scheduled post not found")
    return sp


@app.post("/scheduled-posts")
def create_scheduled_post(body: ScheduledPostCreateBody):
    """Schedule a draft to be published at a specific date/time. API runs every minute and publishes due posts."""
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Scheduled posts require database (USE_SQLITE=1)")
    if not _get_draft_data(body.draft_id):
        raise HTTPException(status_code=404, detail="Draft not found")
    try:
        ts = _parse_scheduled_at(body.scheduled_at)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    import time
    if ts <= int(time.time()):
        raise HTTPException(status_code=400, detail="scheduled_at must be in the future")
    platforms = body.platforms or {"instagram": True, "x": True, "linkedin": True}
    sp = db_create_scheduled_post(body.draft_id, ts, platforms)
    return sp


@app.put("/scheduled-posts/{post_id}")
def update_scheduled_post(post_id: str, body: ScheduledPostUpdateBody):
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Scheduled posts require database")
    sp = db_get_scheduled_post(post_id)
    if not sp:
        raise HTTPException(status_code=404, detail="Scheduled post not found")
    if sp.get("status") != "pending":
        raise HTTPException(status_code=400, detail="Cannot update a post that is already published or cancelled")
    updates = body.model_dump(exclude_none=True)
    if not updates:
        return sp
    scheduled_at = sp.get("scheduled_at")
    if "scheduled_at" in updates:
        try:
            scheduled_at = _parse_scheduled_at(updates["scheduled_at"])
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    platforms = updates.get("platforms") or sp.get("platforms")
    updated = db_update_scheduled_post(post_id, scheduled_at=scheduled_at, platforms=platforms)
    return updated or sp


@app.delete("/scheduled-posts/{post_id}")
def delete_scheduled_post(post_id: str):
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Scheduled posts require database")
    if not db_delete_scheduled_post(post_id):
        raise HTTPException(status_code=404, detail="Scheduled post not found")
    return {"id": post_id, "deleted": True}


# --- Analytics (publish history + engagement) ---

try:
    from analytics import fetch_engagement
except ImportError:
    fetch_engagement = lambda _p, _pid: {"likes": None, "comments": None, "shares": None}


class AnalyticsRefreshBody(BaseModel):
    id: str | None = None  # record id to refresh; omit to refresh all


@app.get("/analytics")
def get_analytics(limit: int = 100):
    """List publish history with engagement (likes, comments, shares). Requires SQLite."""
    if not is_db_enabled():
        return {"posts": []}
    posts = db_list_publish_history(limit=limit)
    return {"posts": posts}


@app.post("/analytics/refresh")
def refresh_analytics(body: AnalyticsRefreshBody | None = None):
    """Fetch latest engagement from platform APIs and update stored counts. Optional body: { \"id\": \"record_id\" } to refresh one record."""
    if not is_db_enabled():
        raise HTTPException(status_code=503, detail="Analytics require database (USE_SQLITE=1)")
    posts = db_list_publish_history(limit=500)
    if body and body.id:
        posts = [p for p in posts if p.get("id") == body.id]
        if not posts:
            raise HTTPException(status_code=404, detail="Record not found")
    updated = 0
    for p in posts:
        rec_id = p.get("id")
        platform = p.get("platform")
        post_id = p.get("post_id")
        if not rec_id or not platform or not post_id:
            continue
        try:
            eng = fetch_engagement(platform, post_id)
            db_update_engagement(
                rec_id,
                likes=eng.get("likes"),
                comments=eng.get("comments"),
                shares=eng.get("shares"),
            )
            updated += 1
        except Exception:
            continue
    return {"updated": updated, "message": f"Refreshed {updated} post(s)"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
