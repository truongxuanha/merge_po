# -*- coding: utf-8 -*-
"""Adapter: tìm kiếm web qua DuckDuckGo (không cần API key)."""
import logging
from typing import List

from domain.entities import SearchHit
from ports.web_searcher import IWebSearcher

log = logging.getLogger(__name__)


class DuckDuckGoSearcher(IWebSearcher):
    def __init__(self, region: str = "vn-vi", safesearch: str = "moderate"):
        self._region = region
        self._safesearch = safesearch

    def search(self, query: str, n: int = 3) -> List[SearchHit]:
        if not query:
            return []
        try:
            from ddgs import DDGS
        except ImportError:
            log.warning("ddgs not installed")
            return []

        try:
            with DDGS() as ddgs:
                raw = list(
                    ddgs.text(
                        query,
                        max_results=n,
                        region=self._region,
                        safesearch=self._safesearch,
                    )
                )
        except Exception as e:
            log.warning("DDG search FAIL for %r: %s", query, e)
            return []

        hits: List[SearchHit] = []
        for r in raw:
            url = r.get("href") or r.get("url") or ""
            if not url:
                continue
            hits.append(
                SearchHit(
                    url=url,
                    title=r.get("title", "") or "",
                    snippet=r.get("body", "") or "",
                )
            )
        return hits
