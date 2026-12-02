import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Annotated, Optional, Union

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel, HttpUrl, StringConstraints, field_validator
from pydantic.json_schema import SkipJsonSchema


class LinkRequest(BaseModel):
    url: HttpUrl
    alias: Union[
        Annotated[str, StringConstraints(strict=True, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")],
        SkipJsonSchema[None],
    ] = None

    @field_validator("alias")
    @classmethod
    def reject_null_alias(cls, alias: Optional[str]) -> str:
        if alias is None:
            raise ValueError("Omit alias to generate a code automatically")
        return alias


class LinkCreated(BaseModel):
    code: str
    path: str


FORM = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>URL shortener</title>
<main><h1>URL shortener</h1>
<form><label for="url">Destination URL</label>
<input id="url" name="url" type="url" required>
<label for="alias">Custom alias (optional)</label>
<input id="alias" name="alias" type="text">
<button>Shorten</button></form>
<p id="result" aria-live="polite"></p></main>
<script>
const form = document.querySelector('form');
const result = document.querySelector('#result');
const button = form.querySelector('button');
form.onsubmit = async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  button.disabled = true;
  result.textContent = '';
  const url = form.elements.url.value;
  const alias = form.elements.alias.value;
  const payload = {url};
  if (alias !== '') payload.alias = alias;
  try {
    const response = await fetch('/api/links', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    if (response.status === 409) {
      result.textContent = 'That alias is already in use. Choose another or leave it blank.';
      return;
    }
    if (response.status === 422) {
      const {detail} = await response.json();
      if (Array.isArray(detail) && detail.some(error => error.loc?.[1] === 'alias')) {
        result.textContent = 'Use 1–64 ASCII letters, digits, hyphens, or underscores for the alias, or leave it blank.';
        return;
      }
    }
    if (!response.ok) throw new Error();
    const {path} = await response.json();
    const shortLink = document.createElement('a');
    shortLink.href = new URL(path, window.location.href).href;
    shortLink.textContent = shortLink.href;
    result.append('Short URL: ', shortLink, ' · Destination URL: ', url);
  } catch {
    result.textContent = 'Could not shorten this URL.';
  } finally {
    button.disabled = false;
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
        attempts = 1 if link.alias is not None else 5
        with closing(sqlite3.connect(database)) as connection, connection:
            for _ in range(attempts):
                code = link.alias if link.alias is not None else secrets.token_urlsafe(8)
                cursor = connection.execute(
                    "INSERT INTO links (code, url) VALUES (?, ?) ON CONFLICT(code) DO NOTHING",
                    (code, str(link.url)),
                )
                if cursor.rowcount:
                    return LinkCreated(code=code, path=request.url_for("redirect_link", code=code).path)
        if link.alias is not None:
            raise HTTPException(409, "Alias is already in use")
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
