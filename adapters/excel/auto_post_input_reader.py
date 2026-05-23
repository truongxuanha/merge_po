# -*- coding: utf-8 -*-
"""
Adapter: đọc file Excel 2 cột (Tên SP | URL) cho module Auto Post.

Cấu trúc file:
    Hàng 1: tiêu đề (sẽ bỏ qua)
    Hàng 2+: Cột A = tên sản phẩm, Cột B = URL nguồn
"""
from typing import List, Tuple

from openpyxl import load_workbook

from ports.auto_post_input import IAutoPostInputReader


def _cell_str(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _is_valid_url(url: str) -> bool:
    u = url.lower()
    return u.startswith("http://") or u.startswith("https://")


class ExcelAutoPostInputReader(IAutoPostInputReader):
    """Đọc sheet đầu tiên, skip hàng 1 (tiêu đề), trả [(name, url), ...]."""

    def read(self, path: str) -> List[Tuple[str, str]]:
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb.worksheets[0]
            rows: List[Tuple[str, str]] = []
            for idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if idx == 1:
                    continue
                if not row:
                    continue
                name = _cell_str(row[0]) if len(row) >= 1 else ""
                url = _cell_str(row[1]) if len(row) >= 2 else ""
                if not name and not url:
                    continue
                if not name or not url:
                    continue
                if not _is_valid_url(url):
                    continue
                rows.append((name, url))
            return rows
        finally:
            wb.close()
