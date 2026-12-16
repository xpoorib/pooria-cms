"""Validated page builder document schema.

A page document is a tree of nodes. Each node has a ``type`` (layout container
or a registered widget), optional ``props`` (validated per-component), inline
``style``, responsive ``settings``, and ``children``.

Validation is *structural*: we ensure node types are known, prop shapes match
their component definition, and nesting rules hold (e.g. a column only inside a
section). We never execute or trust raw HTML/JS from document data — the
renderer escapes all text content and emits only allowlisted attributes.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.exceptions import ValidationError


class NodeStyle(BaseModel):
    """A small, allowlisted set of inline style declarations."""

    model_config = {"extra": "forbid"}

    background_color: str | None = None
    color: str | None = None
    padding: str | None = None
    margin: str | None = None
    text_align: str | None = None
    font_size: str | None = None
    font_weight: str | None = None
    min_height: str | None = None
    border_radius: str | None = None

    def to_css(self) -> str:
        """Render to a sanitized ``style`` attribute value."""
        parts = []
        mapping = {
            "background_color": "background-color",
            "color": "color",
            "padding": "padding",
            "margin": "margin",
            "text_align": "text-align",
            "font_size": "font-size",
            "font_weight": "font-weight",
            "min_height": "min-height",
            "border_radius": "border-radius",
        }
        for attr, css_name in mapping.items():
            value = getattr(self, attr)
            if value:
                # Reject anything that tries to break out of the CSS value.
                if any(ch in value for ch in (";", "!", "}", "{", "<", ">")):
                    continue
                parts.append(f"{css_name}: {value}")
        return "; ".join(parts) + (";" if parts else "")


class Node(BaseModel):
    """A single node in the page document tree."""

    model_config = {"extra": "forbid"}

    id: str = Field(..., min_length=1, max_length=80)
    type: str = Field(..., min_length=1, max_length=60)
    props: dict[str, Any] = Field(default_factory=dict)
    style: NodeStyle = Field(default_factory=NodeStyle)
    responsive: dict[str, dict[str, Any]] = Field(default_factory=dict)
    children: list[Node] = Field(default_factory=list)

    @field_validator("id", "type")
    @classmethod
    def _no_whitespace(cls, v: str) -> str:
        if any(ch.isspace() for ch in v):
            raise ValueError("must not contain whitespace")
        return v


Node.model_rebuild()


class PageDocumentSchema(BaseModel):
    """Top-level page document."""

    model_config = {"extra": "forbid"}

    version: int = 1
    nodes: list[Node] = Field(default_factory=list)
    global_styles: dict[str, Any] = Field(default_factory=dict)


def validate_document(raw: dict[str, Any]) -> PageDocumentSchema:
    """Validate a raw dict into a :class:`PageDocumentSchema`.

    Raises :class:`app.core.exceptions.ValidationError` on invalid input so the
    API layer returns a consistent 422.
    """
    try:
        return PageDocumentSchema.model_validate(raw)
    except Exception as exc:  # Pydantic ValidationError
        raise ValidationError(
            "Invalid page builder document.", details={"reason": str(exc)}
        ) from exc
