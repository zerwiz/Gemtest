"""
Store and load product reference files (images, PDFs, docs).
Extract text from PDFs and DOCX for use in content generation.
"""
import json
import re
import tempfile
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
REFERENCES_DIR = DATA_DIR / "references"
MANIFEST_NAME = "manifest.json"
ALLOWED_EXT = {".pdf", ".docx", ".doc", ".txt", ".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_FILE_MB = 20


def _safe_product_id(product_id: str) -> str:
    if not product_id or ".." in product_id or "/" in product_id or "\\" in product_id:
        raise ValueError("Invalid product_id")
    return product_id


def _safe_filename(name: str) -> str:
    name = re.sub(r"[^\w.\-]", "_", name)[:120]
    return name or "file"


def ref_dir(product_id: str) -> Path:
    _safe_product_id(product_id)
    d = REFERENCES_DIR / product_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def manifest_path(product_id: str) -> Path:
    return ref_dir(product_id) / MANIFEST_NAME


def list_references(product_id: str) -> list[dict]:
    """List stored reference files for a product."""
    path = manifest_path(product_id)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data.get("files", [])
    except (json.JSONDecodeError, OSError):
        return []


def add_reference(product_id: str, filename: str, file_path: Path, content_type: str = "") -> dict:
    """Register an uploaded file in the manifest. file_path is the saved path."""
    ref_dir(product_id)
    manifest = manifest_path(product_id)
    files = list_references(product_id)
    entry = {"filename": filename, "path": file_path.name, "content_type": content_type}
    files.append(entry)
    manifest.write_text(json.dumps({"files": files}, indent=2), encoding="utf-8")
    return entry


def delete_reference(product_id: str, filename: str) -> bool:
    """Remove a reference from manifest and delete the file."""
    files = list_references(product_id)
    for i, f in enumerate(files):
        if f.get("filename") == filename or f.get("path") == filename:
            p = ref_dir(product_id) / f.get("path", filename)
            if p.exists():
                p.unlink()
            files.pop(i)
            manifest_path(product_id).write_text(json.dumps({"files": files}, indent=2), encoding="utf-8")
            return True
    return False


def get_reference_path(product_id: str, path_or_filename: str) -> Path | None:
    """Return full Path for a stored reference file."""
    d = ref_dir(product_id)
    p = d / path_or_filename
    if p.exists() and p.is_file() and p.resolve().parent == d.resolve():
        return p
    for f in list_references(product_id):
        if f.get("path") == path_or_filename or f.get("filename") == path_or_filename:
            q = d / f["path"]
            if q.exists():
                return q
    return None


def extract_text_from_bytes(data: bytes, filename: str) -> str:
    """Extract plain text from uploaded document bytes (PDF, DOCX, TXT). For use in chat attachments."""
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".docx", ".doc", ".txt"):
        return ""
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)
        try:
            return extract_text_from_file(tmp_path).strip()
        finally:
            tmp_path.unlink(missing_ok=True)
    except Exception:
        return ""


def extract_text_from_file(file_path: Path) -> str:
    """Extract plain text from PDF, DOCX, or TXT. Returns empty string on failure or unsupported type."""
    suffix = file_path.suffix.lower()
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if suffix in (".docx", ".doc"):
            import docx
            doc = docx.Document(file_path)
            return "\n".join(p.text for p in doc.paragraphs)
        if suffix == ".txt":
            return file_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    return ""


def get_reference_context(product_id: str) -> str:
    """Concatenate text extracted from all PDF/DOC/TXT references for this product. For use in prompts."""
    parts = []
    for f in list_references(product_id):
        path = get_reference_path(product_id, f.get("path", f.get("filename", "")))
        if path and path.suffix.lower() in (".pdf", ".docx", ".doc", ".txt"):
            text = extract_text_from_file(path).strip()
            if text:
                parts.append(f"[From {f.get('filename', path.name)}]\n{text}")
    if not parts:
        return ""
    return "\n\n---\n\n".join(parts)
