"""
Load and save prompt templates for caption generation.
When USE_SQLITE is enabled, stored in the SQLite database; otherwise in data/prompts.json.
Falls back to defaults if empty.
"""
import json
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
PROMPTS_FILE = SERVICE_DIR / "data" / "prompts.json"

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
    if is_db_enabled():
        db_save_prompts_raw(raw)
        return
    PROMPTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROMPTS_FILE.write_text(json.dumps(raw, indent=2), encoding="utf-8")
