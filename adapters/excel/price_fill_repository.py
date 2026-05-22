# -*- coding: utf-8 -*-
"""
Adapter Excel cho Price Fill:
  - Quét 3 sheet HACOM, FDI, DONG VANG trong file Bảng kê (bang_ke_top).
  - Với mỗi Mã vật tư ở Sheet1 của file output, điền Đơn giá mua (cột J)
    và Đơn Giá (cột K) bằng giá của bản ghi có Ngày giao hàng GẦN NHẤT.
  - Tô đỏ nếu giá ở ngày mới nhất thấp hơn max giá ở các ngày cũ hơn.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Font, PatternFill

from ports.price_fill_repository import IPriceFillRepository, PriceFillResult

# --------------------------------------------------------------------------- #
# Cấu hình cột (1-indexed)
# --------------------------------------------------------------------------- #
SHEET_HACOM = "HACOM"
SHEET_FDI = "FDI"
SHEET_DONG_VANG = "DONG VANG"

SOURCE_CONFIGS: Dict[str, dict] = {
    SHEET_HACOM: {
        "ma_cols": (4,),         # D
        "hd_col": 17,            # Q - "Hoá đơn đầu vào"
        "ten_hd_col": 20,        # T - "Tên xuất hoá đơn"
        "mua_col": 18,           # R - "Đơn giá mua"
        "ban_col": 23,           # W - "Đơn Giá"
        "ngay_col": 26,          # Z - "Ngày giao hàng"
    },
    SHEET_FDI: {
        "ma_cols": (13, 3),      # M (chính), C (fallback)
        "hd_col": 16,            # P - "Hoá đơn đầu vào"
        "ten_hd_col": 20,        # T - "Tên xuất hoá đơn"
        "mua_col": 17,           # Q - "Đơn giá thực"
        "ban_col": 23,           # W - "Đơn Giá"
        "ngay_col": 27,          # AA - "Ngày giao hàng"
    },
    SHEET_DONG_VANG: {
        "ma_cols": (5,),         # E
        "hd_col": 10,            # J - "Hoá đơn đầu vào"
        "ten_hd_col": 14,        # N - "Tên xuất hoá đơn"
        "mua_col": 11,           # K - "Đơn giá thực"
        "ban_col": 26,           # Z - "Đơn Giá"
        "ngay_col": 29,          # AC - "Ngày giao hàng"
    },
}

OUT_SHEET_NAME = "Sheet1"
OUT_HEADER_ROW = 1
OUT_MA_COL = 6           # F - Material
OUT_TEN_HD_COL = 8       # H - Tên xuất hoá đơn
OUT_HD_COL = 9           # I - Hoá đơn đầu vào
OUT_MUA_COL = 10         # J - Đơn giá mua
OUT_BAN_COL = 11         # K - Đơn Giá

# Excel "Light Red Fill with Dark Red Text" style.
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
RED_FONT = Font(color="9C0006", bold=True)
RED_FILL_RGB = "00FFC7CE"

_DATE_RE = re.compile(r"(\d{1,2})\s*[/\-]\s*(\d{1,2})\s*[/\-]\s*(\d{2,4})")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _parse_date(v) -> Optional[date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    if not s:
        return None
    m = _DATE_RE.search(s)
    if not m:
        return None
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 100:
        y += 2000
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _to_num(v) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _norm_key(v) -> str:
    if v is None:
        return ""
    return str(v).strip().upper()


def _read_ma(ws, r: int, ma_cols: Tuple[int, ...]) -> str:
    for c in ma_cols:
        v = ws.cell(r, c).value
        if v is None:
            continue
        s = str(v).strip()
        if s:
            return s.upper()
    return ""


# --------------------------------------------------------------------------- #
# Domain nội bộ
# --------------------------------------------------------------------------- #
def _clean_str(v) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


@dataclass
class _Record:
    ngay: Optional[date]
    mua: Optional[float]
    ban: Optional[float]
    ten_hd: Optional[str]
    hd_dau_vao: Optional[str]
    sheet: str
    row: int

    @property
    def sort_key(self) -> Tuple[int, date]:
        # Có ngày đứng trước; ngày lớn hơn (mới hơn) đứng đầu khi reverse.
        if self.ngay is None:
            return (0, date.min)
        return (1, self.ngay)


@dataclass
class _Pick:
    latest: _Record
    max_mua_older: Optional[float]
    max_ban_older: Optional[float]
    ten_hd: Optional[str]
    hd_dau_vao: Optional[str]


def _pick(records: List[_Record]) -> _Pick:
    """Chọn bản ghi mới nhất cho giá; tìm giá trị non-empty mới nhất cho
    Tên xuất hoá đơn + Hoá đơn đầu vào."""
    sorted_recs = sorted(records, key=lambda r: r.sort_key, reverse=True)
    latest = sorted_recs[0]
    older = sorted_recs[1:]

    max_mua_older = max((r.mua for r in older if r.mua is not None), default=None)
    max_ban_older = max((r.ban for r in older if r.ban is not None), default=None)

    ten_hd = next((r.ten_hd for r in sorted_recs if r.ten_hd), None)
    hd_dau_vao = next((r.hd_dau_vao for r in sorted_recs if r.hd_dau_vao), None)

    return _Pick(
        latest=latest,
        max_mua_older=max_mua_older,
        max_ban_older=max_ban_older,
        ten_hd=ten_hd,
        hd_dau_vao=hd_dau_vao,
    )


# --------------------------------------------------------------------------- #
# Repository
# --------------------------------------------------------------------------- #
class ExcelPriceFillRepository(IPriceFillRepository):
    def fill(
        self,
        bang_ke_path: str,
        output_path: str,
        out_path: str,
    ) -> PriceFillResult:
        index = self._build_index(bang_ke_path)
        return self._fill_output(output_path, out_path, index)

    @staticmethod
    def _build_index(bang_ke_path: str) -> Dict[str, List[_Record]]:
        wb = openpyxl.load_workbook(bang_ke_path, data_only=True)
        for name in SOURCE_CONFIGS:
            if name not in wb.sheetnames:
                wb.close()
                raise ValueError(
                    f"Sheet '{name}' không tồn tại trong file Bảng kê."
                )

        index: Dict[str, List[_Record]] = {}
        for sheet_name, cfg in SOURCE_CONFIGS.items():
            ws = wb[sheet_name]
            ma_cols = cfg["ma_cols"]
            mua_col = cfg["mua_col"]
            ban_col = cfg["ban_col"]
            ngay_col = cfg["ngay_col"]
            ten_hd_col = cfg["ten_hd_col"]
            hd_col = cfg["hd_col"]
            for r in range(2, ws.max_row + 1):
                key = _read_ma(ws, r, ma_cols)
                # Bỏ qua dòng không có mã hoặc mã không có ký tự chữ (vd: dòng đánh số cột)
                if not key or not re.search(r"[A-Z]", key):
                    continue
                mua = _to_num(ws.cell(r, mua_col).value)
                ban = _to_num(ws.cell(r, ban_col).value)
                ten_hd = _clean_str(ws.cell(r, ten_hd_col).value)
                hd_dau_vao = _clean_str(ws.cell(r, hd_col).value)
                # Bỏ dòng không có chút thông tin hữu ích nào
                if mua is None and ban is None and not ten_hd and not hd_dau_vao:
                    continue
                ngay = _parse_date(ws.cell(r, ngay_col).value)
                index.setdefault(key, []).append(
                    _Record(
                        ngay=ngay,
                        mua=mua,
                        ban=ban,
                        ten_hd=ten_hd,
                        hd_dau_vao=hd_dau_vao,
                        sheet=sheet_name,
                        row=r,
                    )
                )
        wb.close()
        return index

    @staticmethod
    def _fill_output(
        output_path: str,
        out_path: str,
        index: Dict[str, List[_Record]],
    ) -> PriceFillResult:
        wb = openpyxl.load_workbook(output_path)
        ws = wb[OUT_SHEET_NAME] if OUT_SHEET_NAME in wb.sheetnames else wb.worksheets[0]

        result = PriceFillResult(indexed_codes=len(index))
        missing_set = set()
        warn_set = set()

        for r in range(OUT_HEADER_ROW + 1, ws.max_row + 1):
            raw_ma = ws.cell(r, OUT_MA_COL).value
            if raw_ma is None or str(raw_ma).strip() == "":
                continue
            result.total += 1
            key = _norm_key(raw_ma)
            if not key:
                result.no_ma += 1
                continue

            records = index.get(key)
            if not records:
                result.not_found += 1
                missing_set.add(str(raw_ma).strip())
                continue

            pick = _pick(records)
            latest = pick.latest

            ws.cell(r, OUT_TEN_HD_COL).value = pick.ten_hd
            ws.cell(r, OUT_HD_COL).value = pick.hd_dau_vao
            mua_cell = ws.cell(r, OUT_MUA_COL)
            ban_cell = ws.cell(r, OUT_BAN_COL)
            mua_cell.value = latest.mua
            ban_cell.value = latest.ban
            result.filled += 1

            row_has_warn = False
            if (
                latest.mua is not None
                and pick.max_mua_older is not None
                and latest.mua < pick.max_mua_older
            ):
                mua_cell.fill = RED_FILL
                mua_cell.font = RED_FONT
                result.warn_mua += 1
                row_has_warn = True
            if (
                latest.ban is not None
                and pick.max_ban_older is not None
                and latest.ban < pick.max_ban_older
            ):
                ban_cell.fill = RED_FILL
                ban_cell.font = RED_FONT
                result.warn_ban += 1
                row_has_warn = True
            if row_has_warn:
                warn_set.add(str(raw_ma).strip())

        result.missing_ma = sorted(missing_set)
        result.warn_codes = sorted(warn_set)
        wb.save(out_path)
        wb.close()
        return result
