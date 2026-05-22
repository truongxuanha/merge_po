# -*- coding: utf-8 -*-
"""
Port: Điền Đơn giá mua (cột J) + Đơn Giá (cột K) cho file output (Sheet1)
dựa trên dữ liệu của 3 sheet HACOM, FDI, DONG VANG trong file Bảng kê.

Quy tắc:
  1. Khoá tra cứu: Mã vật tư (cột F của output).
  2. Trong nhóm các bản ghi cùng mã, chọn bản ghi có Ngày giao hàng GẦN
     NHẤT (mới nhất). Bản ghi không có ngày được coi là cũ hơn mọi bản
     ghi có ngày.
  3. Nếu giá MUA hoặc giá BÁN ở bản ghi mới nhất THẤP HƠN max giá cũ
     -> tô đỏ (nền hồng + chữ đỏ đậm) ô tương ứng.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List


@dataclass
class PriceFillResult:
    total: int = 0
    filled: int = 0
    not_found: int = 0
    no_ma: int = 0
    warn_mua: int = 0
    warn_ban: int = 0
    indexed_codes: int = 0
    missing_ma: List[str] = field(default_factory=list)
    warn_codes: List[str] = field(default_factory=list)


class IPriceFillRepository(ABC):
    @abstractmethod
    def fill(
        self,
        bang_ke_path: str,
        output_path: str,
        out_path: str,
    ) -> PriceFillResult:
        """Đọc bang_ke_path + output_path, ghi file kết quả vào out_path."""
        raise NotImplementedError
