from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.errors import DomainError
from app.core.subscribers import register_subscribers
from app.core.swagger_ui import STATIC_URL, render_swagger_ui
from app.modules.cabinets.router import router as cabinets_router

API_PREFIX = "/api/v1"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Funnel Platform",
        version="0.1.0",
        # Swagger UI is served from this app: the demo network cannot reach cdn.jsdelivr.net.
        docs_url=None,
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json",
    )

    app.mount(STATIC_URL, StaticFiles(directory=STATIC_DIR), name="static")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status, content={"detail": exc.detail, "code": exc.code}
        )

    app.include_router(cabinets_router, prefix=API_PREFIX)
    register_subscribers()

    @app.get(f"{API_PREFIX}/docs", include_in_schema=False, response_class=HTMLResponse)
    async def api_docs() -> str:
        return render_swagger_ui(title=app.title, openapi_url=f"{API_PREFIX}/openapi.json")

    @app.get("/docs", include_in_schema=False)
    async def legacy_docs_redirect() -> RedirectResponse:
        """FastAPI's default path, kept as a shortcut."""
        return RedirectResponse(url=f"{API_PREFIX}/docs")

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
