"""Single-owner HTTPS gateway. TLS terminates at the hosting provider."""
import base64
import os
import secrets
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, Route
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.staticfiles import StaticFiles


def password():
    value = os.environ.pop("AGENT_PASSWORD", "")
    if len(value) < 24 or not value.isascii() or not value.isprintable() or value.strip() != value:
        raise SystemExit("Set AGENT_PASSWORD to a random 24+ character ASCII secret.")
    return value


async def health(request):
    return PlainTextResponse("ok")


def create_app(api, ui_dir, secret):
    expected = b"Basic " + base64.b64encode(("owner:" + secret).encode())

    @asynccontextmanager
    async def lifecycle(app):
        async with api.router.lifespan_context(api):
            yield

    site = Starlette(lifespan=lifecycle, routes=[
        Route("/healthz", health),
        Mount("/api", app=api),
        Mount("/", app=StaticFiles(directory=ui_dir, html=True)),
    ])

    async def protect(request, call_next):
        h = request.headers
        local = os.getenv("LOCAL_DOCKER_CHECK") == "1" and not os.getenv("RAILWAY_ENVIRONMENT_ID")
        if request.url.path == "/healthz" and request.method in ("GET", "HEAD"):
            return PlainTextResponse("ok")
        host = h.get("host", "")
        domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
        if local:
            origin = "http://" + host
        else:
            origin = "https://" + domain
            if not domain or host != domain or h.get("x-forwarded-proto") != "https":
                return PlainTextResponse("Use the configured HTTPS domain.", status_code=403)
        if (h.get("sec-fetch-site", "") not in ("", "none", "same-origin")
                or h.get("origin", origin) != origin
                or (request.method not in ("GET", "HEAD") and h.get("origin") != origin)):
            return PlainTextResponse("Cross-origin access blocked.", status_code=403)
        if not secrets.compare_digest(h.get("authorization", "").encode(), expected):
            return PlainTextResponse("Private app", status_code=401, headers={
                "WWW-Authenticate": 'Basic realm="AI Job Agent"', "Cache-Control": "no-store"})
        request.scope["headers"] = [(k, v) for k, v in request.scope["headers"]
                                    if k.lower() != b"authorization"]
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; frame-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        })
        return response

    site.add_middleware(BaseHTTPMiddleware, dispatch=protect)
    return site
