# -*- coding: utf-8 -*-
"""Port: đọc danh sách (tên SP, URL) từ file input."""
from abc import ABC, abstractmethod
from typing import List, Tuple


class IAutoPostInputReader(ABC):
    @abstractmethod
    def read(self, path: str) -> List[Tuple[str, str]]:
        """Trả list (name, url). Bỏ qua dòng trống / URL không hợp lệ."""
        raise NotImplementedError
