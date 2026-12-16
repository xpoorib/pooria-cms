"""Pydantic schemas for content, revisions, categories, and tags."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

ContentStatus = str  # draft | published | scheduled | pending | trash

VALID_STATUSES = {"draft", "published", "scheduled", "pending", "trash"}
VALID_CONTENT_TYPES = {"page", "post"}


class ContentCreate(BaseModel):
    site_id: int
    type: str = Field(default="post", pattern=r"^[a-z0-9_-]{1,40}$")
    title: str = Field(..., min_length=1, max_length=300)
    slug: str | None = None
    excerpt: str | None = None
    body: str | None = None
    status: str = "draft"
    parent_id: int | None = None
    category_id: int | None = None
    tag_names: list[str] = Field(default_factory=list)
    featured_media_id: int | None = None
    sort_order: int = 0
    published_at: datetime | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class ContentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    slug: str | None = None
    excerpt: str | None = None
    body: str | None = None
    status: str | None = None
    parent_id: int | None = None
    category_id: int | None = None
    tag_names: list[str] | None = None
    featured_media_id: int | None = None
    sort_order: int | None = None
    published_at: datetime | None = None
    meta: dict[str, Any] | None = None


class ContentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    type: str
    title: str
    slug: str
    excerpt: str | None
    body: str | None
    status: str
    author_id: int | None
    parent_id: int | None
    category_id: int | None
    featured_media_id: int | None
    sort_order: int
    published_at: datetime | None
    meta: dict[str, Any]
    tags: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class RevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    content_id: int
    version: int
    author_id: int | None
    note: str | None
    created_at: datetime


class CategoryCreate(BaseModel):
    site_id: int
    name: str = Field(..., min_length=1, max_length=200)
    slug: str | None = None
    description: str | None = None
    parent_id: int | None = None


class CategoryUpdate(BaseModel):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    parent_id: int | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    name: str
    slug: str
    description: str | None
    parent_id: int | None
    sort_order: int
    created_at: datetime


class TagCreate(BaseModel):
    site_id: int
    name: str = Field(..., min_length=1, max_length=120)
    slug: str | None = None


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    name: str
    slug: str
    created_at: datetime
