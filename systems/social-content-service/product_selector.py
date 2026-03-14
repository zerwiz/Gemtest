"""
Product selector: chooses which product to create a post for.
Modes: sequential (loop), random, or manual (by product id).
"""
import random
from pathlib import Path

from product_loader import load_products as _load_products, PRODUCTS_JSON

# Re-export for callers that use product_selector.load_products / PRODUCTS_FILE
PRODUCTS_FILE = PRODUCTS_JSON
STATE_FILE = Path(__file__).resolve().parent / ".last_product"


def load_products(products_path: Path | None = None) -> list[dict]:
    """Load product list from JSON or CSV (by extension), with schema validation."""
    return _load_products(products_path, validate=True, skip_invalid=True)


def get_last_index() -> int:
    """Read last used index for sequential mode."""
    if not STATE_FILE.exists():
        return -1
    try:
        return int(STATE_FILE.read_text().strip())
    except (ValueError, OSError):
        return -1


def set_last_index(index: int) -> None:
    """Persist last used index."""
    STATE_FILE.write_text(str(index))


def get_next_product(
    mode: str = "sequential",
    product_id: str | None = None,
    products_path: Path | None = None,
) -> dict | None:
    """
    Return the next product to post.
    - mode: 'sequential' | 'random' | 'manual'
    - product_id: required for manual mode
    """
    products = load_products(products_path)
    if not products:
        return None

    if mode == "manual" and product_id:
        for p in products:
            if p.get("id") == product_id:
                return p
        return None

    if mode == "random":
        return random.choice(products)

    # sequential
    last = get_last_index()
    next_index = (last + 1) % len(products)
    set_last_index(next_index)
    return products[next_index]
