# -*- coding: utf-8 -*-
"""
Ghi danh sách `ProductDraft` ra file Excel theo template import sản phẩm của Sapo.

Schema (36 cột) lấy từ file `product_import_template_full_with_lot_date.xlsx`:
  Cột 1 : Đường dẫn/Alias
  Cột 2 : Tên sản phẩm*           (bắt buộc)
  Cột 3 : Mô tả sản phẩm           (HTML)
  Cột 4 : Nhãn hiệu
  Cột 5 : Loại sản phẩm
  Cột 6 : Nhóm ngành nghề tính thuế GTGT, TNCN
  Cột 7 : Tags
  Cột 8 : Yêu cầu vận chuyển
  Cột 9 : Hiển thị*                (bắt buộc, "Có")
  Cột 10-15: Thuộc tính 1/2/3 + giá trị
  Cột 16: Áp dụng thuế
  Cột 17: Mã SKU
  Cột 18: Barcode
  Cột 19: Đơn vị tính
  Cột 20: Ảnh đại diện              (URL)
  Cột 21: Chú thích ảnh
  Cột 22: Thẻ tiêu đề (SEO Title)
  Cột 23: Thẻ mô tả (SEO Description)
  Cột 24: Mô tả ngắn                (HTML)
  Cột 25: Quản lý kho
  Cột 26: Quản lý lô - HSD
  Cột 27: Số ngày cảnh báo trước hết hạn
  Cột 28: Khối lượng
  Cột 29: Đơn vị khối lượng
  Cột 30: Ảnh phiên bản             (URL)
  Cột 31: Cho phép tiếp tục mua khi hết hàng
  Cột 32: Giá
  Cột 33: Giá so sánh
  Cột 34: Giá vốn
  Cột 35: Cửa hàng chính_Tồn kho
  Cột 36: Id phiên bản

Mỗi sản phẩm có thể chiếm nhiều dòng nếu có >1 ảnh:
  - Dòng đầu  : đầy đủ tất cả field, ảnh đại diện = ảnh đầu tiên
  - Dòng tiếp : chỉ alias + ảnh đại diện (ảnh kế tiếp) + chú thích

Schema giống y định dạng file export thật của Sapo.
"""
import re
import unicodedata
from typing import List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from domain.entities import ProductDraft
from ports.import_template_writer import IImportTemplateWriter


HEADERS = [
    "Đường dẫn/Alias",                              # 1
    "Tên sản phẩm*",                                # 2
    "Mô tả sản phẩm",                               # 3
    "Nhãn hiệu",                                    # 4
    "Loại sản phẩm",                                # 5
    "Nhóm ngành nghề tính thuế GTGT, TNCN",        # 6
    "Tags",                                         # 7
    "Yêu cầu vận chuyển",                          # 8
    "Hiển thị*",                                    # 9
    "Thuộc tính 1",                                 # 10
    "Giá trị thuộc tính 1",                         # 11
    "Thuộc tính 2",                                 # 12
    "Giá trị thuộc tính 2",                         # 13
    "Thuộc tính 3",                                 # 14
    "Giá trị thuộc tính 3",                         # 15
    "Áp dụng thuế",                                 # 16
    "Mã SKU",                                       # 17
    "Barcode",                                      # 18
    "Đơn vị tính",                                  # 19
    "Ảnh đại diện",                                 # 20
    "Chú thích ảnh",                                # 21
    "Thẻ tiêu đề(SEO Title)",                       # 22
    "Thẻ mô tả(SEO Description)",                   # 23
    "Mô tả ngắn",                                   # 24
    "Quản lý kho",                                  # 25
    "Quản lý lô - HSD",                             # 26
    "Số ngày cảnh báo trước hết hạn",              # 27
    "Khối lượng",                                   # 28
    "Đơn vị khối lượng",                            # 29
    "Ảnh phiên bản",                                # 30
    "Cho phép tiếp tục mua khi hết hàng",          # 31
    "Giá",                                          # 32
    "Giá so sánh",                                  # 33
    "Giá vốn",                                      # 34
    "Cửa hàng chính_Tồn kho",                       # 35
    "Id phiên bản",                                 # 36
]
N_COLS = len(HEADERS)


def slugify_vn(text: str) -> str:
    """Tạo alias không dấu, gạch ngang. Ví dụ 'Vòng bi 6205 NSK' -> 'vong-bi-6205-nsk'."""
    if not text:
        return ""
    s = text.strip().lower()
    # Bỏ dấu Việt
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    # đ -> d
    s = s.replace("đ", "d").replace("Đ", "d")
    # Thay non-alnum bằng dấu gạch
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s[:100] or "san-pham"


class SapoImportWriter(IImportTemplateWriter):
    """Ghi danh sách ProductDraft ra file Excel format Sapo import."""

    def __init__(
        self,
        default_unit: str = "Cái",
        default_visible: str = "Có",
        default_apply_tax: str = "Có",
        default_manage_stock: str = "Không",
        default_allow_continue: str = "Có",
        default_weight_unit: str = "kg",
        default_shipping_required: str = "Có",
        default_price: float = 0,
        sheet_name: str = "Mẫu file nhập",
    ):
        self._unit = default_unit
        self._visible = default_visible
        self._apply_tax = default_apply_tax
        self._manage_stock = default_manage_stock
        self._allow_continue = default_allow_continue
        self._weight_unit = default_weight_unit
        self._shipping_required = default_shipping_required
        self._price = default_price
        self._sheet_name = sheet_name

    def write(self, drafts: List[ProductDraft], out_path: str) -> int:
        wb = Workbook()
        ws = wb.active
        ws.title = self._sheet_name

        # Header style
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill("solid", fgColor="1F4E78")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

        for col_idx, name in enumerate(HEADERS, start=1):
            cell = ws.cell(row=1, column=col_idx, value=name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
        ws.row_dimensions[1].height = 32

        # Set column widths cho dễ đọc
        widths = {
            1: 32, 2: 36, 3: 60, 4: 16, 5: 18, 6: 10, 7: 24, 8: 12, 9: 10,
            10: 14, 11: 18, 12: 14, 13: 18, 14: 14, 15: 18, 16: 10,
            17: 16, 18: 16, 19: 10, 20: 50, 21: 40, 22: 36, 23: 50, 24: 60,
            25: 12, 26: 14, 27: 14, 28: 12, 29: 14, 30: 50, 31: 14,
            32: 14, 33: 14, 34: 14, 35: 14, 36: 16,
        }
        for col, w in widths.items():
            ws.column_dimensions[chr(64 + col) if col <= 26 else f"A{chr(64 + col - 26)}"].width = w

        # Data
        n_written = 0
        row_cursor = 2
        for d in drafts:
            row_cursor = self._write_one(ws, row_cursor, d)
            n_written += 1

        wb.save(out_path)
        return n_written

    # --------- internals ---------

    def _write_one(self, ws, row_start: int, d: ProductDraft) -> int:
        """Ghi 1 sản phẩm bắt đầu từ row_start. Trả về row tiếp theo (đã trống)."""
        alias = d.alias or slugify_vn(d.title or d.name)
        images = list(d.image_urls or [])
        captions = list(d.image_captions or [])
        # Padding captions cho đủ số ảnh
        while len(captions) < len(images):
            captions.append("")

        # Dòng đầu — đầy đủ thông tin
        row = [""] * N_COLS
        row[0] = alias                                                  # Đường dẫn/Alias
        row[1] = d.title or d.name                                      # Tên sản phẩm*
        row[2] = d.description_html                                     # Mô tả sản phẩm
        row[3] = d.brand                                                # Nhãn hiệu
        row[4] = d.product_type                                         # Loại sản phẩm
        row[6] = d.tags                                                 # Tags
        row[7] = self._shipping_required                                # Yêu cầu vận chuyển
        row[8] = self._visible                                          # Hiển thị*
        row[15] = self._apply_tax                                       # Áp dụng thuế
        row[16] = d.sku or alias                                        # Mã SKU
        row[18] = self._unit                                            # Đơn vị tính
        if images:
            row[19] = images[0]                                         # Ảnh đại diện
            row[20] = captions[0] or (d.title or d.name)                # Chú thích ảnh
        row[21] = d.seo_title                                           # SEO Title
        row[22] = d.seo_description                                     # SEO Description
        row[23] = d.short_desc_html                                     # Mô tả ngắn
        row[24] = self._manage_stock                                    # Quản lý kho
        row[28] = self._weight_unit                                     # Đơn vị khối lượng
        row[30] = self._allow_continue                                  # Cho phép tiếp tục mua khi hết hàng
        row[31] = self._price                                           # Giá
        for col_idx, val in enumerate(row, start=1):
            ws.cell(row=row_start, column=col_idx, value=val)

        # Các dòng phụ cho ảnh thứ 2+
        next_row = row_start + 1
        for i, img in enumerate(images[1:], start=1):
            ws.cell(row=next_row, column=1, value=alias)               # alias
            ws.cell(row=next_row, column=20, value=img)                # Ảnh đại diện (thêm)
            ws.cell(row=next_row, column=21, value=captions[i] or "")  # Chú thích ảnh
            next_row += 1

        return next_row
