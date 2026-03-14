"""
Load and save prompt templates for caption generation.
When USE_SQLITE is enabled, stored in the SQLite database; otherwise in data/prompts.json.
Falls back to defaults if empty.
Prompt library: named saved sets in data/prompt_library.json (same file with/without SQLite).
"""
import json
import time
import uuid
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
PROMPTS_FILE = SERVICE_DIR / "data" / "prompts.json"
PROMPT_LIBRARY_FILE = SERVICE_DIR / "data" / "prompt_library.json"

try:
    from database import is_db_enabled, db_load_prompts_raw, db_save_prompts_raw
except ImportError:
    is_db_enabled = lambda: False
    db_load_prompts_raw = lambda: {}
    db_save_prompts_raw = lambda _: None

# Defaults aligned with platform best practices (Instagram/X/LinkedIn 2024–2025).
# Sources: platform limits, engagement research, and content guidelines.
DEFAULT_PROMPTS = {
    "general_rules": "Include a catchy hook, highlight key benefits, add a clear CTA (e.g. link in bio, shop now), and use relevant hashtags where appropriate.",
    "instagram": {
        "tone": "Conversational, authentic, visually engaging; write as if speaking directly to your audience. Match the mood of your content and audience.",
        "constraints": "Lead with a strong hook in the first 125 characters (only these show before 'more'). Use 5–15 relevant hashtags at the end (max 30). End with a clear CTA (e.g. link in bio, shop now, comment, save).",
        "length": "2–4 short paragraphs. First 125 characters must hook; then body and CTA. Can be longer for carousel; keep paragraphs short for readability. Caption limit 2,200 characters.",
    },
    "x": {
        "tone": "Punchy, conversational, authentic; avoid corporate speak. Every word counts. Lead with a killer hook that creates curiosity.",
        "constraints": "Strict 280-character limit. One clear idea and one clear CTA. Optional single hashtag. Structure for scannability; invite replies or engagement.",
        "length": "One or two short sentences; must fit in 280 characters. Front-load the hook; no filler.",
    },
    "linkedin": {
        "tone": "Professional yet authentic; demonstrate expertise and value. Focus on genuine connection and insight, not self-promotion. B2B-friendly.",
        "constraints": "First 3 lines (under ~140 characters) must hook before 'see more'. Use 3–5 strategic hashtags (quality over quantity). Clear CTA. Short paragraphs (1–2 sentences, 8–15 words); use line breaks for readability.",
        "length": "2–3 short paragraphs; 700–1,300 characters for strong engagement. Hook in first line; then value and CTA. Max 3,000 characters.",
    },
    "product_prompts": {},  # { product_id: { "instagram": {tone, constraints, length}, "x": {...}, "linkedin": {...} } }
}


def _load_raw() -> dict:
    if is_db_enabled():
        return db_load_prompts_raw()
    if not PROMPTS_FILE.exists():
        return {}
    try:
        return json.loads(PROMPTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_prompts() -> dict:
    """Return full prompts config (platform blocks + general_rules + product_prompts). Merged with defaults."""
    raw = _load_raw()
    out = dict(DEFAULT_PROMPTS)
    for key in ("general_rules", "instagram", "x", "linkedin"):
        if key in raw and raw[key] is not None:
            if isinstance(out.get(key), dict) and isinstance(raw[key], dict):
                out[key] = {**out[key], **raw[key]}
            else:
                out[key] = raw[key]
    if "product_prompts" in raw and isinstance(raw["product_prompts"], dict):
        out["product_prompts"] = dict(raw["product_prompts"])
    return out


def get_platform_prompts(platform: str) -> dict:
    """Return tone, constraints, length for a platform (instagram, x, linkedin)."""
    prompts = load_prompts()
    key = _platform_key(platform)
    return dict(prompts.get(key, DEFAULT_PROMPTS["instagram"]))


def _platform_key(platform: str) -> str:
    k = (platform or "instagram").lower()
    if k not in ("instagram", "x", "linkedin"):
        return "instagram"
    return k


def get_platform_prompts_for_product(platform: str, product_id: str | None) -> dict:
    """Return tone, constraints, length for this platform, merged with per-product overrides when product_id is set."""
    base = get_platform_prompts(platform)
    if not product_id or not product_id.strip():
        return base
    prompts = load_prompts()
    product_prompts = prompts.get("product_prompts") or {}
    overrides = (product_prompts.get(product_id) or {}).get(_platform_key(platform))
    if not overrides or not isinstance(overrides, dict):
        return base
    return {**base, **{k: v for k, v in overrides.items() if v is not None and str(v).strip()}}


def get_brand_voice_for_product(product_id: str | None) -> str | None:
    """Return per-product brand voice if set; otherwise None (caller should fall back to global Settings)."""
    if not product_id or not product_id.strip():
        return None
    prompts = load_prompts()
    product_prompts = prompts.get("product_prompts") or {}
    raw = (product_prompts.get(product_id) or {}).get("brand_voice")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    return str(raw).strip()


def get_general_rules() -> str:
    """Return general caption rules (hook, benefits, CTA, hashtags) or empty."""
    prompts = load_prompts()
    return (prompts.get("general_rules") or "").strip()


def save_prompts(data: dict) -> None:
    """Save prompt templates to database or data/prompts.json. Only provided keys are updated."""
    raw = _load_raw()
    for key in ("general_rules", "instagram", "x", "linkedin", "product_prompts"):
        if key in data:
            raw[key] = data[key]
    _write_raw(raw)


def _write_raw(raw: dict) -> None:
    """Overwrite active prompts with raw dict (used by save_prompts and load_from_prompt_library)."""
    if is_db_enabled():
        db_save_prompts_raw(raw)
        return
    PROMPTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROMPTS_FILE.write_text(json.dumps(raw, indent=2), encoding="utf-8")


# --- Prompt library (named saved sets) ---

def _load_library() -> dict:
    """Load prompt_library.json: { items: [ { id, name, created_at, prompts }, ... ] }."""
    if not PROMPT_LIBRARY_FILE.exists():
        return {"items": []}
    try:
        data = json.loads(PROMPT_LIBRARY_FILE.read_text(encoding="utf-8"))
        return {"items": data.get("items") or []}
    except (OSError, ValueError):
        return {"items": []}


def _save_library(data: dict) -> None:
    PROMPT_LIBRARY_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROMPT_LIBRARY_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def list_prompt_library() -> list[dict]:
    """Return list of { id, name, created_at } for the prompt library."""
    lib = _load_library()
    return [{"id": i.get("id"), "name": i.get("name") or "Unnamed", "created_at": i.get("created_at")} for i in lib["items"]]


def save_to_prompt_library(name: str) -> dict:
    """Save current active prompts to the library with the given name. Returns { id, name, created_at }."""
    name = (name or "Unnamed").strip() or "Unnamed"
    raw = _load_raw()
    lib = _load_library()
    item = {"id": str(uuid.uuid4()), "name": name, "created_at": int(time.time()), "prompts": raw}
    lib["items"].append(item)
    _save_library(lib)
    return {"id": item["id"], "name": item["name"], "created_at": item["created_at"]}


def load_from_prompt_library(item_id: str) -> bool:
    """Load a library item into active prompts. Returns True if found and loaded."""
    lib = _load_library()
    for item in lib["items"]:
        if item.get("id") == item_id:
            prompts = item.get("prompts")
            if isinstance(prompts, dict):
                _write_raw(prompts)
                return True
            return False
    return False


def delete_from_prompt_library(item_id: str) -> bool:
    """Remove an item from the prompt library. Returns True if removed."""
    lib = _load_library()
    new_items = [i for i in lib["items"] if i.get("id") != item_id]
    if len(new_items) == len(lib["items"]):
        return False
    lib["items"] = new_items
    _save_library(lib)
    return True
