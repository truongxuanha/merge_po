# -*- coding: utf-8 -*-
import os
import re
from typing import List, Tuple

from domain.entities import MergeItem
from ports import IPOReader

from .utils import cell_str, to_num, parse_thuong_hieu

# Chỉ chấp nhận file có Số PO hợp lệ (PO thật), tránh nhầm file Bảng kê
PO_NO_PATTERN = re.compile(r"^(POS|PUR-)[A-Za-z0-9\-]+$", re.IGNORECASE)


def _is_valid_po_file(po_no: str) -> bool:
    """File PO hợp lệ phải có Số PO rõ (vd: POS260313033, PUR-20260130-01). File Bảng kê không có ô 'PO No:' ở đầu nên po_no rỗng hoặc không đúng format."""
    p = (po_no or "").strip()
    return bool(p and PO_NO_PATTERN.match(p))


class ExcelPOReader(IPOReader):
    """Đọc file PO .xls / .xlsx bằng xlrd và openpyxl."""

    def read(self, path: str) -> Tuple[str, str, List[MergeItem]]:
        path = os.path.abspath(path.strip())
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Không tìm thấy file: {path}")
        ext = os.path.splitext(path)[1].lower()
        if ext == ".xls":
            return self._read_xls(path)
        if ext == ".xlsx":
            return self._read_xlsx(path)
        raise ValueError(f"Chỉ hỗ trợ .xls và .xlsx: {path}")

    def _read_xls(self, path: str) -> Tuple[str, str, List[MergeItem]]:
        import xlrd
        wb = xlrd.open_workbook(path)
        sh = wb.sheet_by_index(0)
        po_no, po_date, header_row = self._find_po_meta_xls(sh)
        if header_row is None:
            return po_no, po_date, []
        items = []
        for r in range(header_row + 1, sh.nrows):
            c3 = cell_str(sh.cell_value(r, 3))
            if "Currency" in c3 or "Grand Total" in c3 or "总金额" in c3:
                break
            c0, c1 = sh.cell_value(r, 0), sh.cell_value(r, 1)
            if not (to_num(c0) is not None or cell_str(c1)):
                break
            if not cell_str(c1):
                continue
            desc = cell_str(sh.cell_value(r, 2))
            spec = cell_str(sh.cell_value(r, 4))
            thuong_hieu = parse_thuong_hieu(spec) or parse_thuong_hieu(desc)
            items.append(MergeItem(
                item_code=cell_str(c1),
                po_no=po_no,
                pr_no=cell_str(sh.cell_value(r, 13)),
                bo_phan=cell_str(sh.cell_value(r, 16)),
                ten_hang=desc,
                ma=spec,
                thuong_hieu=thuong_hieu,
                ten_hoa_don=spec if spec else desc,
                so_luong=to_num(sh.cell_value(r, 6)),
                dvt=cell_str(sh.cell_value(r, 7)),
                don_gia=to_num(sh.cell_value(r, 8)),
                thanh_tien=to_num(sh.cell_value(r, 9)),
                ngay_giao="",
                ngay_du_kien=cell_str(sh.cell_value(r, 15)),
                nguoi_nhan="",
            ))
        if not _is_valid_po_file(po_no):
            return po_no, po_date, []
        return po_no, po_date, items

    def _find_po_meta_xls(self, sh):
        po_no = po_date = ""
        header_row = None
        for r in range(min(10, sh.nrows)):
            for c in range(min(15, sh.ncols)):
                val = cell_str(sh.cell_value(r, c))
                if ("PO No" in val or "PO No:" in val) and not po_no:
                    for k in [2, 1]:
                        if c + k < sh.ncols:
                            v = cell_str(sh.cell_value(r, c + k))
                            if v and v != ":" and len(v) > 3:
                                po_no = v
                                break
                if "PO Date" in val and not po_date:
                    for k in [2, 1]:
                        if c + k < sh.ncols:
                            v = cell_str(sh.cell_value(r, c + k))
                            if v and "/" in v:
                                po_date = v
                                break
        for r in range(sh.nrows):
            c0 = cell_str(sh.cell_value(r, 0))
            c1 = cell_str(sh.cell_value(r, 1))
            if "No." in c0 or "Item Code" in c1 or "物料编码" in c1:
                header_row = r
                break
        return po_no, po_date, header_row

    def _read_xlsx(self, path: str) -> Tuple[str, str, List[MergeItem]]:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sh = wb.active
        po_no, po_date, header_row = self._find_po_meta_xlsx(sh)
        if header_row is None:
            wb.close()
            return po_no, po_date, []
        items = []
        for r in range(header_row + 1, sh.max_row + 1):
            c3 = cell_str(sh.cell(r, 4).value)
            if "Currency" in c3 or "Grand Total" in c3 or "总金额" in c3:
                break
            c0, c1 = sh.cell(r, 1).value, sh.cell(r, 2).value
            if not (to_num(c0) is not None or cell_str(c1)):
                break
            if not cell_str(c1):
                continue
            desc = cell_str(sh.cell(r, 3).value)
            spec = cell_str(sh.cell(r, 5).value)
            thuong_hieu = parse_thuong_hieu(spec) or parse_thuong_hieu(desc)
            dept = cell_str(sh.cell(r, 17).value) if sh.max_column >= 17 else ""
            items.append(MergeItem(
                item_code=cell_str(c1),
                po_no=po_no,
                pr_no=cell_str(sh.cell(r, 14).value),
                bo_phan=dept,
                ten_hang=desc,
                ma=spec,
                thuong_hieu=thuong_hieu,
                ten_hoa_don=spec if spec else desc,
                so_luong=to_num(sh.cell(r, 7).value),
                dvt=cell_str(sh.cell(r, 8).value),
                don_gia=to_num(sh.cell(r, 9).value),
                thanh_tien=to_num(sh.cell(r, 10).value),
                ngay_giao="",
                ngay_du_kien=cell_str(sh.cell(r, 16).value),
                nguoi_nhan="",
            ))
        wb.close()
        if not _is_valid_po_file(po_no):
            return po_no, po_date, []
        return po_no, po_date, items

    def _find_po_meta_xlsx(self, sh):
        po_no = po_date = ""
        header_row = None
        for r in range(1, min(11, sh.max_row + 1)):
            for c in range(1, min(16, sh.max_column + 1)):
                val = cell_str(sh.cell(r, c).value)
                if ("PO No" in val or "PO No:" in val) and not po_no:
                    for k in [2, 1]:
                        if c + k <= sh.max_column:
                            v = cell_str(sh.cell(r, c + k).value)
                            if v and v != ":" and len(v) > 3:
                                po_no = v
                                break
                if "PO Date" in val and not po_date:
                    for k in [2, 1]:
                        if c + k <= sh.max_column:
                            v = cell_str(sh.cell(r, c + k).value)
                            if v and "/" in v:
                                po_date = v
                                break
        for r in range(1, sh.max_row + 1):
            c0 = cell_str(sh.cell(r, 1).value)
            c1 = cell_str(sh.cell(r, 2).value)
            if "No." in c0 or "Item Code" in c1 or "物料编码" in c1:
                header_row = r
                break
        return po_no, po_date, header_row
