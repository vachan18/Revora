"""REVORA FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.metrics import router as metrics_router
from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.database import check_db_connection
from app.core.error_tracking import REQUEST_ID_HEADER, init_error_tracking, resolve_request_id, set_request_id
from app.core.exceptions import PayloadTooLargeError, register_exception_handlers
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

            base_dir = pathlib.Path(__file__).resolve().parent.parent  # noqa: ASYNC240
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


class DiffBodyLimitMiddleware:
    """Reject oversized diff-analysis bodies with a structured 413 before JSON parsing (Issue #106)."""

    # JSON envelope allowance on top of the diff_text byte budget
    _ENVELOPE_BYTES = 64 * 1024

    def __init__(self, app):
        self.app = app
        self.paths = {
            f"{settings.API_V1_STR}/reviews/analyze-diff",
            f"{settings.API_V1_STR}/reviews/scan-static",
        }

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"].rstrip("/") not in self.paths:
            await self.app(scope, receive, send)
            return

        limit = settings.MAX_DIFF_BYTES + self._ENVELOPE_BYTES
        content_length = dict(scope["headers"]).get(b"content-length")
        if content_length is not None:
            try:
                too_large = int(content_length) > limit
            except ValueError:
                too_large = False  # malformed header: fall through to the streamed count
            if too_large:
                await self._reject(scope, receive, send)
                return

        # Count streamed bytes too: chunked bodies or a lying Content-Length
        chunks, total = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > limit:
                await self._reject(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        body = b"".join(chunks)
        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)

    @staticmethod
    async def _reject(scope, receive, send):
        exc = PayloadTooLargeError(
            f"Diff request body exceeds the maximum allowed size of {settings.MAX_DIFF_BYTES} bytes."
        )
        response = JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )
        await response(scope, receive, send)


init_error_tracking("api")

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

# Diff body limit runs inside CORS so 413 responses still carry CORS headers
app.add_middleware(DiffBodyLimitMiddleware)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Propagate a validated X-Request-ID (or mint one) for log and error-report correlation."""
    request_id = resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
    set_request_id(request_id)
    try:
        response = await call_next(request)
    finally:
        set_request_id(None)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response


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
app.include_router(metrics_router)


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

