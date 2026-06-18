"""
app.py  —  Entry point của hệ thống quản lý bãi đỗ xe
=======================================================
Chỉ chịu trách nhiệm:
  1. Khởi tạo Flask app và đăng ký tất cả Blueprint
  2. Khởi động các luồng nền (camera, OCR, serial...)
  3. Gọi init/upgrade DB khi start
"""

import time
import threading

from flask import Flask, render_template, redirect, session, request

from config import SECRET_KEY, FLASK_HOST, FLASK_PORT
from database.db import init_db, upgrade_db

# ── Hardware (khởi tạo kết nối khi import) ──────────────────────
from hardware.serial_comm import (
    sync_all_rfid_cards_to_esp32,
    serial_loop,
    arduino_in, arduino_out,
)
from hardware.camera import (
    capture_loop,
    ocr_loop,
)

# ── Routes (Blueprints) ──────────────────────────────────────────
from routes.auth       import auth_bp
from routes.gate       import gate_bp
from routes.rfid       import rfid_bp
from routes.sessions   import sessions_bp
from routes.dashboard  import dashboard_bp
from routes.camera_api import camera_api_bp
from routes.video_stream import video_bp


# ─────────────────────────────────────────────
#  Khởi tạo Flask app
# ─────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = SECRET_KEY

# Đăng ký blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(gate_bp)
app.register_blueprint(rfid_bp)
app.register_blueprint(sessions_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(camera_api_bp)
app.register_blueprint(video_bp)


# ─────────────────────────────────────────────
#  Middleware: yêu cầu đăng nhập
# ─────────────────────────────────────────────

OPEN_PATHS = ["/login", "/static/", "/api/webhook-receiver"]

@app.before_request
def require_login():
    path = request.path
    if any(path.startswith(p) for p in OPEN_PATHS):
        return
    if "user" not in session:
        return redirect("/login")


# ─────────────────────────────────────────────
#  Trang chính
# ─────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ─────────────────────────────────────────────
#  Khởi động hệ thống
# ─────────────────────────────────────────────

def _delayed_sync():
    """Đợi Serial ổn định rồi sync toàn bộ thẻ RFID xuống ESP32."""
    try:
        time.sleep(5)
        for _ in range(20):
            if arduino_in is not None or arduino_out is not None:
                break
            time.sleep(0.5)
        sync_all_rfid_cards_to_esp32()
    except Exception as e:
        print("[BOOT_SYNC][ERROR]", e)


if __name__ == "__main__":
    # 1. Khởi tạo DB
    init_db()
    upgrade_db()

    # 2. Khởi động các luồng nền
    threads = [
        ("capture",  capture_loop),
        ("ocr",      ocr_loop),
        # display_update_loop đã bỏ — ocr_loop tự cập nhật display_frame
        ("serial",   serial_loop),
        ("boot_sync",_delayed_sync),
    ]
    for name, target in threads:
        t = threading.Thread(target=target, daemon=True, name=name)
        t.start()
        print(f"[BOOT] Thread '{name}' started.")

    # 3. Chạy Flask (threaded=True: xử lý nhiều request song song)
    app.run(debug=False, host=FLASK_HOST, port=FLASK_PORT, threaded=True)
