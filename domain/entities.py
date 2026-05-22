# -*- coding: utf-8 -*-
"""
Domain entities – không phụ thuộc framework hay thư viện ngoài.
"""
from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=False)
class MergeItem:
    """Một dòng hàng từ PO, dùng để merge vào Bảng kê."""
    item_code: str
    po_no: str
    pr_no: str
    bo_phan: str
    ten_hang: str
    ma: str
    thuong_hieu: str
    ten_hoa_don: str
    so_luong: Optional[float]
    dvt: str
    don_gia: Optional[float]
    thanh_tien: Optional[float]
    ngay_giao: str
    ngay_du_kien: str
    nguoi_nhan: str


@dataclass
class MergeResult:
    """Kết quả merge: số dòng thêm, bỏ qua, danh sách Số PO đã tồn tại."""
    added: int
    skipped: int
    skipped_po_nos: List[str]
    warning_files: List[str] = None  # File không có dữ liệu PO hợp lệ (vd: nhầm file Bảng kê)

    def __post_init__(self):
        if self.warning_files is None:
            self.warning_files = []
