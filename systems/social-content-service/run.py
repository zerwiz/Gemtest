#!/usr/bin/env python3
"""
Orchestration: select product -> generate caption (Gemini) -> save draft or publish to social.
Usage:
  python run.py                    # sequential product, publish (if not draft-only)
  python run.py --draft-only        # only generate and save draft, no publish
  python run.py --product-id prod1  # manual product selection
  python run.py --no-instagram      # skip Instagram (same for --no-x, --no-linkedin)
"""
import argparse
import json
import os
import time
from pathlib import Path

from product_selector import get_next_product, load_products
from content_generator import generate_social_post
from publishers import post_to_instagram, post_to_x, post_to_linkedin, PublisherResult

DRAFTS_DIR = Path(__file__).resolve().parent / "drafts"

try:
    from database import is_db_enabled, init_db, db_save_draft
except ImportError:
    is_db_enabled = lambda: False
    init_db = lambda: None
    db_save_draft = lambda _id, _p: None


def run_social_media_automation(
    draft_only: bool = False,
    product_id: str | None = None,
    publish_instagram: bool = True,
    publish_x: bool = True,
    publish_linkedin: bool = True,
) -> dict:
    """Run one automation cycle. Returns a result dict for API or CLI."""
    mode = "manual" if product_id else "sequential"
    product = get_next_product(mode=mode, product_id=product_id)
    if not product:
        msg = "No product to post (empty catalog or invalid --product-id)."
        print(msg)
        return {"success": False, "error": msg}

    print(f"Product: {product.get('name', product.get('id', '?'))}")

    try:
        caption = generate_social_post(product)
    except Exception as e:
        msg = f"Content generation failed: {e}"
        print(msg)
        return {"success": False, "error": msg}
    print("Caption generated.")

    image_url = product.get("image_url") or ""

    if draft_only or os.environ.get("PUBLISH_DRAFT_ONLY", "").strip() == "1":
        slug = (product.get("id") or "post")[:20]
        draft_id = f"{slug}_{int(time.time())}"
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
            print(f"Draft saved (id={draft_id})")
        else:
            DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
            draft_path = DRAFTS_DIR / f"{draft_id}.json"
            draft_path.write_text(json.dumps({k: v for k, v in payload.items() if k != "created_at"}, indent=2), encoding="utf-8")
            print(f"Draft saved to {draft_path}")
        return {
            "success": True,
            "draft_id": draft_id,
            "product_name": product.get("name"),
            "product_id": product.get("id"),
            "draft_path": str(DRAFTS_DIR / f"{draft_id}.json") if not is_db_enabled() else None,
        }

    results: list[PublisherResult] = []
    if publish_instagram:
        results.append(post_to_instagram(caption, image_url))
    if publish_x:
        results.append(post_to_x(caption, image_url))
    if publish_linkedin:
        results.append(post_to_linkedin(caption, image_url))

    out = []
    for r in results:
        out.append({"platform": r.platform, "success": r.success, "post_id": r.post_id, "error": r.error})
        if r.success:
            print(f"  {r.platform}: posted (id={r.post_id})")
        else:
            print(f"  {r.platform}: failed - {r.error}")
    print("Done.")
    return {
        "success": True,
        "results": out,
        "product_id": product.get("id"),
        "product_name": product.get("name"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and optionally publish product posts.")
    parser.add_argument("--draft-only", action="store_true", help="Only save draft, do not publish")
    parser.add_argument("--product-id", type=str, help="Post for this product ID (manual selection)")
    parser.add_argument("--no-instagram", action="store_true", help="Do not post to Instagram")
    parser.add_argument("--no-x", action="store_true", help="Do not post to X (Twitter)")
    parser.add_argument("--no-linkedin", action="store_true", help="Do not post to LinkedIn")
    args = parser.parse_args()

    run_social_media_automation(
        draft_only=args.draft_only,
        product_id=args.product_id,
        publish_instagram=not args.no_instagram,
        publish_x=not args.no_x,
        publish_linkedin=not args.no_linkedin,
    )


if __name__ == "__main__":
    main()
