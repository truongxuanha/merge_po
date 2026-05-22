# -*- coding: utf-8 -*-
"""
Use case: Merge danh sách file PO vào file Bảng kê.
Chỉ phụ thuộc ports (interfaces), không phụ thuộc Flask hay Excel cụ thể.
"""
from typing import List

from domain.entities import MergeItem, MergeResult
from ports import IPOReader, IBangKeRepository


class MergePoUseCase:
    def __init__(self, po_reader: IPOReader, bang_ke_repo: IBangKeRepository):
        self._po_reader = po_reader
        self._bang_ke_repo = bang_ke_repo

    def execute(
        self,
        bang_ke_path: str,
        po_paths: List[str],
        out_path: str,
    ) -> MergeResult:
        """
        Đọc tất cả PO từ po_paths, gộp items; ghi vào Bảng kê (bỏ qua Số PO đã tồn tại).
        Returns MergeResult. Không ghi file nếu added == 0.
        """
        all_items: List[MergeItem] = []
        warning_files: List[str] = []
        for path in po_paths:
            try:
                po_no, _po_date, items = self._po_reader.read(path)
                if items:
                    all_items.extend(items)
                else:
                    warning_files.append(path)
            except Exception:
                warning_files.append(path)

        if not all_items:
            return MergeResult(added=0, skipped=0, skipped_po_nos=[], warning_files=warning_files)

        result = self._bang_ke_repo.append_items(bang_ke_path, out_path, all_items)
        result.warning_files = warning_files
        return result
