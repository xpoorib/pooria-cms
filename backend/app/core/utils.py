"""Shared utilities: slugification, pagination, text helpers."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Page:
    """Pagination metadata returned alongside list results."""

    offset: int
    limit: int
    total: int

    @property
    def page(self) -> int:
        return (self.offset // self.limit) + 1 if self.limit else 1

    @property
    def pages(self) -> int:
        return max(1, (self.total + self.limit - 1) // self.limit) if self.limit else 1

    def to_dict(self) -> dict[str, int]:
        return {
            "offset": self.offset,
            "limit": self.limit,
            "total": self.total,
            "page": self.page,
            "pages": self.pages,
        }


_SLUG_PATTERN = re.compile(r"[\W_]+", re.UNICODE)


def slugify(text: str, *, separator: str = "-", max_length: int = 200) -> str:
    """Produce a URL-safe slug from arbitrary text.

    Preserves Unicode letters and digits (so Persian/Arabic titles keep their
    script — Persian is a first-class language in POORIA CMS) while collapsing
    every run of whitespace, punctuation, or underscores into the separator.
    Guarantees: lowercased, no leading/trailing separators, no consecutive
    separators, truncated to ``max_length``.
    """
    if not text:
        return ""
    # NFKD normalization separates accents and folds compatibility chars.
    normalized = unicodedata.normalize("NFKD", str(text))
    # Replace any run of non-word chars (incl. underscore) with the separator.
    slug = _SLUG_PATTERN.sub(separator, normalized).strip(separator)
    slug = re.sub(re.escape(separator) + r"+", separator, slug)
    return slug[:max_length].lower()


def unique_slug(base: str, existing: set[str]) -> str:
    """Return a slug derived from ``base`` that is not in ``existing``."""
    base = slugify(base) or "item"
    if base not in existing:
        return base
    n = 1
    while f"{base}-{n}" in existing:
        n += 1
    return f"{base}-{n}"


def truncate(text: str, max_length: int = 160) -> str:
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_length:
        return text
    return text[: max_length - 1].rstrip() + "…"
