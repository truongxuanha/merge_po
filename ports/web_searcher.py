# -*- coding: utf-8 -*-
"""Port: tìm kiếm web → danh sách SearchHit."""
from abc import ABC, abstractmethod
from typing import List

from domain.entities import SearchHit


class IWebSearcher(ABC):
    @abstractmethod
    def search(self, query: str, n: int = 3) -> List[SearchHit]:
        """Trả tối đa `n` kết quả search. Lỗi → trả []."""
        raise NotImplementedError
