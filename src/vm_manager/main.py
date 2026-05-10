"""
FastAPI application factory.

Creates and configures the FastAPI app with:
- Lifespan management (DB init/cleanup)
- Router registration
- Middleware registration
- Exception handler registration
- OpenAPI documentation metadata
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from vm_manager.core.config import get_settings
from vm_manager.core.logging import setup_logging
from vm_manager.core.middleware import register_exception_handlers, register_middleware
from vm_manager.db.session import create_tables, dispose_engine
from vm_manager.domains.vms.router import router as vm_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown."""
    settings = get_settings()
    setup_logging(settings.LOG_LEVEL)

    # Startup: create database tables
    await create_tables()

    yield

    # Shutdown: clean up database connections
    await dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "REST API for managing virtual machine lifecycle operations. "
            "Features a plug-and-play cloud provider architecture that supports "
            "OpenStack, AWS, and other providers via the Adapter pattern."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Register middleware (request ID, auth)
    register_middleware(app)

    # Register exception handlers (domain exceptions → HTTP responses)
    register_exception_handlers(app)

    # Register routers
    app.include_router(vm_router)

    # Custom OpenAPI schema to include API Key authentication in Swagger UI
    from typing import Any

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        openapi_schema = get_openapi(
            title=settings.APP_NAME,
            version=settings.APP_VERSION,
            description=app.description,
            routes=app.routes,
        )
        openapi_schema["components"]["securitySchemes"] = {
            "ApiKeyAuth": {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key",
            }
        }
        for path in openapi_schema["paths"]:
            if path != "/api/v1/health":
                for method in openapi_schema["paths"][path]:
                    openapi_schema["paths"][path][method]["security"] = [{"ApiKeyAuth": []}]
        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]

    return app


# Application instance (used by uvicorn)
app = create_app()
