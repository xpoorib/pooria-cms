"""Pydantic schemas for media items."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MediaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    filename: str
    original_filename: str
    mime_type: str
    size_bytes: int
    alt_text: str | None
    title: str | None
    width: int | None
    height: int | None
    url: str | None = None
    created_at: datetime


class MediaUpdate(BaseModel):
    alt_text: str | None = None
    title: str | None = None
    caption: str | None = None
