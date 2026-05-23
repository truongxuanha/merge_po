# -*- coding: utf-8 -*-
"""WSGI entry point cho production server (gunicorn / waitress).

Khác với app_web.py:
- KHÔNG mở trình duyệt
- KHÔNG dùng Flask dev server
- Chỉ export biến `app` cho WSGI server
"""
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from web import create_app  # noqa: E402

app = create_app()
