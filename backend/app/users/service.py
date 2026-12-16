"""User, role, and permission service layer."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.security.passwords import PasswordHasher
from app.security.rbac import BUILTIN_ROLE_NAMES, BUILTIN_ROLES, Permissions
from app.users.models import Permission, Role, User, UserRole
from app.users.schemas import UserCreate, UserUpdate

logger = get_logger("app.users.service")


class UserService:
    """CRUD + authorization-resolution for users and roles."""

    def __init__(self, hasher: PasswordHasher | None = None) -> None:
        self.hasher = hasher or PasswordHasher()

    # ------------------------------------------------------------------ users
    def create_user(self, db: Session, data: UserCreate) -> User:
        if self._get_by_email(db, data.email):
            raise ConflictError("A user with this email already exists.")
        if self._get_by_username(db, data.username):
            raise ConflictError("A user with this username already exists.")

        user = User(
            email=data.email,
            username=data.username,
            password_hash=self.hasher.hash(data.password),
            display_name=data.display_name,
            is_superuser=data.is_superuser,
            is_staff=data.is_superuser or False,
            is_active=True,
        )
        db.add(user)
        db.flush()

        if not data.is_superuser and data.role:
            role = self.get_role_by_name(db, data.role)
            if role:
                assignment = UserRole(user_id=user.id, role_id=role.id, site_id=None)
                db.add(assignment)
        db.flush()
        logger.info("Created user %r (superuser=%s)", user.username, user.is_superuser)
        return user

    def update_user(self, db: Session, user_id: int, data: UserUpdate) -> User:
        user = self.get_user(db, user_id)
        if data.email is not None and data.email != user.email:
            if self._get_by_email(db, data.email):
                raise ConflictError("A user with this email already exists.")
            user.email = data.email
        if data.display_name is not None:
            user.display_name = data.display_name
        if data.is_active is not None:
            user.is_active = data.is_active
        if data.is_staff is not None:
            user.is_staff = data.is_staff
        if data.password:
            user.password_hash = self.hasher.hash(data.password)
        db.flush()
        return user

    def delete_user(self, db: Session, user_id: int) -> None:
        user = self.get_user(db, user_id)
        db.delete(user)
        db.flush()

    def get_user(self, db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if user is None:
            raise NotFoundError("User not found.")
        return user

    def _get_by_email(self, db: Session, email: str) -> User | None:
        return db.scalar(select(User).where(User.email == email))

    def _get_by_username(self, db: Session, username: str) -> User | None:
        return db.scalar(select(User).where(User.username == username))

    def get_user_by_email(self, db: Session, email: str) -> User | None:
        return self._get_by_email(db, email)

    def list_users(self, db: Session, offset: int = 0, limit: int = 50) -> tuple[list[User], int]:
        total = db.scalar(select(func.count(User.id))) or 0
        rows = db.scalars(select(User).order_by(User.id).offset(offset).limit(limit)).all()
        return list(rows), int(total)

    def verify_password(self, user: User, password: str) -> bool:
        return self.hasher.verify(user.password_hash, password)

    def touch_login(self, db: Session, user: User) -> None:
        user.last_login_at = datetime.utcnow()
        db.flush()

    # ------------------------------------------------------------------ roles
    def get_role_by_name(self, db: Session, name: str) -> Role | None:
        return db.scalar(select(Role).where(Role.name == name))

    def list_roles(self, db: Session) -> list[Role]:
        return list(db.scalars(select(Role).order_by(Role.id)).all())

    def create_role(
        self, db: Session, name: str, label: str, description: str | None, permissions: list[str]
    ) -> Role:
        if self.get_role_by_name(db, name):
            raise ConflictError("A role with this name already exists.")
        role = Role(name=name, label=label, description=description, is_system=False)
        db.add(role)
        db.flush()
        perm_objs = self._resolve_permissions(db, permissions)
        for p in perm_objs:
            role.permissions.append(p)
        db.flush()
        return role

    def update_role(
        self,
        db: Session,
        role_id: int,
        label: str | None,
        description: str | None,
        permissions: list[str] | None,
    ) -> Role:
        role = db.get(Role, role_id)
        if role is None:
            raise NotFoundError("Role not found.")
        if role.is_system and permissions is not None:
            raise ValidationError("Built-in role permissions cannot be changed.")
        if label is not None:
            role.label = label
        if description is not None:
            role.description = description
        if permissions is not None:
            role.permissions = self._resolve_permissions(db, permissions)
        db.flush()
        return role

    def delete_role(self, db: Session, role_id: int) -> None:
        role = db.get(Role, role_id)
        if role is None:
            raise NotFoundError("Role not found.")
        if role.is_system:
            raise ValidationError("Built-in roles cannot be deleted.")
        db.delete(role)
        db.flush()

    # ------------------------------------------------------------- assignments
    def assign_role(
        self, db: Session, user_id: int, role_name: str, site_id: int | None
    ) -> UserRole:
        user = self.get_user(db, user_id)
        role = self.get_role_by_name(db, role_name)
        if role is None:
            raise NotFoundError(f"Role {role_name!r} not found.")
        existing = db.scalar(
            select(UserRole).where(
                UserRole.user_id == user.id,
                UserRole.role_id == role.id,
                UserRole.site_id == site_id,
            )
        )
        if existing:
            return existing
        assignment = UserRole(user_id=user.id, role_id=role.id, site_id=site_id)
        db.add(assignment)
        db.flush()
        return assignment

    def revoke_role(self, db: Session, user_id: int, role_name: str, site_id: int | None) -> None:
        role = self.get_role_by_name(db, role_name)
        if role is None:
            return
        assignment = db.scalar(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role.id,
                UserRole.site_id == site_id,
            )
        )
        if assignment:
            db.delete(assignment)
            db.flush()

    # ------------------------------------------------------------- permissions
    def resolve_permissions(self, db: Session, user: User, site_id: int | None = None) -> list[str]:
        """Return the effective permission set for ``user`` on ``site_id``.

        Includes global roles (site_id NULL) and site-scoped roles for the
        given site. Superusers get ``*``.
        """
        if user.is_superuser:
            return [Permissions.SUPERUSER]
        perms: set[str] = set()
        assignments = db.scalars(
            select(UserRole).where(
                UserRole.user_id == user.id,
                (UserRole.site_id == site_id) | (UserRole.site_id.is_(None)),
            )
        ).all()
        for a in assignments:
            role = a.role
            for p in role.permissions:
                perms.add(p.name)
        return sorted(perms)

    def resolve_roles(self, db: Session, user: User, site_id: int | None = None) -> list[str]:
        if user.is_superuser:
            return ["administrator"]
        assignments = db.scalars(
            select(UserRole).where(
                UserRole.user_id == user.id,
                (UserRole.site_id == site_id) | (UserRole.site_id.is_(None)),
            )
        ).all()
        seen: list[str] = []
        for a in assignments:
            if a.role.name not in seen:
                seen.append(a.role.name)
        return seen

    # ------------------------------------------------------------------ seeding
    def seed_builtin_roles(self, db: Session) -> None:
        """Create built-in roles and the permission catalogue if absent."""
        all_perm_names: set[str] = set()
        for role_def in BUILTIN_ROLES:
            all_perm_names.update(role_def.permissions - {Permissions.SUPERUSER})

        existing_perms = {
            p.name: p
            for p in db.scalars(select(Permission).where(Permission.name.in_(all_perm_names))).all()
        }
        for name in all_perm_names:
            if name not in existing_perms:
                p = Permission(name=name, description=name)
                db.add(p)
                existing_perms[name] = p
        db.flush()

        for role_def in BUILTIN_ROLES:
            role = self.get_role_by_name(db, role_def.name)
            if role is None:
                role = Role(
                    name=role_def.name,
                    label=role_def.label,
                    description=role_def.description,
                    is_system=role_def.is_system,
                )
                db.add(role)
                db.flush()
            # Ensure permissions are attached (idempotent).
            existing = {p.name for p in role.permissions}
            for pname in role_def.permissions:
                if pname == Permissions.SUPERUSER:
                    # Represented implicitly; no DB row needed.
                    continue
                if pname not in existing and pname in existing_perms:
                    role.permissions.append(existing_perms[pname])
        db.flush()
        logger.info("Seeded %d built-in roles", len(BUILTIN_ROLES))

    def _resolve_permissions(self, db: Session, names: list[str]) -> list[Permission]:
        if not names:
            return []
        rows = db.scalars(select(Permission).where(Permission.name.in_(names))).all()
        found = {p.name: p for p in rows}
        missing = [n for n in names if n not in found]
        result = list(rows)
        for name in missing:
            p = Permission(name=name, description=name)
            db.add(p)
            db.flush()
            result.append(p)
        return result


def is_builtin_role(name: str) -> bool:
    return name in BUILTIN_ROLE_NAMES
