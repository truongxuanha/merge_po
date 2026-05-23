# -*- coding: utf-8 -*-
"""Cấu hình chung cho app web."""
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Load .env (chỉ có hiệu lực khi chạy local, Vercel inject env qua dashboard)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT_DIR, ".env"))
except Exception:
    pass

# Trên môi trường serverless (Vercel/AWS Lambda) file system read-only,
# chỉ /tmp ghi được. Detect qua biến môi trường tiêu chuẩn.
IS_SERVERLESS = bool(
    os.environ.get("VERCEL")
    or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    or os.environ.get("LAMBDA_TASK_ROOT")
)
_WRITABLE_BASE = "/tmp" if IS_SERVERLESS else ROOT_DIR

UPLOAD_DIR = os.path.join(_WRITABLE_BASE, "uploads")
OUT_DIR = os.path.join(_WRITABLE_BASE, "outputs")
# Tên file tải xuống chỉ ASCII (tránh lỗi/proxy với tên tiếng Việt)
OUTPUT_FILENAME = "Bang_ke_merged.xlsx"
OUTPUT_MAX_AGE_SECONDS = 600  # 10 phút


for d in (UPLOAD_DIR, OUT_DIR):
    os.makedirs(d, exist_ok=True)


# =============================================================================
# Auto Post module
# =============================================================================

# Model Gemini mặc định (có thể override qua env)
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-pro").strip()

# File output Excel (chứa toàn bộ sản phẩm đã research)
AUTOPOST_OUTPUT_FILENAME = "Sapo_import_products.xlsx"


def auto_post_env_status() -> dict:
    """Trả trạng thái cấu hình Auto Post để hiển thị trên UI."""
    return {
        "is_serverless": IS_SERVERLESS,
        "gemini_model": GEMINI_MODEL,
    }
