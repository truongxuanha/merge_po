# -*- coding: utf-8 -*-
"""
Adapter Excel cho VLookUp: đọc sheet HACOM + FDI, điền các trường
(Nhà sản xuất, Xuất xứ, Cân nặng, DVT2, Mã HS, Thông tin sản phẩm)
cho cả 2 sheet dựa trên Mã vật tư + dòng có Ngày giao hàng gần nhất.
"""
import re
import unicodedata
from datetime import date, datetime
from typing import Dict, Optional, Tuple

import openpyxl

from ports.vlookup_repository import (
    IVLookupRepository,
    SheetFillResult,
    VLookupResult,
)

SHEET_HACOM = "HACOM"
SHEET_FDI = "FDI"

# Default fallback nếu không đọc được header (file lạ).
# Thực tế cột sẽ được auto-detect theo TÊN HEADER ở dòng 1 — xem _detect_sheet_cfg().
_DEFAULT_FILL_COLS = (5, 6, 7, 8, 9, 10)

_SHEET_DEFAULTS = {
    SHEET_HACOM: {
        "ma_cols": (4,),
        "hoa_don_col": 2,
        "ngay_col": 24,
        "fill_cols": _DEFAULT_FILL_COLS,
    },
    SHEET_FDI: {
        "ma_cols": (14, 3),
        "hoa_don_col": 30,
        "ngay_col": 27,
        "fill_cols": _DEFAULT_FILL_COLS,
    },
}

# Aliases cho từng trường — chấp nhận biến thể chính tả phổ biến.
_FIELD_ALIASES = {
    "hoa_don":      ("hoá đơn", "hóa đơn"),
    "ma_vat_tu":    ("mã vật tư",),
    "ngay_giao":    ("ngày giao hàng",),
    "nha_san_xuat": ("nhà sản xuất",),
    "xuat_xu":      ("xuất xứ",),
    "can_nang":     ("cân nặng", "khối lượng 2", "khối lượng2"),
    "dvt2":         ("dvt2",),
    "ma_hs":        ("mã hs",),
    "thong_tin":    ("thông tin sản phẩm",),
}


def _norm_header(v) -> str:
    if v is None:
        return ""
    s = unicodedata.normalize("NFC", str(v)).strip().lower()
    return " ".join(s.split())


def _detect_sheet_cfg(ws, default: dict) -> dict:
    """Quét header dòng 1, map các trường cần thiết về số cột tương ứng.
    Trường nào không tìm được → fallback về default config."""
    headers: Dict[str, list] = {}
    max_col = ws.max_column or 0
    for c in range(1, max_col + 1):
        key = _norm_header(ws.cell(1, c).value)
        if not key:
            continue
        headers.setdefault(key, []).append(c)

    def find_first(field: str):
        for alias in _FIELD_ALIASES[field]:
            cols = headers.get(_norm_header(alias))
            if cols:
                return cols[0]
        return None

    def find_all(field: str) -> tuple:
        seen, out = set(), []
        for alias in _FIELD_ALIASES[field]:
            for c in headers.get(_norm_header(alias), []):
                if c not in seen:
                    seen.add(c)
                    out.append(c)
        return tuple(out)

    fill = (
        find_first("nha_san_xuat"),
        find_first("xuat_xu"),
        find_first("can_nang"),
        find_first("dvt2"),
        find_first("ma_hs"),
        find_first("thong_tin"),
    )
    fill_cols = fill if all(c is not None for c in fill) else default["fill_cols"]

    ma_cols = find_all("ma_vat_tu") or default["ma_cols"]
    # Khi sheet có 2 cột "Mã vật tư": ưu tiên cột bên phải (khu vực chi tiết PO)
    # giống logic cũ (FDI: N rồi C).
    if len(ma_cols) > 1:
        ma_cols = tuple(sorted(ma_cols, reverse=True))

    return {
        "ma_cols":      ma_cols,
        "hoa_don_col":  find_first("hoa_don")  or default["hoa_don_col"],
        "ngay_col":     find_first("ngay_giao") or default["ngay_col"],
        "fill_cols":    fill_cols,
    }

_DATE_RE = re.compile(r"(\d{1,2})\s*[/\-]\s*(\d{1,2})\s*[/\-]\s*(\d{2,4})")


def _norm_key(v) -> str:
    if v is None:
        return ""
    return str(v).strip().upper()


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


def _read_ma(ws, r: int, ma_cols) -> Tuple[str, str]:
    """Đọc Mã vật tư của một dòng theo thứ tự ưu tiên cột trong ma_cols.
    Trả về (raw_str, norm_key)."""
    for c in ma_cols:
        v = ws.cell(r, c).value
        if v is not None and str(v).strip() != "":
            raw = str(v).strip()
            return raw, raw.upper()
    return "", ""


class _Source:
    __slots__ = ("ngay", "values")

    def __init__(self, ngay: Optional[date], values: Tuple):
        self.ngay = ngay
        self.values = values


def _row_has_any_value(values: Tuple) -> bool:
    return any(v is not None and str(v).strip() != "" for v in values)


def _better(a: _Source, b: _Source) -> _Source:
    """Chọn nguồn có Ngày giao hàng gần nhất (mới nhất). Có ngày > không ngày."""
    if a.ngay is None and b.ngay is None:
        return a
    if a.ngay is None:
        return b
    if b.ngay is None:
        return a
    return a if a.ngay >= b.ngay else b


def _collect_sources(ws, cfg, index: Dict[str, _Source]) -> None:
    """Quét sheet, thêm các dòng có giá trị vào index theo Mã vật tư.
    values trong _Source LUÔN xếp theo NGHĨA (NSX, XX, CN, DVT2, MaHS, TTSP),
    không theo column index — nên cross-sheet vẫn ánh xạ đúng dù 2 sheet
    đặt 6 cột này ở vị trí khác nhau."""
    ma_cols = cfg["ma_cols"]
    ngay_col = cfg["ngay_col"]
    fill_cols = cfg["fill_cols"]
    for r in range(2, ws.max_row + 1):
        _, key = _read_ma(ws, r, ma_cols)
        if not key:
            continue
        values = tuple(ws.cell(r, c).value for c in fill_cols)
        if not _row_has_any_value(values):
            continue
        ngay = _parse_date(ws.cell(r, ngay_col).value)
        cand = _Source(ngay, values)
        cur = index.get(key)
        index[key] = cand if cur is None else _better(cur, cand)


def _fill_sheet(ws_data, ws_write, cfg, index: Dict[str, _Source]) -> SheetFillResult:
    """Duyệt toàn bộ cột Mã vật tư từ trên xuống, BỎ QUA dòng đã có Hoá đơn."""
    res = SheetFillResult(sheet_name=ws_data.title)
    missing_set = set()

    ma_cols = cfg["ma_cols"]
    hoa_don_col = cfg["hoa_don_col"]
    fill_cols = cfg["fill_cols"]

    for r in range(2, ws_data.max_row + 1):
        hd = ws_data.cell(r, hoa_don_col).value
        if hd is not None and str(hd).strip() != "":
            res.skipped_has_hoa_don += 1
            continue
        raw, key = _read_ma(ws_data, r, ma_cols)
        if not key:
            res.no_ma += 1
            continue
        src = index.get(key)
        if src is None:
            res.not_found += 1
            missing_set.add(raw)
            continue
        for col, val in zip(fill_cols, src.values):
            ws_write.cell(row=r, column=col, value=val)
        res.filled += 1

    res.missing_ma = sorted(missing_set)
    return res


class ExcelVLookupRepository(IVLookupRepository):
    def fill(self, source_path: str, out_path: str) -> VLookupResult:
        # data_only=True: đọc giá trị đã cache, tránh nhận về chuỗi công thức.
        wb_data = openpyxl.load_workbook(source_path, data_only=True)
        for name in (SHEET_HACOM, SHEET_FDI):
            if name not in wb_data.sheetnames:
                wb_data.close()
                raise ValueError(f"Sheet '{name}' không tồn tại.")

        # Auto-detect cột theo header dòng 1 cho từng sheet.
        cfg_hacom = _detect_sheet_cfg(wb_data[SHEET_HACOM], _SHEET_DEFAULTS[SHEET_HACOM])
        cfg_fdi = _detect_sheet_cfg(wb_data[SHEET_FDI], _SHEET_DEFAULTS[SHEET_FDI])

        # Build index 1 lần từ cả 2 sheet (cross-sheet lookup theo Mã vật tư).
        index: Dict[str, _Source] = {}
        _collect_sources(wb_data[SHEET_HACOM], cfg_hacom, index)
        _collect_sources(wb_data[SHEET_FDI], cfg_fdi, index)

        # data_only=False: giữ nguyên công thức ở các ô không thay đổi.
        wb_write = openpyxl.load_workbook(source_path)

        hacom_res = _fill_sheet(wb_data[SHEET_HACOM], wb_write[SHEET_HACOM], cfg_hacom, index)
        fdi_res = _fill_sheet(wb_data[SHEET_FDI], wb_write[SHEET_FDI], cfg_fdi, index)

        wb_write.save(out_path)
        wb_write.close()
        wb_data.close()

        return VLookupResult(hacom=hacom_res, fdi=fdi_res)
