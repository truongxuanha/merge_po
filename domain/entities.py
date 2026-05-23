# -*- coding: utf-8 -*-
"""
Domain entities – không phụ thuộc framework hay thư viện ngoài.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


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


# =============================================================================
# Auto Post module - Entities
# =============================================================================

@dataclass
class ScrapedPage:
    """Kết quả crawl 1 URL: nội dung text + danh sách ảnh."""
    url: str
    title: str = ""
    text: str = ""
    html: str = ""
    image_urls: List[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.text and not self.title


@dataclass
class SearchHit:
    """Một kết quả tìm kiếm trên search engine."""
    url: str
    title: str = ""
    snippet: str = ""


@dataclass
class ProductDraft:
    """Bản thảo sản phẩm được AI soạn từ nhiều nguồn web.

    Các trường này sẽ được ghi vào file Excel theo template import của Sapo.
    """
    name: str                                           # Tên SP user nhập
    title: str = ""                                     # Tên SP cuối cùng (sau khi AI tinh chỉnh)
    short_desc_html: str = ""                           # "Mô tả ngắn" — HTML, 1-4 dòng
    description_html: str = ""                          # "Mô tả sản phẩm" — HTML dài
    seo_title: str = ""                                 # Thẻ tiêu đề (SEO Title), 50-70 ký tự
    seo_description: str = ""                           # Thẻ mô tả (SEO Description), ~160 ký tự
    brand: str = ""                                     # Nhãn hiệu
    product_type: str = ""                              # Loại sản phẩm
    tags: str = ""                                      # Tags (cách nhau bằng dấu phẩy)
    alias: str = ""                                     # Đường dẫn/Alias (URL slug, không dấu)
    sku: str = ""                                       # Mã SKU
    image_urls: List[str] = field(default_factory=list)
    image_captions: List[str] = field(default_factory=list)
    source_urls: List[str] = field(default_factory=list)


@dataclass
class AutoPostItemResult:
    """Kết quả xử lý 1 dòng (1 sản phẩm)."""
    name: str
    source_url: str
    status: str                                          # "success" | "failed"
    title: str = ""
    image_count: int = 0
    error: str = ""


@dataclass
class AutoPostBatchResult:
    """Kết quả tổng cho cả 1 file Excel."""
    total: int
    success: int
    failed: int
    output_filename: str = ""                            # tên file Excel output (để download)
    items: List[AutoPostItemResult] = field(default_factory=list)
