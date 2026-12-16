"""Domain exception hierarchy and FastAPI exception handlers.

These exceptions carry semantic meaning and are translated into consistent
HTTP responses with structured error bodies.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class PooriaError(Exception):
    """Base class for all POORIA CMS domain errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "pooria_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        **details: Any,
    ):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"error": {"code": self.code, "message": self.message}}
        if self.details:
            payload["error"]["details"] = self.details
        return payload


class NotFoundError(PooriaError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(PooriaError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ValidationError(PooriaError):
    """Domain/business-rule validation error (HTTP 400).

    Distinct from Pydantic's request-schema validation, which is handled by the
    ``RequestValidationError`` handler and returns 422.
    """

    status_code = status.HTTP_400_BAD_REQUEST
    code = "validation_error"


class AuthenticationError(PooriaError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "authentication_required"


class AuthorizationError(PooriaError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class RateLimitError(PooriaError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limited"


class SetupRequiredError(PooriaError):
    status_code = status.HTTP_409_CONFLICT
    code = "setup_required"


def _error_response(payload: dict[str, Any], status_code: int) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload))


def register_exception_handlers(app: FastAPI) -> None:
    """Register consistent JSON error handlers on the application."""

    @app.exception_handler(PooriaError)
    async def _pooria_error_handler(_request: Request, exc: PooriaError) -> JSONResponse:
        return _error_response(exc.to_dict(), exc.status_code)

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        # Map bare HTTP exceptions into the same error envelope.
        code_map = {
            400: "bad_request",
            401: "authentication_required",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            409: "conflict",
            429: "rate_limited",
            500: "internal_error",
        }
        detail = exc.detail if isinstance(exc.detail, str) else "error"
        return _error_response(
            {"error": {"code": code_map.get(exc.status_code, "http_error"), "message": detail}},
            exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_response(
            {
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": exc.errors(),
                }
            },
            422,
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(_request: Request, exc: Exception) -> JSONResponse:
        # Log full traceback; return a generic message to avoid leaking internals.
        from app.core.logging import get_logger

        get_logger("app.errors").exception("Unhandled exception: %s", exc)
        return _error_response(
            {"error": {"code": "internal_error", "message": "An unexpected error occurred."}},
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
