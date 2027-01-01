import ipaddress
import os
import socket
from urllib.parse import urlparse

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

app = FastAPI(title="Servidor Playwright", version="1.2.0")
API_KEY = os.getenv("API_KEY", "").strip()
MAX_HTML_CHARS = 3_000_000
NAVIGATION_TIMEOUT_MS = 30_000


class DownloadRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=2048)
    wait_until: str = Field(default="domcontentloaded", pattern="^(commit|domcontentloaded|load|networkidle)$")
    formato: str = Field(default="json", pattern="^(json|html)$")


def validate_public_url(url: str) -> str:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Use uma URL HTTP ou HTTPS válida.")
        if parsed.username or parsed.password:
            raise ValueError("URLs com usuário/senha não são permitidas.")
        host = parsed.hostname.rstrip(".").lower()
        if host in ("localhost", "localhost.localdomain") or host.endswith(".localhost"):
            raise ValueError("Endereço local não permitido.")
        port = parsed.port
        if port not in (None, 80, 443):
            raise ValueError("Somente portas HTTP/HTTPS padrão são permitidas.")
        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            records = socket.getaddrinfo(
                host,
                port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
            addresses = [ipaddress.ip_address(item[4][0]) for item in records]
        if not addresses or any(not address.is_global for address in addresses):
            raise ValueError("A URL aponta para um endereço IP não público.")
        return url
    except (ValueError, socket.gaierror) as exc:
        raise ValueError(str(exc) or "URL inválida.")


@app.get("/")
async def home():
    return {
        "servico": "Servidor Playwright",
        "uso": [
            "GET /baixar?url=https://exemplo.com",
            "GET /baixar?url=https://exemplo.com&formato=html",
            "POST /baixar com JSON",
        ],
        "documentacao": "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


async def baixar_pagina(url: str, wait_until: str, x_api_key: str):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API key inválida ou ausente.")

    try:
        validate_public_url(url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        context = await browser.new_context(ignore_https_errors=False)
        page = await context.new_page()

        async def guard_request(route):
            try:
                validate_public_url(route.request.url)
                await route.continue_()
            except Exception:
                await route.abort()

        await page.route("**/*", guard_request)
        try:
            response = await page.goto(url, wait_until=wait_until, timeout=NAVIGATION_TIMEOUT_MS)
            html = await page.content()
            if len(html) > MAX_HTML_CHARS:
                raise HTTPException(status_code=413, detail="HTML excede o limite de 3 milhões de caracteres.")
            return {
                "url_solicitada": url,
                "url_final": page.url,
                "titulo": await page.title(),
                "status_http": response.status if response else None,
                "html": html,
                "tamanho_caracteres": len(html),
            }
        except PlaywrightTimeoutError:
            raise HTTPException(status_code=504, detail="Tempo limite ao carregar a página (30 segundos).")
        finally:
            await context.close()
            await browser.close()


def formatar_resposta(resultado: dict, formato: str):
    if formato == "html":
        return HTMLResponse(
            content=resultado["html"],
            headers={"Content-Disposition": 'attachment; filename="pagina.html"'},
        )
    return resultado


@app.get("/baixar")
async def baixar_get(
    url: str = Query(..., min_length=8, max_length=2048),
    wait_until: str = Query(default="domcontentloaded", pattern="^(commit|domcontentloaded|load|networkidle)$"),
    formato: str = Query(default="json", pattern="^(json|html)$"),
    x_api_key: str = Header(default=""),
):
    resultado = await baixar_pagina(url, wait_until, x_api_key)
    return formatar_resposta(resultado, formato)


@app.post("/baixar")
async def baixar_post(data: DownloadRequest, x_api_key: str = Header(default="")):
    resultado = await baixar_pagina(data.url, data.wait_until, x_api_key)
    return formatar_resposta(resultado, data.formato)
