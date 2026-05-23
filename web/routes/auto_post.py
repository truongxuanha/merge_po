# -*- coding: utf-8 -*-
"""
Blueprint: Auto Research & Sapo Import Writer.

Routes:
  GET  /tab_autopost              -> render form
  POST /auto_post/run             -> chạy pipeline, trả JSON kèm download_url
  GET  /download_auto_post        -> tải file Excel kết quả
"""
import dataclasses
import os
import re
import time
import uuid

from flask import Blueprint, current_app, jsonify, render_template, request, send_file

from web.config import (
    AUTOPOST_OUTPUT_FILENAME,
    OUT_DIR,
    OUTPUT_MAX_AGE_SECONDS,
    ROOT_DIR,
    UPLOAD_DIR,
    auto_post_env_status,
)

bp = Blueprint("auto_post", __name__)

# Gemini key pattern: bắt đầu AIza, tổng 35-50 ký tự word/-/_
_GEMINI_KEY_RE = re.compile(r"^AIza[\w\-]{30,46}$")


def _no_store(resp):
    """Bắt browser/proxy KHÔNG cache trang/response có chứa key."""
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp


def _scrub_key(text: str, key: str) -> str:
    """Loại key cụ thể + pattern AIza... khỏi text trước khi gửi response/log."""
    if not text:
        return text
    s = str(text)
    if key and key in s:
        s = s.replace(key, "***REDACTED***")
    s = re.sub(r"AIza[\w\-]{30,46}", "***REDACTED***", s)
    return s


def _safe_remove(path):
    try:
        if path and os.path.isfile(path):
            os.remove(path)
    except Exception:
        pass


def _cleanup_old_output():
    try:
        now = time.time()
        path = os.path.join(OUT_DIR, AUTOPOST_OUTPUT_FILENAME)
        if os.path.isfile(path) and (now - os.path.getmtime(path)) > OUTPUT_MAX_AGE_SECONDS:
            os.remove(path)
    except Exception:
        pass


@bp.before_request
def _before():
    _cleanup_old_output()


@bp.route("/tab_autopost")
def index():
    resp = current_app.make_response(
        render_template("auto_post.html", env=auto_post_env_status())
    )
    return _no_store(resp)


@bp.route("/auto_post/run", methods=["POST"])
def run_batch():
    api_key = (request.form.get("api_key") or "").strip()
    if not api_key:
        return _no_store(jsonify({"error": "Vui lòng nhập Gemini API Key."})), 400
    if not _GEMINI_KEY_RE.match(api_key):
        return (
            _no_store(jsonify({
                "error": "API Key sai định dạng. Gemini key bắt đầu bằng 'AIza' và dài ~39 ký tự.",
            })),
            400,
        )

    f = request.files.get("file")
    if not f or not f.filename:
        return _no_store(jsonify({"error": "Chưa chọn file .xlsx (Tên SP + URL)."})), 400
    if os.path.splitext(f.filename)[1].lower() != ".xlsx":
        return _no_store(jsonify({"error": "Chỉ hỗ trợ file .xlsx."})), 400

    do_search = request.form.get("do_search", "true").lower() != "false"
    try:
        max_extra = int(request.form.get("max_extra", "2"))
    except ValueError:
        max_extra = 2

    run_id = str(uuid.uuid4())[:8]
    upload_path = os.path.join(UPLOAD_DIR, f"autopost_{run_id}.xlsx")
    out_path = os.path.join(OUT_DIR, AUTOPOST_OUTPUT_FILENAME)
    _safe_remove(out_path)

    try:
        f.save(upload_path)
        uc = current_app.auto_post_use_case
        result = uc.execute(
            xlsx_path=upload_path,
            out_path=out_path,
            gemini_api_key=api_key,
            do_search=do_search,
            max_extra_sources=max_extra,
        )

        # Scrub key khỏi mọi error string trước khi trả về client
        items = []
        for it in result.items:
            d = dataclasses.asdict(it)
            if d.get("error"):
                d["error"] = _scrub_key(d["error"], api_key)
            items.append(d)

        resp_body = {
            "total": result.total,
            "success": result.success,
            "failed": result.failed,
            "items": items,
        }
        if result.success > 0 and os.path.isfile(out_path):
            resp_body["download_url"] = "/download_auto_post"
        return _no_store(jsonify(resp_body))
    except ValueError as e:
        return _no_store(jsonify({"error": _scrub_key(str(e), api_key)})), 400
    except Exception as e:
        return _no_store(jsonify({"error": _scrub_key(str(e), api_key)})), 500
    finally:
        _safe_remove(upload_path)
        # Xoá biến local — Python sẽ GC, key không còn trong frame
        api_key = None  # noqa: F841


@bp.route("/download_auto_post")
def download():
    path = os.path.join(OUT_DIR, AUTOPOST_OUTPUT_FILENAME)
    if not os.path.isfile(path):
        return "Not found", 404
    return send_file(path, as_attachment=True, download_name=AUTOPOST_OUTPUT_FILENAME)


@bp.route("/auto_post/sample")
def download_sample():
    """File mẫu input: cột A = Tên SP, cột B = URL nguồn."""
    path = os.path.join(ROOT_DIR, "examples", "auto_post_input_sample.xlsx")
    if not os.path.isfile(path):
        return "Sample not found", 404
    return send_file(
        path, as_attachment=True, download_name="auto_post_input_sample.xlsx"
    )
