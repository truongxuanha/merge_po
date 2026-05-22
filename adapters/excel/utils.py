# -*- coding: utf-8 -*-
import re
from typing import Optional


def cell_str(val) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        if val == int(val):
            return str(int(val))
        return str(val)
    return str(val).strip()


def to_num(x) -> Optional[float]:
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_thuong_hieu(spec: str) -> str:
    if not spec:
        return ""
    s = cell_str(spec)
    m = re.search(r"Thương\s*[Hh]iệu\s*[：:]\s*(\S.*?)(?:\s|$|,)", s, re.IGNORECASE)
    return m.group(1).strip() if m else ""
