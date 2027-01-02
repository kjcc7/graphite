"""Wejście z internetu: wyłącznie strona pracownika, na osobnym porcie 127.0.0.1:8001.

Ten port (a nie 8000) wystawia się przez HTTPS, np. `tailscale funnel --bg 8001`.
Panel administratora i jego API nie istnieją tu w ogóle, nawet z poprawnym hasłem.
"""
from __future__ import annotations

from starlette.responses import PlainTextResponse, RedirectResponse

from .main import app as full_app

ALLOWED = {
    "/moje": "GET", "/api/moje/godziny": "GET",
    "/api/moje/login": "POST", "/api/moje/logout": "POST",
    "/static/moje.js": "GET", "/static/tailwind.css": "GET",
    "/static/logo.png": "GET", "/static/icon.png": "GET",
}


async def app(scope, receive, send):
    if scope["type"] != "http":
        return
    path, method = scope["path"], scope["method"]
    if path == "/" and method == "GET":
        response = RedirectResponse("/moje")
    elif ALLOWED.get(path) == method:
        response = full_app
    else:
        response = PlainTextResponse("Nie ma takiej strony", 404)
    await response(scope, receive, send)
