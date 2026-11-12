"""Application factory: the API plus the static PWA on one origin."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response, status
from fastapi.responses import FileResponse

from flashcards.api.routes import router
from flashcards.config import Settings, load_settings
from flashcards.db.session import make_engine, make_session_factory

mimetypes.add_type("application/manifest+json", ".webmanifest")

_NO_CACHE = "no-cache"
_IMMUTABLE = "public, max-age=31536000, immutable"


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or load_settings()
    app = FastAPI(title="Flashcards", version="1")
    engine = make_engine(resolved.db_path)
    app.state.settings = resolved
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.include_router(router)
    _mount_frontend(app, resolved.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> Response:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown API route")

        root = dist.resolve()
        index = root / "index.html"
        if not index.is_file():
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "The frontend is not built. Run: make build",
            )

        candidate = (root / path).resolve()
        if path and candidate.is_relative_to(root) and candidate.is_file():
            # Vite fingerprints everything in assets/. Other files keep stable names
            # and must revalidate, or the service worker could never update.
            cache = _IMMUTABLE if candidate.parent == root / "assets" else _NO_CACHE
            return FileResponse(candidate, headers={"Cache-Control": cache})

        # Client-side routes all resolve to the app shell.
        return FileResponse(index, headers={"Cache-Control": _NO_CACHE})
