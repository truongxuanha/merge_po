# -*- coding: utf-8 -*-
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from flask import Flask

from use_cases import MergePoUseCase, VLookupUseCase, PriceFillUseCase
from adapters import (
    ExcelPOReader,
    ExcelBangKeRepository,
    ExcelVLookupRepository,
    ExcelPriceFillRepository,
)

from web.config import UPLOAD_DIR, OUT_DIR
from web.routes import merge_po_bp, other_bp, price_fill_bp


def create_app():
    _web_dir = os.path.dirname(os.path.abspath(__file__))
    app = Flask(__name__, template_folder=os.path.join(_web_dir, "templates"))
    app.config["MAX_CONTENT_LENGTH"] = 80 * 1024 * 1024  # 80 MB

    po_reader = ExcelPOReader()
    bang_ke_repo = ExcelBangKeRepository()
    app.merge_po_use_case = MergePoUseCase(po_reader, bang_ke_repo)
    app.vlookup_use_case = VLookupUseCase(ExcelVLookupRepository())
    app.price_fill_use_case = PriceFillUseCase(ExcelPriceFillRepository())

    app.register_blueprint(merge_po_bp)
    app.register_blueprint(other_bp)
    app.register_blueprint(price_fill_bp)

    return app
