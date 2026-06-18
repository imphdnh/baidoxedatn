"""
routes/sessions.py
==================
Xem lịch sử phiên gửi xe + xác nhận thanh toán (tiền mặt, QR).
Bao gồm cả webhook nhận từ SePay.
"""

import re
import sqlite3

from flask import Blueprint, jsonify, render_template, request

from config import DB_FILE

sessions_bp = Blueprint("sessions", __name__)


# ─── Trang xem sessions ───────────────────────

@sessions_bp.route("/sessions")
def view_sessions():
    uid       = request.args.get("uid",   "").strip()
    plate     = request.args.get("plate", "").strip()
    user_type = request.args.get("type",  "").strip()
    date_from = request.args.get("from",  "")
    date_to   = request.args.get("to",    "")

    query  = "SELECT * FROM sessions WHERE 1=1"
    params = []

    if uid:
        query += " AND uid LIKE ?"
        params.append(f"%{uid}%")
    if plate:
        query += " AND plate LIKE ?"
        params.append(f"%{plate}%")
    if user_type == "resident":
        query += " AND name NOT LIKE 'Guest%'"
    elif user_type == "guest":
        query += " AND name LIKE 'Guest%'"
    if date_from:
        query += " AND date(start_time) >= date(?)"
        params.append(date_from)
    if date_to:
        query += " AND date(end_time) <= date(?)"
        params.append(date_to)

    query += " ORDER BY id DESC"

    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute(query, params)
    data = c.fetchall()
    conn.close()

    return render_template("sessions.html", sessions=data, filters={
        "uid": uid, "plate": plate, "type": user_type,
        "from": date_from, "to": date_to,
    })


# ─── Lịch sử log ──────────────────────────────

@sessions_bp.route("/logs")
def get_logs():
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute("SELECT time, uid, name, plate, direction FROM logs ORDER BY id DESC LIMIT 20")
    data = c.fetchall()
    conn.close()
    return jsonify(data)


# ─── Thanh toán tiền mặt ──────────────────────

@sessions_bp.route("/api/pay/cash/<plate>", methods=["POST"])
def pay_cash(plate):
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()

    c.execute(
        "SELECT id FROM sessions WHERE plate=? AND status='OUT' ORDER BY id DESC LIMIT 1",
        (plate,)
    )
    row = c.fetchone()

    if row:
        c.execute("UPDATE sessions SET status='PAID_CASH' WHERE id=?", (row[0],))
        conn.commit()
        conn.close()
        msg = f"💵 Xe {plate} đã thanh toán tiền mặt"
        print("[DB]", msg)
        return jsonify({"success": True, "message": msg}), 200

    conn.close()
    return jsonify({"success": False,
                    "message": f"Không tìm thấy phiên gửi xe đang chờ thanh toán cho {plate}"}), 404


# ─── Xác nhận QR thủ công ─────────────────────

@sessions_bp.route("/api/pay/qr/<plate>", methods=["POST"])
def pay_qr_manual(plate):
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    try:
        c.execute(
            "SELECT id FROM sessions WHERE plate=? AND status='OUT' ORDER BY id DESC LIMIT 1",
            (plate,)
        )
        row = c.fetchone()
        if row:
            c.execute("UPDATE sessions SET status='PAID_QR' WHERE id=?", (row[0],))
            conn.commit()
            msg = f"✅ Đã xác nhận chuyển khoản cho xe {plate}"
            print("[DB]", msg)
            return jsonify({"success": True, "message": msg}), 200

        return jsonify({"success": False,
                        "message": f"Không tìm thấy phiên gửi hợp lệ cho xe {plate}"}), 404
    except Exception as e:
        print("[ERROR]", e)
        return jsonify({"success": False, "message": f"Lỗi máy chủ: {e}"}), 500
    finally:
        conn.close()


# ─── Webhook SePay (QR tự động) ───────────────

@sessions_bp.route("/api/webhook-receiver", methods=["POST"])
def webhook_receiver():
    data        = request.json
    amount      = data.get("amount")
    description = data.get("description", "")
    status      = data.get("status")

    print("[WEBHOOK] Nhận dữ liệu:", data)

    # Trích biển số từ nội dung chuyển khoản
    plate = None
    match = re.search(r"\b\d{2}[A-Z]-?\d{4,5}\b", description)
    if match:
        plate = match.group(0)

    if status == "completed" and plate:
        conn = sqlite3.connect(DB_FILE)
        c    = conn.cursor()
        c.execute("""
            UPDATE sessions
            SET status='PAID_QR', fee=?
            WHERE plate=? AND status='OUT'
            ORDER BY id DESC LIMIT 1
        """, (amount, plate))
        conn.commit()
        conn.close()
        print(f"[DB] 💳 Xe {plate} đã chuyển khoản {amount}đ")

    return jsonify({"success": True, "message": "Webhook OK"}), 200
