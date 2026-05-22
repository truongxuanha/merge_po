# -*- coding: utf-8 -*-
import os
import time
import uuid

from flask import Blueprint, request, send_file, render_template, jsonify, current_app

from web.config import (
    ROOT_DIR,
    UPLOAD_DIR,
    OUT_DIR,
    OUTPUT_FILENAME,
    OUTPUT_MAX_AGE_SECONDS,
)

DEFAULT_BANG_KE_NAME = "1-1 Bảng kê Best T3.2026.xlsx"
DEFAULT_BANG_KE_PATH = os.path.join(ROOT_DIR, DEFAULT_BANG_KE_NAME)

bp = Blueprint("merge_po", __name__, url_prefix="")


def _delete_output_if_old():
    try:
        now = time.time()
        for name in os.listdir(OUT_DIR):
            path = os.path.join(OUT_DIR, name)
            if os.path.isfile(path) and (now - os.path.getmtime(path)) > OUTPUT_MAX_AGE_SECONDS:
                os.remove(path)
    except Exception:
        pass


def _remove_old_output():
    try:
        for name in os.listdir(OUT_DIR):
            path = os.path.join(OUT_DIR, name)
            if os.path.isfile(path):
                os.remove(path)
    except Exception:
        pass


@bp.before_request
def _cleanup_old_output():
    _delete_output_if_old()


@bp.route("/")
def index():
    return render_template("merge_po.html")


@bp.route("/merge", methods=["POST"])
def merge():
    try:
        use_default = request.form.get("use_default_bang_ke") == "1"
        bang_ke_path = None
        run_id = str(uuid.uuid4())[:8]
        upload_paths = []

        if not use_default and "bang_ke" in request.files and request.files["bang_ke"].filename:
            f = request.files["bang_ke"]
            ext = os.path.splitext(f.filename)[1].lower()
            if ext == ".xlsx":
                path = os.path.join(UPLOAD_DIR, f"bang_ke_{run_id}.xlsx")
                f.save(path)
                upload_paths.append(path)
                bang_ke_path = path

        if bang_ke_path is None:
            bang_ke_path = DEFAULT_BANG_KE_PATH
            if not os.path.isfile(bang_ke_path):
                return jsonify({
                    "error": "Không tìm thấy file Bảng kê mặc định trên máy chủ (\"{}\"). Hãy kéo thả file Bảng kê (.xlsx) vào vùng \"File đích\" và bỏ chọn \"Dùng file mặc định\".".format(
                        os.path.basename(bang_ke_path)
                    )
                }), 400

        po_files = request.files.getlist("po_files")
        po_paths = []
        for i, f in enumerate(po_files):
            if not f or not f.filename:
                continue
            ext = os.path.splitext(f.filename)[1].lower()
            if ext not in (".xls", ".xlsx"):
                continue
            path = os.path.join(UPLOAD_DIR, f"po_{run_id}_{i}{ext}")
            f.save(path)
            upload_paths.append(path)
            po_paths.append(path)

        if not po_paths:
            for p in upload_paths:
                try:
                    os.remove(p)
                except Exception:
                    pass
            return jsonify({"error": "Chưa có file PO (.xls / .xlsx) nào."}), 400

        _remove_old_output()
        out_path = os.path.join(OUT_DIR, OUTPUT_FILENAME)
        use_case = current_app.merge_po_use_case
        result = use_case.execute(bang_ke_path, po_paths, out_path)

        for p in upload_paths:
            try:
                os.remove(p)
            except Exception:
                pass

        if result.added == 0 and result.skipped == 0 and not result.skipped_po_nos:
            return jsonify({"error": "Không có dòng nào để merge từ các file PO."}), 400

        if result.added == 0 and not result.skipped_po_nos:
            message = "Không có dòng nào để merge."
            if getattr(result, "warning_files", None):
                message += " Cảnh báo: các file sau không có dữ liệu PO hợp lệ (có thể nhầm file Bảng kê): " + ", ".join(os.path.basename(p) for p in result.warning_files)
            return jsonify({"message": message})
        if result.added == 0:
            message = "Tất cả Số PO đã tồn tại ({}), không tạo file mới.".format(
                ", ".join(result.skipped_po_nos)
            )
            return jsonify({"message": message})
        message = "Đã merge {} dòng.".format(result.added)
        if result.skipped > 0 and result.skipped_po_nos:
            message += " Bỏ qua {} dòng (Số PO đã tồn tại: {}).".format(
                result.skipped, ", ".join(result.skipped_po_nos)
            )
        if getattr(result, "warning_files", None) and result.warning_files:
            message += " Cảnh báo: file không phải PO hợp lệ (bỏ qua): " + ", ".join(os.path.basename(p) for p in result.warning_files)
        return jsonify({
            "message": message,
            "download_url": "/download/{}".format(OUTPUT_FILENAME),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/download/<filename>")
def download(filename):
    path = os.path.join(OUT_DIR, filename)
    if not os.path.isfile(path) or not filename.endswith(".xlsx"):
        return "Not found", 404

    def _delete_after_download():
        try:
            if os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass

    resp = send_file(path, as_attachment=True, download_name=filename)
    resp.call_on_close(_delete_after_download)
    return resp
