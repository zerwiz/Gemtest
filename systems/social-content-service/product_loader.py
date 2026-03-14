"""
Load products from JSON or CSV and validate schema.
Required fields: id, name. Optional: description, features, price, image_url.
image_url, if present, must be an http(s) URL.
"""
import csv
import json
import re
from pathlib import Path
from typing import Any

# Default path relative to this package
DATA_DIR = Path(__file__).resolve().parent / "data"
PRODUCTS_JSON = DATA_DIR / "products.json"
PRODUCTS_CSV = DATA_DIR / "products.csv"

try:
    from database import (
        is_db_enabled,
        db_get_product,
        db_save_products,
        db_update_product as db_update_product_fn,
        db_create_product as db_create_product_fn,
        db_delete_product as db_delete_product_fn,
    )
except ImportError:
    is_db_enabled = lambda: False
    db_get_product = lambda _: None
    db_save_products = lambda _: None
    db_update_product_fn = lambda _id, _d: None
    db_create_product_fn = lambda **_kw: None
    db_delete_product_fn = lambda _: False

# image_url: must start with http:// or https://
URL_PATTERN = re.compile(r"^https?://", re.IGNORECASE)


def validate_product(p: dict[str, Any]) -> list[str]:
    """
    Validate a single product. Returns list of error messages (empty if valid).
    Required: id, name (non-empty strings).
    Optional: description, features (str or list), price, image_url (http(s) URL).
    """
    errors: list[str] = []
    if not p or not isinstance(p, dict):
        return ["product must be a non-empty dict"]

    id_val = p.get("id")
    if id_val is None or (isinstance(id_val, str) and not id_val.strip()):
        errors.append("missing or empty 'id'")
    elif not isinstance(id_val, str):
        errors.append("'id' must be a string")

    name_val = p.get("name")
    if name_val is None or (isinstance(name_val, str) and not name_val.strip()):
        errors.append("missing or empty 'name'")
    elif not isinstance(name_val, str):
        errors.append("'name' must be a string")

    image_url = p.get("image_url")
    if image_url is not None and image_url != "":
        if not isinstance(image_url, str):
            errors.append("'image_url' must be a string")
        elif not URL_PATTERN.match(image_url.strip()):
            errors.append("'image_url' must be an http or https URL")

    if p.get("features") is not None and not isinstance(p["features"], (list, str)):
        errors.append("'features' must be a list or string")

    return errors


def _normalize_product(raw: dict[str, Any]) -> dict[str, Any]:
    """Ensure features is a list and string fields are stripped."""
    p = dict(raw)
    if "features" in p and p["features"] is not None:
        f = p["features"]
        if isinstance(f, str):
            p["features"] = [x.strip() for x in (f.replace(";", "|").split("|")) if x.strip()]
        elif isinstance(f, list):
            p["features"] = [str(x).strip() for x in f]
    for key in ("id", "name", "description", "price", "image_url"):
        if key in p and p[key] is not None and isinstance(p[key], str):
            p[key] = p[key].strip()
    return p


def load_from_json(path: Path) -> list[dict]:
    """Load products from a JSON file (array of objects)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    items = data if isinstance(data, list) else [data]
    return [_normalize_product(x) for x in items if isinstance(x, dict)]


def load_from_csv(path: Path) -> list[dict]:
    """
    Load products from a CSV file.
    Headers: id, name, description, features, price, image_url.
    features: pipe- or semicolon-separated (e.g. "A|B|C" or "A;B;C").
    """
    out: list[dict] = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            p = {k.strip(): v for k, v in row.items() if k}
            if "features" in p and p["features"]:
                # Parser will split in _normalize_product
                pass
            out.append(_normalize_product(p))
    return out


def load_products(
    products_path: Path | None = None,
    validate: bool = True,
    skip_invalid: bool = True,
) -> list[dict]:
    """
    Load products from JSON or CSV (by file extension). Validates schema by default.
    If skip_invalid is True, invalid rows are dropped; otherwise invalid products
    are still returned (caller can check _errors on each).
    """
    path = products_path or PRODUCTS_JSON
    path = Path(path)
    if not path.exists():
        return []

    if path.suffix.lower() == ".csv":
        raw = load_from_csv(path)
    else:
        raw = load_from_json(path)

    if not validate:
        return raw

    result: list[dict] = []
    for i, p in enumerate(raw):
        errs = validate_product(p)
        if errs:
            if skip_invalid:
                import logging
                logging.getLogger(__name__).warning(
                    "Skip product at index %s (%s): %s", i, p.get("id"), "; ".join(errs)
                )
                continue
            p = dict(p)
            p["_errors"] = errs
        result.append(p)
    return result


def get_product_by_id(product_id: str, products_path: Path | None = None) -> dict | None:
    """Return one product by id or None."""
    if is_db_enabled():
        return db_get_product(product_id)
    products = load_products(products_path)
    for p in products:
        if p.get("id") == product_id:
            return p
    return None


def save_products(products: list[dict], products_path: Path | None = None) -> None:
    """Write product list to database (if enabled) or JSON. Use for edit persistence and import."""
    if is_db_enabled():
        db_save_products(products)
        return
    path = Path(products_path or PRODUCTS_JSON)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2)


def create_product(
    product_id: str,
    name: str,
    description: str = "",
    features: list[str] | str | None = None,
    price: str = "",
    image_url: str = "",
    products_path: Path | None = None,
) -> dict | None:
    """Create a new product. Returns created product or None if id exists or validation fails."""
    raw = {"id": product_id, "name": name, "description": description or "", "price": price or "", "image_url": image_url or ""}
    if features is not None:
        raw["features"] = features
    errs = validate_product(raw)
    if errs:
        return None
    raw = _normalize_product(raw)
    if is_db_enabled():
        return db_create_product_fn(
            product_id=raw["id"],
            name=raw["name"],
            description=raw.get("description") or "",
            features=raw.get("features") or [],
            price=raw.get("price") or "",
            image_url=raw.get("image_url") or "",
        )
    path = Path(products_path or PRODUCTS_JSON)
    products = load_from_json(path) if path.exists() else []
    if any(p.get("id") == product_id for p in products):
        return None
    products.append(raw)
    save_products(products, path)
    return raw


def update_product(product_id: str, data: dict[str, Any], products_path: Path | None = None) -> dict | None:
    """Update a product by id. Writes back to database or JSON. Returns updated product or None if not found."""
    if is_db_enabled():
        return db_update_product_fn(product_id, data)
    path = Path(products_path or PRODUCTS_JSON)
    if not path.exists():
        return None
    products = load_from_json(path)
    for i, p in enumerate(products):
        if p.get("id") == product_id:
            updated = {**p, **{k: v for k, v in data.items() if k in ("name", "description", "features", "price", "image_url")}}
            if "features" in data and isinstance(data["features"], str):
                updated["features"] = [x.strip() for x in data["features"].replace(";", "|").split("|") if x.strip()]
            products[i] = _normalize_product(updated)
            save_products(products, path)
            return products[i]
    return None


def delete_product(product_id: str, products_path: Path | None = None) -> bool:
    """Delete a product by id. Returns True if deleted."""
    if is_db_enabled():
        return db_delete_product_fn(product_id)
    path = Path(products_path or PRODUCTS_JSON)
    if not path.exists():
        return False
    products = load_from_json(path)
    new_list = [p for p in products if p.get("id") != product_id]
    if len(new_list) == len(products):
        return False
    save_products(new_list, path)
    return True
