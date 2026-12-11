"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.router import api_router
from app.core.config import settings
from app.web.proxy import router as web_api_router
from app.web.router import router as web_router
from app.web.templates import templates

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "web" / "static"

_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "object-src 'none'"
)

# Swagger UI / ReDoc CDN'dan yuklanadi, shuning uchun ularga CSP qo'llanmaydi.
_CSP_EXEMPT = ("/docs", "/redoc", "/openapi.json")
_API_PREFIXES = ("/api", "/web/api", "/static", "/health", "/ready")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup / shutdown hooks."""
    # Bitta umumiy HTTP klient: web qatlami API'ga shu orqali murojaat qiladi.
    app.state.api_client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://taskflow.internal",
        timeout=httpx.Timeout(10.0),
    )
    try:
        yield
    finally:
        await app.state.api_client.aclose()


app = FastAPI(
    title=settings.APP_NAME,
    version=__version__,
    description=(
        "Vazifalar boshqaruvi uchun REST API: JWT autentifikatsiya, "
        "rolga asoslangan ruxsatlar (user/admin)."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(api_router)
app.include_router(web_router)
app.include_router(web_api_router)


def _site_base(request: Request) -> str:
    """Saytning to'liq manzili (Render'da `--proxy-headers` bilan to'g'ri keladi)."""
    return str(request.base_url).rstrip("/")


@app.get("/robots.txt", include_in_schema=False)
async def robots_txt(request: Request) -> PlainTextResponse:
    """Qidiruv botlari uchun qoidalar va sitemap manzili."""
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "\n"
        "# Shaxsiy sahifalar va API indekslanmaydi\n"
        "Disallow: /api/\n"
        "Disallow: /web/api/\n"
        "Disallow: /admin/\n"
        "Disallow: /dashboard\n"
        "Disallow: /board\n"
        "\n"
        f"Sitemap: {_site_base(request)}/sitemap.xml\n"
    )
    return PlainTextResponse(body, headers={"Cache-Control": "public, max-age=3600"})


@app.get("/sitemap.xml", include_in_schema=False)
async def sitemap_xml(request: Request) -> Response:
    """Ommaviy sahifalar ro'yxati (login talab qilmaydiganlar)."""
    base = _site_base(request)
    pages = ("/", "/login", "/portfolio", "/docs")
    urls = "".join(f"  <url><loc>{base}{page}</loc></url>\n" for page in pages)
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}"
        "</urlset>\n"
    )
    return Response(
        content=body,
        media_type="application/xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Xavfsizlik sarlavhalari va sezgir sahifalar uchun cache taqiqi."""
    response = await call_next(request)

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=(), payment=()",
    )

    path = request.url.path
    if not path.startswith(_CSP_EXEMPT):
        response.headers.setdefault("Content-Security-Policy", _CSP)

    if path.startswith(("/dashboard", "/board", "/admin", "/login", "/register", "/web/api")):
        response.headers.setdefault("Cache-Control", "no-store")

    return response


@app.exception_handler(StarletteHTTPException)
async def html_404_handler(request: Request, exc: StarletteHTTPException):
    """Brauzer uchun chiroyli 404; API uchun standart JSON javob."""
    path = request.url.path
    if exc.status_code == 404 and not path.startswith(_API_PREFIXES):
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context={
                "code": 404,
                "title": "Sahifa topilmadi",
                "message": "Siz izlagan sahifa mavjud emas yoki ko'chirilgan bo'lishi mumkin.",
            },
            status_code=404,
        )
    return await http_exception_handler(request, exc)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Kutilmagan xatoni yashirib, foydalanuvchiga umumiy xabar qaytaradi."""
    if request.url.path.startswith(_API_PREFIXES):
        return JSONResponse(
            status_code=500,
            content={"detail": "Ichki server xatosi"},
        )
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={
            "code": 500,
            "title": "Server xatosi",
            "message": "Kutilmagan xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring.",
        },
        status_code=500,
    )
