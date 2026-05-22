# -*- coding: utf-8 -*-
"""
Use case: Điền Đơn giá mua + Đơn Giá cho file output từ Bảng kê 3 sheet.
"""
from ports.price_fill_repository import IPriceFillRepository, PriceFillResult


class PriceFillUseCase:
    def __init__(self, repo: IPriceFillRepository):
        self._repo = repo

    def execute(
        self,
        bang_ke_path: str,
        output_path: str,
        out_path: str,
    ) -> PriceFillResult:
        return self._repo.fill(bang_ke_path, output_path, out_path)
