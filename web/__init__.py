# -*- coding: utf-8 -*-
import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from flask import Flask

from adapters import (
    DuckDuckGoSearcher,
    ExcelAutoPostInputReader,
    ExcelBangKeRepository,
    ExcelPOReader,
    ExcelPriceFillRepository,
    ExcelVLookupRepository,
    GeminiWriter,
    RequestsScraper,
    SapoImportWriter,
)
from use_cases import (
    AutoPostUseCase,
    MergePoUseCase,
    PriceFillUseCase,
    VLookupUseCase,
)

from web import config as cfg
from web.routes import auto_post_bp, merge_po_bp, other_bp, price_fill_bp

log = logging.getLogger(__name__)


def create_app():
    _web_dir = os.path.dirname(os.path.abspath(__file__))
    app = Flask(__name__, template_folder=os.path.join(_web_dir, "templates"))
    app.config["MAX_CONTENT_LENGTH"] = 80 * 1024 * 1024  # 80 MB

    # ---- Excel use cases ----
    po_reader = ExcelPOReader()
    bang_ke_repo = ExcelBangKeRepository()
    app.merge_po_use_case = MergePoUseCase(po_reader, bang_ke_repo)
    app.vlookup_use_case = VLookupUseCase(ExcelVLookupRepository())
    app.price_fill_use_case = PriceFillUseCase(ExcelPriceFillRepository())

    # ---- Auto Post: không phụ thuộc env (Gemini key user nhập trên form) ----
    def _ai_factory(api_key: str):
        return GeminiWriter(api_key=api_key, model=cfg.GEMINI_MODEL)

    app.auto_post_use_case = AutoPostUseCase(
        input_reader=ExcelAutoPostInputReader(),
        scraper=RequestsScraper(),
        searcher=DuckDuckGoSearcher(),
        ai_factory=_ai_factory,
        writer=SapoImportWriter(),
    )

    app.register_blueprint(merge_po_bp)
    app.register_blueprint(other_bp)
    app.register_blueprint(price_fill_bp)
    app.register_blueprint(auto_post_bp)

    return app
