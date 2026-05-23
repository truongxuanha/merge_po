# -*- coding: utf-8 -*-
"""Port: crawl 1 URL → ScrapedPage."""
from abc import ABC, abstractmethod

from domain.entities import ScrapedPage


class IWebScraper(ABC):
    @abstractmethod
    def fetch(self, url: str) -> ScrapedPage:
        """Tải URL, trích nội dung chính (text) + danh sách ảnh tuyệt đối.

        Lỗi mạng/parse phải được nuốt và trả ScrapedPage rỗng (is_empty=True),
        KHÔNG raise — để pipeline không vỡ khi 1 nguồn lỗi.
        """
        raise NotImplementedError
