"""Users, roles, and role-assignment API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.container import get_container
from app.security.dependencies import (
    CurrentUserDep,
    DbSession,
    require_permission,
)
from app.security.rbac import Permissions
from app.users.schemas import (
    AssignRoleRequest,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.users.service import UserService

router = APIRouter(prefix="/users", tags=["users"])
roles_router = APIRouter(prefix="/roles", tags=["roles"])


def _service() -> UserService:
    return UserService(hasher=get_container().password_hasher)


# ------------------------------------------------------------------ users
@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.USERS_MANAGE)),
):
    user = _service().create_user(db, payload)
    db.commit()
    return user


@router.get("", response_model=list[UserOut])
def list_users(
    db: DbSession,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user=Depends(require_permission(Permissions.USERS_VIEW)),
):
    rows, total = _service().list_users(db, offset=offset, limit=limit)
    return rows


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.USERS_VIEW)),
):
    return _service().get_user(db, user_id)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.USERS_MANAGE)),
):
    user = _service().update_user(db, user_id, payload)
    db.commit()
    return user


@router.delete("/{user_id}", status_code=204)
def delete_user(
    user_id: int,
    db: DbSession,
    current: CurrentUserDep,
):
    if user_id == current.id:
        from app.core.exceptions import ValidationError

        raise ValidationError("You cannot delete your own account.")
    user = _service().get_user(db, user_id)
    if user.is_superuser and current.id == user.id:
        from app.core.exceptions import ValidationError

        raise ValidationError("You cannot delete your own account.")
    _service().delete_user(db, user_id)
    db.commit()


# ----------------------------------------------------------- role assignment
@router.post("/{user_id}/roles", status_code=201)
def assign_role(
    user_id: int,
    payload: AssignRoleRequest,
    db: DbSession,
    _user=Depends(require_permission(Permissions.ROLES_MANAGE)),
):
    _service().assign_role(db, user_id, payload.role_name, payload.site_id)
    db.commit()
    return {"ok": True, "role": payload.role_name, "site_id": payload.site_id}


@router.delete("/{user_id}/roles/{role_name}", status_code=204)
def revoke_role(
    user_id: int,
    role_name: str,
    db: DbSession,
    site_id: int | None = None,
    _user=Depends(require_permission(Permissions.ROLES_MANAGE)),
):
    _service().revoke_role(db, user_id, role_name, site_id)
    db.commit()


# ------------------------------------------------------------------ roles
@roles_router.get("", response_model=list[RoleOut])
def list_roles(
    db: DbSession,
    _user=Depends(require_permission(Permissions.USERS_VIEW)),
):
    roles = _service().list_roles(db)
    return [
        RoleOut(
            id=r.id,
            name=r.name,
            label=r.label,
            description=r.description,
            is_system=r.is_system,
            permissions=[p.name for p in r.permissions],
        )
        for r in roles
    ]


@roles_router.post("", response_model=RoleOut, status_code=201)
def create_role(
    payload: RoleCreate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.ROLES_MANAGE)),
):
    role = _service().create_role(
        db, payload.name, payload.label, payload.description, list(payload.permissions)
    )
    db.commit()
    return RoleOut(
        id=role.id,
        name=role.name,
        label=role.label,
        description=role.description,
        is_system=role.is_system,
        permissions=[p.name for p in role.permissions],
    )


@roles_router.patch("/{role_id}", response_model=RoleOut)
def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.ROLES_MANAGE)),
):
    role = _service().update_role(
        db, role_id, payload.label, payload.description, payload.permissions
    )
    db.commit()
    return RoleOut(
        id=role.id,
        name=role.name,
        label=role.label,
        description=role.description,
        is_system=role.is_system,
        permissions=[p.name for p in role.permissions],
    )


@roles_router.delete("/{role_id}", status_code=204)
def delete_role(
    role_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.ROLES_MANAGE)),
):
    _service().delete_role(db, role_id)
    db.commit()
