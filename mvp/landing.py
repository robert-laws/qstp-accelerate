"""Serve the same static homepage on Streamlit and GitHub Pages."""
from pathlib import Path

from starlette.requests import Request
from starlette.responses import RedirectResponse, FileResponse, HTMLResponse, PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

DOCS = Path(__file__).resolve().parent.parent / "docs"
HOSTED_APP = "https://mizan-ai-demo-rk5o.onrender.com/"
ASSET_TYPES = {".js", ".css", ".svg", ".jpg", ".woff2"}


class LandingPage:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.files = {"/style.css": DOCS / "style.css", "/site.js": DOCS / "site.js"}
        assets = DOCS / "assets"
        for path in assets.rglob("*"):
            relative = path.relative_to(DOCS)
            if (path.suffix in ASSET_TYPES and path.is_file()
                    and path.resolve().is_relative_to(assets)
                    and not any(part.startswith(".") for part in relative.parts)):
                self.files["/" + relative.as_posix()] = path

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http" and scope["method"] in {"GET", "HEAD"}:
            path = scope["path"]
            if path == "/":
                legacy = Request(scope).query_params.get("view")
                if legacy in {"audit", "sample", "deadlines"}:
                    return await RedirectResponse("./" + legacy)(scope, receive, send)
            # The Cloud host waits for a Streamlit session before displaying /.
            # Serve the static document separately inside that session.
            if path == "/index.html":
                # Relative links work on localhost and Community Cloud. The static
                # GitHub Pages build keeps its absolute links to the hosted app.
                page = (DOCS / "index.html").read_text(encoding="utf-8")
                page = page.replace(f'href="{HOSTED_APP}', 'href="./')
                response = HTMLResponse(page, headers={"Cache-Control": "no-cache"})
                return await response(scope, receive, send)
            if path in self.files:
                return await FileResponse(self.files[path])(scope, receive, send)
            if path.startswith("/assets/"):
                return await PlainTextResponse("Not found", status_code=404)(scope, receive, send)
        # Streamlit owns tool views, health checks, media, WebSockets and its own assets.
        return await self.app(scope, receive, send)
