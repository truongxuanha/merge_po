# -*- coding: utf-8 -*-
"""
Port: đọc file PO, trả về Số PO và danh sách MergeItem.
Use case phụ thuộc vào interface này, adapter (Excel) implement.
"""
from abc import ABC, abstractmethod
from typing import List, Tuple

from domain.entities import MergeItem


class IPOReader(ABC):
    @abstractmethod
    def read(self, path: str) -> Tuple[str, str, List[MergeItem]]:
        """
        Đọc file PO tại path.
        Returns:
            (po_no, po_date, list[MergeItem])
        """
        pass
