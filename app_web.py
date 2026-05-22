# -*- coding: utf-8 -*-
"""
Điểm chạy app web. Refactor: logic nằm trong web/ (blueprints, templates).
Chạy: python app_web.py
Mở: http://127.0.0.1:5000
"""
import os
import sys
import logging
import threading
import webbrowser

# Chỉ hiện log ở mức WARNING trở lên, đỡ ồn nhưng không "im lặng"
logging.getLogger("werkzeug").setLevel(logging.WARNING)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from web import create_app
except Exception as e:
    print("Lỗi import. Kiểm tra đã cài Flask: python -m pip install flask")
    raise

app = create_app()


def _open_browser_when_ready(url):
    import time
    import urllib.request
    for _ in range(40):  # tối đa ~4s
        try:
            urllib.request.urlopen(url, timeout=0.2)
            webbrowser.open(url)
            return
        except Exception:
            time.sleep(0.1)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    url = "http://127.0.0.1:{}".format(port)
    print("=" * 50)
    print("  Server đang chạy tại: {}".format(url))
    print("  Nhấn Ctrl+C để dừng.")
    print("=" * 50)

    # Tránh mở trình duyệt 2 lần khi reloader bật (debug). Ở đây debug=False,
    # nhưng vẫn dùng biến môi trường để chắc chắn.
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        threading.Thread(target=_open_browser_when_ready, args=(url,), daemon=True).start()

    app.run(host="0.0.0.0", port=port, debug=False)
