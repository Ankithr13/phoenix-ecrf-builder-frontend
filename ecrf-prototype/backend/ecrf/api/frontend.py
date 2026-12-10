"""Serve the built frontend from the API's own server.

For hosts that run one process, such as Railway, so the pages and /api share
one domain and the session cookie needs no cross-site settings. In local
development Vite serves the pages, and in the three-service layout nginx
does; neither sets ECRF_FRONTEND_DIST, so this is never mounted there.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount(app: FastAPI, dist: Path) -> None:
    """Call after every API router is included: the catch-all below must not
    shadow an API route."""
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"ECRF_FRONTEND_DIST is set, but {index} does not exist. "
                           "Run `npm run build` in ecrf-prototype/frontend first.")
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        # An unknown API path is a 404, never the sign-in page.
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        file = (dist / path).resolve()
        if path and file.is_file() and file.is_relative_to(dist):
            return _index(file) if file == index else FileResponse(file)
        # Every other path is a page of the single-page app, such as
        # /site/s/1/patients/BGH-001 opened from a bookmark.
        return _index(index)


def _index(index: Path) -> FileResponse:
    """index.html names the hashed bundles of the current build, so the
    browser must check for a fresh copy after every deploy. The bundles under
    /assets never change and may be cached as long as the browser likes."""
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
