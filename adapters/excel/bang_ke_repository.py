# -*- coding: utf-8 -*-
"""
Adapter: đọc/ghi Bảng kê Excel (sheet Hacom chưa giao).
"""
from typing import List, Set

import openpyxl

from domain.entities import MergeItem, MergeResult
from ports import IBangKeRepository

from .utils import cell_str

SHEET_MERGE = "Hacom chưa giao"


def _item_to_row(item: MergeItem) -> list:
    """Chuyển MergeItem thành list giá trị theo thứ tự cột Bảng kê."""
    return [
        "",
        item.item_code,
        "",
        item.po_no,
        "",
        "",
        "",
        "",
        "",
        "",
        item.pr_no,
        item.bo_phan,
        item.ten_hang,
        item.ma,
        item.thuong_hieu,
        item.ten_hoa_don,
        item.so_luong,
        item.dvt,
        item.don_gia,
        item.thanh_tien,
        item.ngay_giao,
        item.ngay_du_kien,
        item.nguoi_nhan,
    ]


class ExcelBangKeRepository(IBangKeRepository):
    def get_existing_po_nos(self, path: str) -> Set[str]:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        if SHEET_MERGE not in wb.sheetnames:
            wb.close()
            raise ValueError(f"Sheet '{SHEET_MERGE}' không tồn tại.")
        ws = wb[SHEET_MERGE]
        existing = set()
        for r in range(2, ws.max_row + 1):
            val = ws.cell(row=r, column=4).value
            if val is not None:
                po = cell_str(val).strip()
                if po:
                    existing.add(po)
        wb.close()
        return existing

    def append_items(
        self,
        source_path: str,
        out_path: str,
        items: List[MergeItem],
    ) -> MergeResult:
        existing_po_nos = self.get_existing_po_nos(source_path)
        added = 0
        skipped = 0
        skipped_po_nos = set()

        wb = openpyxl.load_workbook(source_path)
        if SHEET_MERGE not in wb.sheetnames:
            wb.close()
            raise ValueError(f"Sheet '{SHEET_MERGE}' không tồn tại.")
        ws = wb[SHEET_MERGE]
        next_row = ws.max_row + 1

        for item in items:
            po_no = cell_str(item.po_no).strip()
            if po_no and po_no in existing_po_nos:
                skipped += 1
                skipped_po_nos.add(po_no)
                continue
            row = _item_to_row(item)
            for col, val in enumerate(row, start=1):
                ws.cell(row=next_row, column=col, value=val)
            next_row += 1
            added += 1

        if added > 0:
            wb.save(out_path)
        wb.close()

        return MergeResult(
            added=added,
            skipped=skipped,
            skipped_po_nos=sorted(skipped_po_nos),
        )
