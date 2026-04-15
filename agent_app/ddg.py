from __future__ import annotations

from ddgs import DDGS

from .config import settings
from .research_models import Source


def ddg_search(query: str, max_results: int | None = None) -> list[Source]:
    mr = max_results or settings.ddg_max_results
    out: list[Source] = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=mr):
            title = (r.get("title") or "").strip()
            href = (r.get("href") or r.get("url") or "").strip()
            body = (r.get("body") or r.get("snippet") or "").strip()
            if not title or not href:
                continue
            try:
                out.append(Source(title=title, url=href, snippet=body or None))
            except Exception:
                # Skip malformed URLs
                continue
    return out

