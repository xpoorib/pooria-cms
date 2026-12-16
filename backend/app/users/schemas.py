"""Pydantic schemas for users, roles, and authentication."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.security.rbac import BUILTIN_ROLE_NAMES

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=200)


class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=8, max_length=200)
    display_name: str | None = Field(default=None, max_length=120)
    is_superuser: bool = False
    role: str | None = Field(
        default=None,
        description="Optional role name to assign globally (ignored if is_superuser).",
    )

    @field_validator("role")
    @classmethod
    def _validate_role(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if v not in BUILTIN_ROLE_NAMES and not v:
            raise ValueError("Unknown role")
        return v


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    display_name: str | None = Field(default=None, max_length=120)
    is_active: bool | None = None
    is_staff: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    display_name: str | None
    is_active: bool
    is_superuser: bool
    is_staff: bool
    last_login_at: datetime | None
    created_at: datetime


class CurrentUser(UserOut):
    """User payload enriched with resolved permissions for the session."""

    roles: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    label: str
    description: str | None
    is_system: bool
    permissions: list[str] = Field(default_factory=list)


class RoleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    label: str = Field(..., min_length=2, max_length=120)
    description: str | None = None
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    permissions: list[str] | None = None


# ---------------------------------------------------------------------------
# User-role assignment
# ---------------------------------------------------------------------------


class AssignRoleRequest(BaseModel):
    role_name: str
    site_id: int | None = None
