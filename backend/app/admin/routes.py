"""Admin dashboard HTML routes.

These routes serve a server-rendered shell (Jinja2) that bootstraps a small
JavaScript client. All data operations go through the versioned REST API via
``fetch()`` using relative URLs and the signed session cookie — the browser
never calls ``localhost`` and never bypasses the API's authorization.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.security.sessions import SESSION_USER_KEY

router = APIRouter(prefix="/admin", tags=["admin"])

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


def _is_authed(request: Request) -> bool:
    return request.session.get(SESSION_USER_KEY) is not None


@router.get("/", include_in_schema=False)
def admin_root(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return RedirectResponse(url="/admin/dashboard", status_code=303)


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
def login_page(request: Request):
    if _is_authed(request):
        return RedirectResponse(url="/admin/dashboard", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"title": "Sign in"})


@router.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def dashboard_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request, "dashboard.html", {"title": "Dashboard", "view": "dashboard"}
    )


@router.get("/content", response_class=HTMLResponse, include_in_schema=False)
def content_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request, "content.html", {"title": "Content", "view": "content"}
    )


@router.get("/content/new", response_class=HTMLResponse, include_in_schema=False)
def content_new_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request, "editor.html", {"title": "New content", "view": "content", "content_id": None}
    )


@router.get("/content/{content_id}/edit", response_class=HTMLResponse, include_in_schema=False)
def content_edit_page(request: Request, content_id: int):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request,
        "editor.html",
        {"title": "Edit content", "view": "content", "content_id": content_id},
    )


@router.get("/builder/{content_id}", response_class=HTMLResponse, include_in_schema=False)
def builder_page(request: Request, content_id: int):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request,
        "builder.html",
        {"title": "Page Builder", "view": "builder", "content_id": content_id},
    )


@router.get("/media", response_class=HTMLResponse, include_in_schema=False)
def media_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request, "media.html", {"title": "Media Library", "view": "media"}
    )


@router.get("/users", response_class=HTMLResponse, include_in_schema=False)
def users_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(request, "users.html", {"title": "Users", "view": "users"})


@router.get("/roles", response_class=HTMLResponse, include_in_schema=False)
def roles_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request, "roles.html", {"title": "Roles & Permissions", "view": "roles"}
    )


@router.get("/sites", response_class=HTMLResponse, include_in_schema=False)
def sites_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(request, "sites.html", {"title": "Sites", "view": "sites"})


@router.get("/settings", response_class=HTMLResponse, include_in_schema=False)
def settings_page(request: Request):
    if not _is_authed(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(
        request, "settings.html", {"title": "Settings", "view": "settings"}
    )


@router.get("/setup", response_class=HTMLResponse, include_in_schema=False)
def setup_page(request: Request):
    """First-run installer page."""
    if _is_authed(request):
        return RedirectResponse(url="/admin/dashboard", status_code=303)
    return templates.TemplateResponse(
        request, "setup.html", {"title": "Install POORIA CMS", "view": "setup"}
    )
