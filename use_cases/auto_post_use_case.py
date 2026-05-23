# -*- coding: utf-8 -*-
"""
Use case: research thông tin sản phẩm + ghi ra file Excel theo template Sapo.

Luồng cho mỗi dòng (Tên SP, URL):
    1. Crawl URL chính
    2. (Optional) Search thêm 1-2 nguồn phụ
    3. Gemini compose -> ProductDraft (theo style OKS)
    4. Thu thập tất cả draft thành công
    5. Ghi 1 file Excel chứa tất cả -> user download -> import vào Sapo

Lỗi 1 dòng KHÔNG làm crash cả batch.
"""
import logging
import time
from typing import List, Optional, Tuple

from domain.entities import (
    AutoPostBatchResult,
    AutoPostItemResult,
    ProductDraft,
    ScrapedPage,
)
from ports import (
    IAIWriter,
    IAutoPostInputReader,
    IImportTemplateWriter,
    IWebScraper,
    IWebSearcher,
)

log = logging.getLogger(__name__)


class AutoPostUseCase:
    def __init__(
        self,
        input_reader: IAutoPostInputReader,
        scraper: IWebScraper,
        searcher: Optional[IWebSearcher],
        ai_factory,                                  # callable(api_key) -> IAIWriter
        writer: IImportTemplateWriter,
        delay_between_items: float = 1.0,
    ):
        self._input_reader = input_reader
        self._scraper = scraper
        self._searcher = searcher
        self._ai_factory = ai_factory
        self._writer = writer
        self._delay = delay_between_items

    def execute(
        self,
        xlsx_path: str,
        out_path: str,
        gemini_api_key: str,
        do_search: bool = True,
        max_extra_sources: int = 2,
    ) -> AutoPostBatchResult:
        if not gemini_api_key:
            raise ValueError("Thiếu Gemini API Key.")

        ai: IAIWriter = self._ai_factory(gemini_api_key)
        rows = self._input_reader.read(xlsx_path)

        results: List[AutoPostItemResult] = []
        drafts_ok: List[ProductDraft] = []

        for idx, (name, url) in enumerate(rows, start=1):
            log.info("[%d/%d] Processing %r", idx, len(rows), name)
            draft, item = self._process_one(name, url, do_search, max_extra_sources, ai)
            results.append(item)
            if draft is not None:
                drafts_ok.append(draft)

            if idx < len(rows) and self._delay > 0:
                time.sleep(self._delay)

        if drafts_ok:
            n = self._writer.write(drafts_ok, out_path)
            log.info("Wrote %d products to %s", n, out_path)

        success = sum(1 for r in results if r.status == "success")
        failed = len(results) - success
        return AutoPostBatchResult(
            total=len(results),
            success=success,
            failed=failed,
            output_filename=out_path if drafts_ok else "",
            items=results,
        )

    # ------------- internals -------------

    def _process_one(
        self,
        name: str,
        url: str,
        do_search: bool,
        max_extra_sources: int,
        ai: IAIWriter,
    ) -> Tuple[Optional[ProductDraft], AutoPostItemResult]:
        try:
            pages = self._collect_pages(name, url, do_search, max_extra_sources)
            if not pages or all(p.is_empty for p in pages):
                return None, AutoPostItemResult(
                    name=name,
                    source_url=url,
                    status="failed",
                    error="Không lấy được nội dung từ URL nguồn nào.",
                )

            try:
                draft = ai.compose(name, pages)
            except Exception as e:
                log.exception("AI compose fail for %r", name)
                return None, AutoPostItemResult(
                    name=name,
                    source_url=url,
                    status="failed",
                    error=f"Gemini lỗi: {e}",
                )

            if not draft.title and not draft.description_html:
                return None, AutoPostItemResult(
                    name=name,
                    source_url=url,
                    status="failed",
                    error="AI không sinh được nội dung.",
                )

            return draft, AutoPostItemResult(
                name=name,
                source_url=url,
                status="success",
                title=draft.title or name,
                image_count=len(draft.image_urls),
            )

        except Exception as e:
            log.exception("Unexpected error for %r", name)
            return None, AutoPostItemResult(
                name=name,
                source_url=url,
                status="failed",
                error=f"Lỗi không xác định: {e}",
            )

    def _collect_pages(
        self,
        name: str,
        url: str,
        do_search: bool,
        max_extra: int,
    ) -> List[ScrapedPage]:
        pages: List[ScrapedPage] = []

        main = self._scraper.fetch(url)
        pages.append(main)

        if not do_search or not self._searcher or max_extra <= 0:
            return pages

        try:
            hits = self._searcher.search(
                f"{name} thông số kỹ thuật",
                n=max_extra,
            )
        except Exception as e:
            log.warning("Searcher fail for %r: %s", name, e)
            hits = []

        for h in hits[:max_extra]:
            if not h.url or h.url == url:
                continue
            extra = self._scraper.fetch(h.url)
            if not extra.is_empty:
                pages.append(extra)

        return pages
