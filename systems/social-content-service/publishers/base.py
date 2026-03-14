"""Base types for social media publishers."""
from dataclasses import dataclass
from typing import Any


@dataclass
class PublisherResult:
    """Result of a single platform publish attempt."""
    platform: str
    success: bool
    post_id: str | None = None
    error: str | None = None
    raw: dict[str, Any] | None = None
