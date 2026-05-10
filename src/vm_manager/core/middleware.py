"""
Middleware for cross-cutting concerns.

- Request ID generation and propagation
- API Key authentication (placeholder — JWT/OAuth2 on the roadmap)
- Global exception handling (domain exceptions → structured JSON errors)
"""

import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

from vm_manager.core.config import get_settings
from vm_manager.core.exceptions import (
    InvalidRequestError,
    InvalidStateTransitionError,
    ProviderError,
    VMManagerError,
    VMNotFoundError,
)
from vm_manager.core.logging import get_logger

logger = get_logger(__name__)

# Paths that skip authentication
AUTH_EXEMPT_PATHS = {"/api/v1/health", "/docs", "/redoc", "/openapi.json"}


def register_middleware(app: FastAPI) -> None:
    """Register all middleware on the FastAPI application."""

    @app.middleware("http")
    async def request_id_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Attach a unique request ID to every request/response."""
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id

        start_time = time.monotonic()
        response: Response = await call_next(request)
        duration_ms = (time.monotonic() - start_time) * 1000

        response.headers["X-Request-ID"] = request_id

        logger.info(
            "request_completed",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
        )

        return response

    @app.middleware("http")
    async def auth_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Validate API key from X-API-Key header.

        This is a placeholder for proper authentication. In production,
        replace this with JWT/OAuth2 token validation.

        # TODO: Replace with JWT/OAuth2 authentication
        """
        # Read from app.state if available (allows test overrides),
        # otherwise fall back to get_settings()
        settings = getattr(request.app.state, "settings", None) or get_settings()

        # Skip auth for exempt paths (health check, docs)
        if request.url.path in AUTH_EXEMPT_PATHS:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        if not api_key or api_key != settings.API_KEY:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "error": "unauthorized",
                    "message": "Invalid or missing API key",
                    "detail": "Provide a valid API key in the X-API-Key header",
                },
            )

        return await call_next(request)


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers for domain exceptions."""

    @app.exception_handler(VMNotFoundError)
    async def vm_not_found_handler(request: Request, exc: VMNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": "vm_not_found",
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(InvalidStateTransitionError)
    async def invalid_transition_handler(
        request: Request, exc: InvalidStateTransitionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": "invalid_state_transition",
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(InvalidRequestError)
    async def invalid_request_handler(
        request: Request, exc: InvalidRequestError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "error": "invalid_request",
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(ProviderError)
    async def provider_error_handler(request: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={
                "error": "provider_error",
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(VMManagerError)
    async def generic_domain_error_handler(
        request: Request, exc: VMManagerError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "internal_error",
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_exception",
            error=str(exc),
            error_type=type(exc).__name__,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "internal_error",
                "message": "An unexpected error occurred",
                "detail": str(exc) if get_settings().ENVIRONMENT == "development" else None,
            },
        )
