"""
routes/rfid.py
==============
Tất cả API liên quan đến quản lý thẻ RFID:
  - Trang quản lý (/rfid)
  - CRUD thẻ: list, add, delete, update, enable/disable
  - Luồng quét thẻ mới: start, poll, cancel
"""

import time
import sqlite3

from flask import Blueprint, jsonify, render_template, request

from config import DB_FILE, SCAN_TIMEOUT
from hardware.serial_comm import (
    send_to_both, safe_write,
    arduino_in, serial_lock_in,
    _sanitize_field,
)
import hardware.serial_comm as serial_state   # để đọc/ghi biến runtime

rfid_bp = Blueprint("rfid", __name__)


# ─── Trang RFID ───────────────────────────────

@rfid_bp.route("/rfid")
def rfid_page():
    return render_template("rfid.html")


# ─── Danh sách thẻ ────────────────────────────

@rfid_bp.route("/api/rfid/list")
def rfid_list():
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute("""
        SELECT uid, owner_name, plate, user_type, status
        FROM rfid_cards
        ORDER BY id DESC
    """)
    rows = c.fetchall()
    conn.close()

    data = [
        {"uid": r[0], "owner_name": r[1], "plate": r[2], "user_type": r[3], "status": r[4]}
        for r in rows
    ]
    return jsonify(data)


# ─── Thêm thẻ ─────────────────────────────────

@rfid_bp.route("/api/rfid/add", methods=["POST"])
def rfid_add():
    uid       = request.form.get("uid",        "").strip()
    owner     = request.form.get("owner_name", "").strip()
    plate     = request.form.get("plate",      "").strip()
    user_type = request.form.get("user_type",  "guest").strip()

    if not uid:
        return jsonify({"success": False, "message": "UID không được để trống"}), 400

    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    try:
        c.execute(
            "INSERT INTO rfid_cards (uid, owner_name, plate, user_type, status) VALUES (?, ?, ?, ?, 'active')",
            (uid, owner, plate, user_type)
        )
        conn.commit()

        cmd = "ADD|{}|{}|{}|{}|active".format(
            _sanitize_field(uid), _sanitize_field(owner),
            _sanitize_field(plate), _sanitize_field(user_type)
        )
        send_to_both(cmd)

        msg = f"Đã thêm thẻ {uid}"
        print("[RFID]", msg)
        return jsonify({"success": True, "message": msg}), 200

    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": f"UID {uid} đã tồn tại"}), 409
    except Exception as e:
        return jsonify({"success": False, "message": f"Lỗi: {e}"}), 500
    finally:
        conn.close()


# ─── Xóa thẻ ──────────────────────────────────

@rfid_bp.route("/api/rfid/delete/<uid>", methods=["DELETE"])
def rfid_delete(uid):
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute("DELETE FROM rfid_cards WHERE uid=?", (uid,))
    conn.commit()
    conn.close()

    send_to_both("DELETE|{}".format(_sanitize_field(uid)))
    return jsonify({"success": True, "message": f"🗑 Đã xóa thẻ {uid}"}), 200


# ─── Khóa / Mở khóa thẻ ──────────────────────

@rfid_bp.route("/api/rfid/disable/<uid>", methods=["POST"])
def rfid_disable(uid):
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute("UPDATE rfid_cards SET status='inactive' WHERE uid=?", (uid,))
    conn.commit()
    conn.close()
    send_to_both("DISABLE|{}".format(_sanitize_field(uid)))
    return jsonify({"success": True, "message": f"🔒 Đã khóa thẻ {uid}"}), 200


@rfid_bp.route("/api/rfid/enable/<uid>", methods=["POST"])
def rfid_enable(uid):
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute("UPDATE rfid_cards SET status='active' WHERE uid=?", (uid,))
    conn.commit()
    conn.close()
    send_to_both("ENABLE|{}".format(_sanitize_field(uid)))
    return jsonify({"success": True, "message": f"🔓 Đã mở khóa thẻ {uid}"}), 200


# ─── Cập nhật thẻ ─────────────────────────────

@rfid_bp.route("/api/rfid/update/<uid>", methods=["POST"])
def rfid_update(uid):
    uid       = uid.strip()
    owner     = request.form.get("owner_name", "").strip()
    plate     = request.form.get("plate",      "").strip()
    user_type = request.form.get("user_type",  "guest").strip()

    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()
    c.execute("SELECT id FROM rfid_cards WHERE uid=?", (uid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"success": False, "message": f"Không tìm thấy thẻ {uid}"}), 404

    c.execute(
        "UPDATE rfid_cards SET owner_name=?, plate=?, user_type=? WHERE uid=?",
        (owner, plate, user_type, uid)
    )
    conn.commit()
    conn.close()

    cmd = "UPDATE|{}|{}|{}|{}".format(
        _sanitize_field(uid), _sanitize_field(owner),
        _sanitize_field(plate), _sanitize_field(user_type)
    )
    send_to_both(cmd)

    msg = f"Đã cập nhật thẻ {uid}"
    print("[RFID]", msg)
    return jsonify({"success": True, "message": msg}), 200


# ─── Quét thẻ mới ─────────────────────────────

@rfid_bp.route("/api/rfid/scan/start", methods=["POST"])
def start_rfid_scan():
    serial_state.scan_enabled     = True
    serial_state.scan_start_time  = time.time()
    serial_state.scan_result      = None
    serial_state.last_scanned_uid = None
    send_to_both("SCAN_ON")
    return jsonify({"ok": True})


@rfid_bp.route("/api/rfid/scan/poll")
def poll_rfid_scan():
    # Kiểm tra timeout
    if serial_state.scan_enabled and time.time() - serial_state.scan_start_time > SCAN_TIMEOUT:
        serial_state.scan_enabled = False
        serial_state.scan_result  = "timeout"
        send_to_both("SCAN_OFF")

    if not serial_state.scan_enabled and serial_state.scan_result is None:
        return jsonify({"status": "idle"})

    if serial_state.scan_result is None:
        return jsonify({"status": "waiting"})

    return jsonify({"status": serial_state.scan_result, "uid": serial_state.last_scanned_uid})


@rfid_bp.route("/api/rfid/scan/cancel", methods=["POST"])
def cancel_rfid_scan():
    serial_state.scan_enabled     = False
    serial_state.scan_result      = None
    serial_state.last_scanned_uid = None
    send_to_both("SCAN_OFF")
    return jsonify({"ok": True})
