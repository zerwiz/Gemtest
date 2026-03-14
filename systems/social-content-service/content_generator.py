"""
Content generator using Google Gemini or optional self-hosted (Ollama).
- generate_social_post: platform-specific captions (Instagram, X, LinkedIn).
- chat_with_ai: multi-turn chat.
- generate_image_concept: text prompt for product image (for designers or image AI).
Set USE_SELF_HOSTED_TEXT_AI=1 and SELF_HOSTED_TEXT_API_URL (e.g. http://localhost:11434) to use Ollama.
"""
import os

import requests

from settings_loader import get_setting
from prompts_loader import get_platform_prompts_for_product, get_general_rules, get_brand_voice_for_product

# Prefer new SDK; fallback to deprecated one
_USE_NEW_SDK = False
_new_genai_module = None
try:
    from google import genai as _genai_new
    _new_genai_module = _genai_new
    _USE_NEW_SDK = True
except ImportError:
    pass
if not _USE_NEW_SDK:
    import google.generativeai as _genai_old  # noqa: F401


def _new_client():
    key = get_setting("GOOGLE_API_KEY")
    if not _new_genai_module or not key:
        return None
    return _new_genai_module.Client(api_key=key)

# Default model names
MODEL_NEW = "gemini-2.0-flash"
MODEL_OLD = "gemini-pro"

# Fallback platform prompts (main defaults live in prompts_loader.DEFAULT_PROMPTS).
PLATFORM_PROMPTS = {
    "instagram": {
        "tone": "Conversational, authentic, visually engaging; match content and audience mood.",
        "constraints": "Hook in first 125 characters. 5–15 hashtags at end. Clear CTA (link in bio, shop now).",
        "length": "2–4 short paragraphs; hook first. Caption limit 2,200 characters.",
    },
    "x": {
        "tone": "Punchy, conversational; every word counts. Lead with a strong hook.",
        "constraints": "280 characters max. One clear CTA. Optional single hashtag.",
        "length": "One or two short sentences; must fit in 280 characters.",
    },
    "linkedin": {
        "tone": "Professional yet authentic; expertise and value; B2B-friendly.",
        "constraints": "First 3 lines hook before 'see more'. 3–5 hashtags. Short paragraphs, line breaks.",
        "length": "2–3 short paragraphs; 700–1,300 characters. Hook first line.",
    },
}


def _product_context(product_details: dict) -> str:
    features = product_details.get("features") or []
    features_str = ", ".join(features) if isinstance(features, list) else str(features)
    return (
        f"Product Name: {product_details.get('name', '')}\n"
        f"Description: {product_details.get('description', '')}\n"
        f"Key Features: {features_str}\n"
        f"Price: {product_details.get('price', '')}"
    )


def _generate_new_sdk(prompt: str) -> str:
    if not get_setting("GOOGLE_API_KEY"):
        raise ValueError("GOOGLE_API_KEY is not set")
    client = _new_client()
    if not client:
        raise ValueError("GOOGLE_API_KEY is not set")
    response = client.models.generate_content(model=MODEL_NEW, contents=prompt)
    if hasattr(response, "text") and response.text:
        return response.text.strip()
    return ""


def _generate_old_sdk(prompt: str) -> str:
    import google.generativeai as genai
    key = get_setting("GOOGLE_API_KEY")
    if not key:
        raise ValueError("GOOGLE_API_KEY is not set")
    genai.configure(api_key=key)
    model = genai.GenerativeModel(MODEL_OLD)
    response = model.generate_content(prompt)
    return response.text.strip() if response.text else ""


def _use_self_hosted_text() -> bool:
    v = (get_setting("USE_SELF_HOSTED_TEXT_AI") or "").strip().lower()
    return v in ("1", "true", "yes")


def _generate_ollama(prompt: str) -> str:
    base = (get_setting("SELF_HOSTED_TEXT_API_URL") or "http://localhost:11434").strip().rstrip("/")
    model = (get_setting("SELF_HOSTED_TEXT_MODEL") or "llama3.2").strip()
    url = f"{base}/api/generate"
    payload = {"model": model, "prompt": prompt, "stream": False}
    try:
        r = requests.post(url, json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
        return (data.get("response") or "").strip()
    except requests.RequestException as e:
        raise ValueError(f"Self-hosted text API error: {e}") from e


def _generate_text(prompt: str) -> str:
    if _use_self_hosted_text():
        return _generate_ollama(prompt)
    if _USE_NEW_SDK and _new_genai_module and get_setting("GOOGLE_API_KEY"):
        return _generate_new_sdk(prompt)
    return _generate_old_sdk(prompt)


def _normalize_platform(platform_hint: str) -> str:
    h = (platform_hint or "instagram").lower()
    if "twitter" in h or h == "x":
        return "x"
    if "linkedin" in h or "linked in" in h:
        return "linkedin"
    return "instagram"


def generate_social_post(
    product_details: dict,
    platform_hint: str = "Instagram",
    reference_text: str | None = None,
) -> str:
    """
    Generate an engaging social post caption for the given product.
    Uses platform-specific prompts. If reference_text is provided (e.g. from uploaded PDFs/docs), it is used as context.
    """
    if not _use_self_hosted_text() and not get_setting("GOOGLE_API_KEY"):
        raise ValueError("Set GOOGLE_API_KEY (Gemini) or USE_SELF_HOSTED_TEXT_AI=1 with SELF_HOSTED_TEXT_API_URL (e.g. Ollama)")

    platform = _normalize_platform(platform_hint)
    product_id = (product_details.get("id") or "").strip() or None
    opts = get_platform_prompts_for_product(platform, product_id)
    product_block = _product_context(product_details)
    ref_block = ""
    if reference_text and reference_text.strip():
        ref_block = f"\n\nAdditional reference material (use to enrich the post):\n{reference_text.strip()}\n"
    general_rules = get_general_rules()
    rules_block = f"\n- Content rules: {general_rules}\n" if general_rules else ""

    prompt = f"""Create an engaging {platform_hint} post about the following product:

{product_block}{ref_block}

Guidelines for this platform:
- Tone: {opts.get("tone", "engaging and on-brand")}.
- {opts.get("constraints", "")}
- Length: {opts.get("length", "2–4 short paragraphs")}
- Brand voice: {get_brand_voice_for_product(product_id) or get_setting('BRAND_VOICE') or 'friendly, professional, enthusiastic'}.{rules_block}

Provide only the caption text, no meta or explanation."""

    return _generate_text(prompt)


def chat_with_ai(
    message: str,
    history: list[dict] | None = None,
    product_context: str | None = None,
    image_parts: list[dict] | None = None,
    document_texts: list[str] | None = None,
) -> str:
    """
    Send a message to Gemini and return the model reply.
    history: list of {"role": "user"|"model", "content": "..."} for multi-turn context.
    product_context: optional RAG context (product details + refs).
    image_parts: optional list of {"mime_type": str, "data": bytes} for Gemini to see (pictures).
    document_texts: optional list of extracted text from uploaded docs; prepended to the message so the AI can use them.
    """
    if not _use_self_hosted_text() and not get_setting("GOOGLE_API_KEY"):
        raise ValueError("Set GOOGLE_API_KEY (Gemini) or USE_SELF_HOSTED_TEXT_AI=1 with SELF_HOSTED_TEXT_API_URL")
    if not (message or "").strip() and not (image_parts or document_texts):
        raise ValueError("message or attachments are required")

    user_message = (message or "").strip()
    if document_texts:
        doc_block = "\n\n--- Attached documents ---\n" + "\n\n---\n".join(t.strip() for t in document_texts if t.strip()) + "\n--- End documents ---\n\n"
        user_message = doc_block + ("User message: " + user_message if user_message else "Please summarize or answer based on the attached documents above.")
    if product_context and product_context.strip():
        user_message = (
            "Use the following product information to answer the user's question. "
            "Base your answers on this data and any uploaded reference material.\n\n"
            "--- Product context ---\n"
            f"{product_context.strip()}\n"
            "--- End context ---\n\n"
            f"{user_message}"
        )

    image_parts = image_parts or []

    if _use_self_hosted_text():
        base = (get_setting("SELF_HOSTED_TEXT_API_URL") or "http://localhost:11434").strip().rstrip("/")
        model = (get_setting("SELF_HOSTED_TEXT_MODEL") or "llama3.2").strip()
        messages = []
        if history:
            for h in history:
                role = (h.get("role") or "user").lower()
                if role == "model":
                    role = "assistant"
                content = (h.get("content") or "").strip()
                if content:
                    messages.append({"role": role, "content": content})
        if image_parts:
            user_message = user_message + "\n[Image(s) attached – describe or answer based on context.]"
        messages.append({"role": "user", "content": user_message})
        url = f"{base}/api/chat"
        try:
            r = requests.post(url, json={"model": model, "messages": messages, "stream": False}, timeout=120)
            r.raise_for_status()
            data = r.json()
            msg = data.get("message") or {}
            return (msg.get("content") or "").strip()
        except requests.RequestException as e:
            raise ValueError(f"Self-hosted chat API error: {e}") from e

    if _USE_NEW_SDK and _new_genai_module and get_setting("GOOGLE_API_KEY"):
        client = _new_client()
        if client:
            gemini_history = []
            if history:
                for h in history:
                    role = (h.get("role") or "user").lower()
                    if role not in ("user", "model"):
                        role = "user"
                    content = (h.get("content") or "").strip()
                    if content:
                        gemini_history.append({"role": role, "parts": [{"text": content}]})
            chat = client.chats.create(model=MODEL_NEW, history=gemini_history)
            if image_parts:
                parts = [{"text": user_message}]
                for part in image_parts:
                    parts.append({"inline_data": {"mime_type": part.get("mime_type") or "image/jpeg", "data": part.get("data") or b""}})
                response = chat.send_message(parts)
            else:
                response = chat.send_message(user_message)
            return (response.text or "").strip()
    else:
        import google.generativeai as genai
        model = genai.GenerativeModel(MODEL_OLD)
        gemini_history = []
        if history:
            for h in history:
                role = (h.get("role") or "user").lower()
                if role not in ("user", "model"):
                    role = "user"
                content = (h.get("content") or "").strip()
                if content:
                    gemini_history.append({"role": role, "parts": [content]})
        chat = model.start_chat(history=gemini_history)
        if image_parts:
            content_parts = [user_message]
            for part in image_parts:
                content_parts.append({"inline_data": {"mime_type": part.get("mime_type") or "image/jpeg", "data": part.get("data") or b""}})
            response = chat.send_message(content_parts)
        else:
            response = chat.send_message(user_message)
        return response.text.strip() if response.text else ""


def generate_image_concept(product_details: dict, reference_text: str | None = None) -> str:
    """
    Generate a short image concept / prompt for this product.
    If reference_text is provided (e.g. from uploaded docs), it is used as context.
    """
    if not _use_self_hosted_text() and not get_setting("GOOGLE_API_KEY"):
        raise ValueError("Set GOOGLE_API_KEY or USE_SELF_HOSTED_TEXT_AI=1 with SELF_HOSTED_TEXT_API_URL")

    product_block = _product_context(product_details)
    ref_block = f"\n\nReference material:\n{reference_text.strip()}\n" if reference_text and reference_text.strip() else ""
    prompt = f"""Given this product:

{product_block}{ref_block}

Write one short image concept (1–3 sentences) describing a suggested product photo or visual for social media. Focus on: composition, mood, setting, and what should be in the frame. No hashtags or caption text—only the visual brief. Output nothing else."""

    return _generate_text(prompt)
