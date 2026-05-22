# -*- coding: utf-8 -*-
import os
import time
import uuid

from flask import Blueprint, current_app, jsonify, render_template, request, send_file

from web.config import OUT_DIR, OUTPUT_MAX_AGE_SECONDS, UPLOAD_DIR

PRICE_FILL_OUTPUT_FILENAME = "Output_filled_prices.xlsx"

bp = Blueprint("price_fill", __name__)


def _cleanup_old_output():
    try:
        now = time.time()
        path = os.path.join(OUT_DIR, PRICE_FILL_OUTPUT_FILENAME)
        if os.path.isfile(path) and (now - os.path.getmtime(path)) > OUTPUT_MAX_AGE_SECONDS:
            os.remove(path)
    except Exception:
        pass


def _safe_remove(path):
    try:
        if path and os.path.isfile(path):
            os.remove(path)
    except Exception:
        pass


@bp.before_request
def _before():
    _cleanup_old_output()


@bp.route("/tab3")
def index():
    return render_template("price_fill.html")


@bp.route("/price_fill", methods=["POST"])
def price_fill():
    run_id = str(uuid.uuid4())[:8]
    bang_ke_upload = None
    output_upload = None
    try:
        bang_ke_f = request.files.get("bang_ke")
        output_f = request.files.get("output")

        if not bang_ke_f or not bang_ke_f.filename:
            return jsonify({"error": "Chưa chọn file Bảng kê (chứa 3 sheet)."}), 400
        if not output_f or not output_f.filename:
            return jsonify({"error": "Chưa chọn file Output cần điền giá."}), 400

        if os.path.splitext(bang_ke_f.filename)[1].lower() != ".xlsx":
            return jsonify({"error": "File Bảng kê phải là .xlsx."}), 400
        if os.path.splitext(output_f.filename)[1].lower() not in (".xlsx", ".xlsm"):
            return jsonify({"error": "File Output phải là .xlsx hoặc .xlsm."}), 400

        bang_ke_upload = os.path.join(UPLOAD_DIR, f"pf_bk_{run_id}.xlsx")
        output_upload = os.path.join(UPLOAD_DIR, f"pf_out_{run_id}.xlsx")
        bang_ke_f.save(bang_ke_upload)
        output_f.save(output_upload)

        out_path = os.path.join(OUT_DIR, PRICE_FILL_OUTPUT_FILENAME)
        _safe_remove(out_path)

        use_case = current_app.price_fill_use_case
        result = use_case.execute(bang_ke_upload, output_upload, out_path)

        msg = (
            "Đã điền {filled}/{total} dòng "
            "(không tra được {nf}). "
            "Cảnh báo giá MUA giảm: {wm} | giá BÁN giảm: {wb}."
        ).format(
            filled=result.filled,
            total=result.total,
            nf=result.not_found,
            wm=result.warn_mua,
            wb=result.warn_ban,
        )

        if result.filled == 0:
            return jsonify({
                "message": msg + " Không tạo file kết quả.",
                "stats": _to_stats(result),
                "missing_ma": result.missing_ma[:50],
                "missing_ma_total": len(result.missing_ma),
                "warn_codes": result.warn_codes[:50],
                "warn_codes_total": len(result.warn_codes),
            })

        return jsonify({
            "message": msg,
            "download_url": "/download_price_fill",
            "stats": _to_stats(result),
            "missing_ma": result.missing_ma[:50],
            "missing_ma_total": len(result.missing_ma),
            "warn_codes": result.warn_codes[:50],
            "warn_codes_total": len(result.warn_codes),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        _safe_remove(bang_ke_upload)
        _safe_remove(output_upload)


def _to_stats(r):
    return {
        "total": r.total,
        "filled": r.filled,
        "not_found": r.not_found,
        "no_ma": r.no_ma,
        "warn_mua": r.warn_mua,
        "warn_ban": r.warn_ban,
        "indexed_codes": r.indexed_codes,
    }


@bp.route("/download_price_fill")
def download_price_fill():
    path = os.path.join(OUT_DIR, PRICE_FILL_OUTPUT_FILENAME)
    if not os.path.isfile(path):
        return "Not found", 404

    def _delete_after():
        _safe_remove(path)

    resp = send_file(path, as_attachment=True, download_name=PRICE_FILL_OUTPUT_FILENAME)
    resp.call_on_close(_delete_after)
    return resp
