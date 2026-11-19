"""REVORA FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.database import check_db_connection
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.core.telemetry import telemetry_manager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Initializing REVORA backend application...")
    # Validate secret entropy and fail startup in non-dev environments if insecure
    settings.validate_environment_security()

    if (
        settings.AUTO_MIGRATE
        and settings.ENVIRONMENT != "test"
        and "memory" not in settings.DATABASE_URL
    ):
        try:
            import asyncio
            import pathlib

            from alembic.config import Config

            from alembic import command

            base_dir = pathlib.Path(__file__).resolve().parent.parent
            alembic_ini_path = base_dir / "alembic.ini"
            if alembic_ini_path.exists():
                logger.info("Executing automated database migrations (AUTO_MIGRATE=True)...")
                alembic_cfg = Config(str(alembic_ini_path))
                alembic_cfg.set_main_option("script_location", str(base_dir / "alembic"))
                await asyncio.to_thread(command.upgrade, alembic_cfg, "head")
                logger.info("Database schema migrations verified and up to date.")
        except Exception as exc:
            logger.error(f"AUTO_MIGRATE execution failed: {exc}", exc_info=True)

    db_ok = await check_db_connection()
    if db_ok:
        logger.info("Database connectivity verified.")
    else:
        logger.warning("Database connectivity check failed or initial state pending.")
    yield
    logger.info("Shutting down REVORA backend application...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Enterprise-grade AI-powered GitHub Pull Request Review and Security Intelligence Platform Backend.",
    version="0.1.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Exception handlers
register_exception_handlers(app)

# Observability and Telemetry
telemetry_manager.setup(app)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Enforce OWASP recommended security headers across all API responses."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response

# API Routers
app.include_router(api_v1_router, prefix=settings.API_V1_STR)


@app.get("/", include_in_schema=False)
async def root_redirect():
    """Redirect root path to interactive Swagger documentation."""
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,
    )

