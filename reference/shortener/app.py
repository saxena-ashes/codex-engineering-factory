import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel, HttpUrl


class LinkRequest(BaseModel):
    url: HttpUrl


class LinkCreated(BaseModel):
    code: str
    path: str


FORM = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>URL shortener</title>
<main><h1>URL shortener</h1>
<form><label for="url">Destination URL</label>
<input id="url" name="url" type="url" required>
<button>Shorten</button></form>
<p aria-live="polite"><a id="result"></a></p></main>
<script>
const form = document.querySelector('form');
const result = document.querySelector('#result');
form.onsubmit = async (event) => {
  event.preventDefault();
  result.removeAttribute('href');
  result.textContent = '';
  try {
    const response = await fetch('/api/links', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({url: form.elements.url.value})
    });
    if (!response.ok) throw new Error();
    const {path} = await response.json();
    result.href = path;
    result.textContent = result.href;
  } catch {
    result.textContent = 'Could not shorten this URL.';
  }
};
</script></html>"""


def create_app(database: Optional[Path] = None) -> FastAPI:
    database = database or Path(os.environ.get("SHORTENER_DB", "links.sqlite3"))

    @asynccontextmanager
    async def lifespan(application):
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS links (code TEXT PRIMARY KEY, url TEXT NOT NULL)"
            )
        yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index():
        return FORM

    @app.post("/api/links", status_code=201, response_model=LinkCreated)
    def create_link(link: LinkRequest, request: Request):
        with closing(sqlite3.connect(database)) as connection, connection:
            for _ in range(5):
                code = secrets.token_urlsafe(8)
                cursor = connection.execute(
                    "INSERT INTO links (code, url) VALUES (?, ?) ON CONFLICT(code) DO NOTHING",
                    (code, str(link.url)),
                )
                if cursor.rowcount:
                    return LinkCreated(code=code, path=request.url_for("redirect_link", code=code).path)
        raise HTTPException(503, "Could not allocate a short link")

    @app.get("/r/{code}", name="redirect_link")
    def redirect_link(code: str):
        with closing(sqlite3.connect(database)) as connection:
            row = connection.execute("SELECT url FROM links WHERE code = ?", (code,)).fetchone()
        if row is None:
            return PlainTextResponse("Not Found", status_code=404)
        return RedirectResponse(row[0], status_code=302)

    return app


app = create_app()
