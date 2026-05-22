# -*- coding: utf-8 -*-
import os
import time
import uuid

from flask import Blueprint, render_template, request, jsonify, send_file, current_app

from web.config import UPLOAD_DIR, OUT_DIR, OUTPUT_MAX_AGE_SECONDS

VLOOKUP_OUTPUT_FILENAME = "Vlookup_filled.xlsx"

bp = Blueprint("other", __name__)


def _cleanup_old_vlookup_output():
    try:
        now = time.time()
        path = os.path.join(OUT_DIR, VLOOKUP_OUTPUT_FILENAME)
        if os.path.isfile(path) and (now - os.path.getmtime(path)) > OUTPUT_MAX_AGE_SECONDS:
            os.remove(path)
    except Exception:
        pass


@bp.before_request
def _before():
    _cleanup_old_vlookup_output()


@bp.route("/tab2")
def index():
    return render_template("other.html")


@bp.route("/vlookup", methods=["POST"])
def vlookup():
    run_id = str(uuid.uuid4())[:8]
    upload_path = None
    try:
        f = request.files.get("file")
        if not f or not f.filename:
            return jsonify({"error": "Chưa chọn file .xlsx."}), 400
        ext = os.path.splitext(f.filename)[1].lower()
        if ext != ".xlsx":
            return jsonify({"error": "Chỉ hỗ trợ file .xlsx."}), 400

        upload_path = os.path.join(UPLOAD_DIR, f"vlookup_{run_id}.xlsx")
        f.save(upload_path)

        out_path = os.path.join(OUT_DIR, VLOOKUP_OUTPUT_FILENAME)
        if os.path.isfile(out_path):
            try:
                os.remove(out_path)
            except Exception:
                pass

        use_case = current_app.vlookup_use_case
        result = use_case.execute(upload_path, out_path)

        def _format_sheet(sheet_res, label):
            line = "{}: điền {} dòng, {} không tìm được nguồn".format(
                label, sheet_res.filled, sheet_res.not_found
            )
            if sheet_res.skipped_has_hoa_don:
                line += ", bỏ qua {} dòng đã có Hoá đơn".format(sheet_res.skipped_has_hoa_don)
            if sheet_res.no_ma:
                line += ", {} dòng không có Mã vật tư".format(sheet_res.no_ma)
            return line + "."

        msg = " | ".join([
            _format_sheet(result.hacom, "HACOM"),
            _format_sheet(result.fdi, "FDI"),
        ])

        total_filled = result.hacom.filled + result.fdi.filled
        if total_filled == 0:
            return jsonify({"message": msg + " Không tạo file kết quả."})

        # Gộp missing từ cả 2 sheet
        merged_missing = sorted(set(result.hacom.missing_ma) | set(result.fdi.missing_ma))
        return jsonify({
            "message": msg,
            "download_url": "/download_vlookup",
            "missing_ma": merged_missing[:50],
            "missing_ma_total": len(merged_missing),
            "hacom": {
                "filled": result.hacom.filled,
                "not_found": result.hacom.not_found,
                "no_ma": result.hacom.no_ma,
                "skipped_has_hoa_don": result.hacom.skipped_has_hoa_don,
            },
            "fdi": {
                "filled": result.fdi.filled,
                "not_found": result.fdi.not_found,
                "no_ma": result.fdi.no_ma,
                "skipped_has_hoa_don": result.fdi.skipped_has_hoa_don,
            },
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if upload_path and os.path.isfile(upload_path):
            try:
                os.remove(upload_path)
            except Exception:
                pass


@bp.route("/download_vlookup")
def download_vlookup():
    path = os.path.join(OUT_DIR, VLOOKUP_OUTPUT_FILENAME)
    if not os.path.isfile(path):
        return "Not found", 404

    def _delete_after_download():
        try:
            if os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass

    resp = send_file(path, as_attachment=True, download_name=VLOOKUP_OUTPUT_FILENAME)
    resp.call_on_close(_delete_after_download)
    return resp
