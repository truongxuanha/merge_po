# -*- coding: utf-8 -*-
"""Port: AI tổng hợp nội dung từ các nguồn → ProductDraft."""
from abc import ABC, abstractmethod
from typing import List

from domain.entities import ProductDraft, ScrapedPage


class IAIWriter(ABC):
    @abstractmethod
    def compose(self, name: str, pages: List[ScrapedPage]) -> ProductDraft:
        """Sinh bản thảo bài đăng cho sản phẩm `name` từ nội dung các `pages`.

        Phải set `name` vào draft.name. Có thể raise nếu AI fail hoàn toàn —
        use case sẽ catch và đánh dấu PostResult.failed.
        """
        raise NotImplementedError
