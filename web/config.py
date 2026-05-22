# -*- coding: utf-8 -*-
"""Cấu hình chung cho app web."""
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Trên môi trường serverless (Vercel/AWS Lambda) file system read-only,
# chỉ /tmp ghi được. Detect qua biến môi trường tiêu chuẩn.
_IS_SERVERLESS = bool(
    os.environ.get("VERCEL")
    or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    or os.environ.get("LAMBDA_TASK_ROOT")
)
_WRITABLE_BASE = "/tmp" if _IS_SERVERLESS else ROOT_DIR

UPLOAD_DIR = os.path.join(_WRITABLE_BASE, "uploads")
OUT_DIR = os.path.join(_WRITABLE_BASE, "outputs")
# Tên file tải xuống chỉ ASCII (tránh lỗi/proxy với tên tiếng Việt)
OUTPUT_FILENAME = "Bang_ke_merged.xlsx"
OUTPUT_MAX_AGE_SECONDS = 600  # 10 phút


for d in (UPLOAD_DIR, OUT_DIR):
    os.makedirs(d, exist_ok=True)
