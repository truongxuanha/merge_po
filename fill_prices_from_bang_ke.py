# -*- coding: utf-8 -*-
"""
CLI: Điền Đơn giá mua (cột J) + Đơn Giá (cột K) cho file ouput-data.XLSX
dựa trên dữ liệu của 3 sheet HACOM, FDI, DONG VANG trong bang_ke_top.xlsx.

Logic chính nằm trong `adapters/excel/price_fill_repository.py`
(theo Clean Architecture); file này chỉ là CLI thin-wrapper.

Cách dùng:
  python fill_prices_from_bang_ke.py
  python fill_prices_from_bang_ke.py <bang_ke_path> <output_path>
  python fill_prices_from_bang_ke.py <bang_ke_path> <output_path> -o <out_path>
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

# Đảm bảo có thể import package ports/adapters khi chạy bằng `python ...`
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from adapters.excel.price_fill_repository import ExcelPriceFillRepository
from use_cases.price_fill_use_case import PriceFillUseCase


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "bang_ke",
        nargs="?",
        default="bang_ke_top.xlsx",
        help="Đường dẫn file Bảng kê nguồn (default: bang_ke_top.xlsx)",
    )
    p.add_argument(
        "output",
        nargs="?",
        default="ouput-data.XLSX",
        help="Đường dẫn file Output cần điền giá (default: ouput-data.XLSX)",
    )
    p.add_argument(
        "-o",
        "--out",
        default=None,
        help="Đường dẫn file ghi kết quả. Nếu trống -> ghi đè file Output.",
    )
    args = p.parse_args(argv)

    if not os.path.isfile(args.bang_ke):
        print(f"[ERR] Không thấy file: {args.bang_ke}", file=sys.stderr)
        return 1
    if not os.path.isfile(args.output):
        print(f"[ERR] Không thấy file: {args.output}", file=sys.stderr)
        return 1

    out_path = args.out or args.output

    use_case = PriceFillUseCase(ExcelPriceFillRepository())
    print(f"[1/2] Đọc Bảng kê + điền giá cho: {args.output}")
    result = use_case.execute(args.bang_ke, args.output, out_path)
    print(f"[2/2] Đã ghi: {out_path}")
    print()
    print("=== Kết quả ===")
    print(f"  Mã vật tư đã index từ 3 sheet : {result.indexed_codes}")
    print(f"  Tổng dòng có Mã vật tư         : {result.total}")
    print(f"  Đã điền giá                    : {result.filled}")
    print(f"  Không tra được nguồn           : {result.not_found}")
    print(f"  Cảnh báo giá MUA giảm          : {result.warn_mua}")
    print(f"  Cảnh báo giá BÁN giảm          : {result.warn_ban}")
    if result.warn_codes:
        preview = ", ".join(result.warn_codes[:10])
        more = "" if len(result.warn_codes) <= 10 else f" (... +{len(result.warn_codes) - 10})"
        print(f"  Mã bị tô đỏ                    : {preview}{more}")
    if result.missing_ma:
        preview = ", ".join(result.missing_ma[:10])
        more = "" if len(result.missing_ma) <= 10 else f" (... +{len(result.missing_ma) - 10})"
        print(f"  Mã không tìm thấy              : {preview}{more}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
