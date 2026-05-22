# -*- coding: utf-8 -*-
"""
Use case: VLookUp cho file Bảng kê chứa sheet HACOM + FDI.
Điền cả 2 sheet trong một lần chạy.
"""
from ports.vlookup_repository import IVLookupRepository, VLookupResult


class VLookupUseCase:
    def __init__(self, vlookup_repo: IVLookupRepository):
        self._repo = vlookup_repo

    def execute(self, source_path: str, out_path: str) -> VLookupResult:
        return self._repo.fill(source_path, out_path)
