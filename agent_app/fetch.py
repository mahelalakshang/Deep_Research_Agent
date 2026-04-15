from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from .config import settings


def _clean_text(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s


async def fetch_page_text(url: str) -> str | None:
    """
    Fetch a page and return readable text (best-effort).
    """
    timeout = httpx.Timeout(settings.http_timeout_seconds)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    }
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
        except Exception:
            return None

    ctype = resp.headers.get("content-type", "")
    if "text/html" not in ctype and "application/xhtml+xml" not in ctype and not ctype.startswith("text/"):
        return None

    html = resp.text
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    text = soup.get_text(" ", strip=True)
    text = _clean_text(text)
    if len(text) < 200:
        return None
    # Keep a cap so prompts don't explode
    return text[:8000]

