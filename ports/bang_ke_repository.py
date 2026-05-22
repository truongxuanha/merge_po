# -*- coding: utf-8 -*-
"""
Port: đọc/ghi Bảng kê (sheet Hacom chưa giao).
Use case gọi: get_existing_po_nos, append_items.
"""
from abc import ABC, abstractmethod
from typing import List, Set

from domain.entities import MergeItem, MergeResult


class IBangKeRepository(ABC):
    @abstractmethod
    def get_existing_po_nos(self, path: str) -> Set[str]:
        """Lấy tập Số PO đã có trong sheet."""
        pass

    @abstractmethod
    def append_items(
        self,
        source_path: str,
        out_path: str,
        items: List[MergeItem],
    ) -> MergeResult:
        """
        Đọc file source_path, thêm các item (bỏ qua nếu Số PO đã tồn tại),
        ghi ra out_path. Trả về MergeResult.
        """
        pass
