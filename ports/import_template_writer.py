# -*- coding: utf-8 -*-
"""Port: ghi danh sách ProductDraft ra file Excel theo template import của Sapo."""
from abc import ABC, abstractmethod
from typing import List

from domain.entities import ProductDraft


class IImportTemplateWriter(ABC):
    @abstractmethod
    def write(self, drafts: List[ProductDraft], out_path: str) -> int:
        """Ghi `drafts` vào file Excel ở `out_path`. Trả về số sản phẩm đã ghi."""
        raise NotImplementedError
