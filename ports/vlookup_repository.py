# -*- coding: utf-8 -*-
"""
Port: VLookUp – điền các trường (Nhà sản xuất, Xuất xứ, Cân nặng, DVT2,
Mã HS, Thông tin sản phẩm) cho sheet HACOM và FDI dựa trên dữ liệu cùng
Mã vật tư ở cả hai sheet, chọn dòng có Ngày giao hàng gần nhất.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List


@dataclass
class SheetFillResult:
    sheet_name: str
    filled: int = 0
    not_found: int = 0
    no_ma: int = 0
    skipped_has_hoa_don: int = 0
    missing_ma: List[str] = field(default_factory=list)


@dataclass
class VLookupResult:
    hacom: SheetFillResult
    fdi: SheetFillResult


class IVLookupRepository(ABC):
    @abstractmethod
    def fill(self, source_path: str, out_path: str) -> VLookupResult:
        """
        Đọc workbook tại source_path, điền giá trị cho cả sheet HACOM và FDI
        theo quy tắc VLookUp, ghi kết quả ra out_path.

        Với mỗi sheet, duyệt TOÀN BỘ cột Mã vật tư từ trên xuống. BỎ QUA
        (không tra cứu) các dòng đã có giá trị ở cột Hoá đơn
        (HACOM: cột B; FDI: cột AD).
        """
        pass
