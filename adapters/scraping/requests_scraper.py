# -*- coding: utf-8 -*-
"""Adapter: crawl 1 URL bằng requests + readability + BeautifulSoup."""
import logging
import re
from typing import List
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from readability import Document

from domain.entities import ScrapedPage
from ports.web_scraper import IWebScraper

log = logging.getLogger(__name__)

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Bỏ qua các URL ảnh là logo / icon / placeholder
_BAD_IMG_KEYWORDS = ("logo", "icon", "favicon", "placeholder", "blank", "loading", "spinner")


class RequestsScraper(IWebScraper):
    def __init__(self, timeout: float = 15.0, user_agent: str = _DEFAULT_UA):
        self._timeout = timeout
        self._headers = {
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "vi,en;q=0.9",
        }

    def fetch(self, url: str) -> ScrapedPage:
        try:
            resp = requests.get(url, headers=self._headers, timeout=self._timeout)
            resp.raise_for_status()
            if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
                resp.encoding = resp.apparent_encoding or "utf-8"
            html = resp.text
        except Exception as e:
            log.warning("Scrape FAIL %s: %s", url, e)
            return ScrapedPage(url=url)

        title = self._extract_title(html)
        text = self._extract_main_text(html)
        images = self._extract_images(html, base_url=url)

        return ScrapedPage(
            url=url,
            title=title,
            text=text,
            html=html,
            image_urls=images,
        )

    @staticmethod
    def _extract_title(html: str) -> str:
        try:
            soup = BeautifulSoup(html, "lxml")
            if soup.title and soup.title.string:
                return soup.title.string.strip()
            h1 = soup.find("h1")
            if h1:
                return h1.get_text(strip=True)
        except Exception:
            pass
        return ""

    @staticmethod
    def _extract_main_text(html: str) -> str:
        try:
            summary_html = Document(html).summary(html_partial=True)
            soup = BeautifulSoup(summary_html, "lxml")
            text = soup.get_text(" ", strip=True)
            text = re.sub(r"\s+", " ", text)
            return text
        except Exception:
            try:
                soup = BeautifulSoup(html, "lxml")
                for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
                    tag.decompose()
                return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
            except Exception:
                return ""

    @staticmethod
    def _extract_images(html: str, base_url: str) -> List[str]:
        try:
            soup = BeautifulSoup(html, "lxml")
        except Exception:
            return []
        seen = set()
        out: List[str] = []
        for img in soup.find_all("img"):
            src = (
                img.get("src")
                or img.get("data-src")
                or img.get("data-original")
                or img.get("data-lazy-src")
                or ""
            ).strip()
            if not src or src.startswith("data:"):
                continue
            abs_url = urljoin(base_url, src)
            if not abs_url.lower().startswith(("http://", "https://")):
                continue
            low = abs_url.lower()
            if any(k in low for k in _BAD_IMG_KEYWORDS):
                continue
            try:
                w = int(img.get("width") or 0)
                h = int(img.get("height") or 0)
            except (TypeError, ValueError):
                w = h = 0
            if (w and w < 100) or (h and h < 100):
                continue
            if abs_url in seen:
                continue
            seen.add(abs_url)
            out.append(abs_url)
        return out
