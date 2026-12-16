"""Pydantic schemas for sites and domains."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SiteCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    slug: str = Field(..., min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str | None = None
    locale: str = Field(default="en", max_length=10)
    timezone: str = Field(default="UTC", max_length=50)
    is_default: bool = False
    settings: dict[str, Any] = Field(default_factory=dict)


class SiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    is_active: bool | None = None
    locale: str | None = Field(default=None, max_length=10)
    timezone: str | None = Field(default=None, max_length=50)
    settings: dict[str, Any] | None = None


class SiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    is_active: bool
    is_default: bool
    locale: str
    timezone: str
    settings: dict[str, Any]
    created_at: datetime


class DomainCreate(BaseModel):
    hostname: str = Field(..., min_length=1, max_length=255)
    is_primary: bool = False


class DomainOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    hostname: str
    is_primary: bool
    is_active: bool
    created_at: datetime
