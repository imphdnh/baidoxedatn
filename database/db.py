"""
database/db.py
==============
Chịu trách nhiệm toàn bộ thao tác với SQLite:
  - Khởi tạo / nâng cấp schema
  - Ghi log lượt ra vào
  - Quản lý phiên gửi xe (sessions): tạo, cập nhật, tính phí
"""

import sqlite3
from datetime import datetime
from config import DB_FILE, FEE_FIRST_HOUR, FEE_EXTRA_HOUR


# ─────────────────────────────────────────────
#  Schema
# ─────────────────────────────────────────────

def init_db():
    """Tạo bảng logs nếu chưa có. Bật WAL mode cho hiệu năng tốt hơn."""
    conn = sqlite3.connect(DB_FILE)
    # WAL: cho phép đọc song song khi đang ghi, tránh lỗi "Database locked"
    conn.execute("PRAGMA journal_mode=WAL")
    # NORMAL: chập nhận rảo rói nhỏ đổi lấy tốc độ ghi nhanh hơn
    conn.execute("PRAGMA synchronous=NORMAL")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            time      TEXT,
            uid       TEXT,
            name      TEXT,
            plate     TEXT,
            direction TEXT
        )
    """)
    conn.commit()
    conn.close()


def upgrade_db():
    """Tạo thêm bảng sessions và rfid_cards nếu chưa có."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    # Lượt gửi xe
    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            uid        TEXT,
            name       TEXT,
            plate      TEXT,
            start_time TEXT,
            end_time   TEXT,
            duration   REAL,
            fee        REAL,
            status     TEXT DEFAULT 'IN'   -- IN | OUT | PAID_CASH | PAID_QR
        )
    """)

    # Thẻ RFID
    c.execute("""
        CREATE TABLE IF NOT EXISTS rfid_cards (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            uid        TEXT UNIQUE,
            owner_name TEXT,
            plate      TEXT,
            user_type  TEXT,               -- resident / guest
            status     TEXT DEFAULT 'active'  -- active / inactive
        )
    """)

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
#  Log
# ─────────────────────────────────────────────

def save_log(uid: str, name: str, plate: str, direction: str):
    """Ghi 1 lượt ra/vào vào bảng logs."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "INSERT INTO logs (time, uid, name, plate, direction) VALUES (?, ?, ?, ?, ?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), uid, name, plate, direction)
    )
    conn.commit()
    conn.close()
    print(f"[DB] Saved: {uid}, {name}, {plate}, {direction}")


# ─────────────────────────────────────────────
#  Phí gửi xe
# ─────────────────────────────────────────────

def calc_fee(duration_min: float) -> float:
    """Tính phí gửi xe theo số phút đã gửi."""
    duration_hr = duration_min / 60
    if duration_hr <= 1:
        return FEE_FIRST_HOUR
    return FEE_FIRST_HOUR + (duration_hr - 1) * FEE_EXTRA_HOUR


# ─────────────────────────────────────────────
#  Session (phiên gửi xe)
# ─────────────────────────────────────────────

def handle_session(uid: str, name: str, plate: str, direction: str):
    """
    Tạo phiên mới khi xe vào (IN) hoặc đóng phiên & tính tiền khi xe ra (OUT).
    """
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if direction == "In":
        c.execute(
            "INSERT INTO sessions (uid, name, plate, start_time, status) VALUES (?, ?, ?, ?, 'IN')",
            (uid, name, plate, now)
        )
        print(f"[SESSION] Xe {plate} vào lúc {now}")

    elif direction == "Out":
        c.execute(
            "SELECT id, start_time FROM sessions WHERE uid=? AND plate=? AND status='IN' ORDER BY id DESC LIMIT 1",
            (uid, plate)
        )
        row = c.fetchone()
        if row:
            session_id, start_time = row
            start_dt   = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
            end_dt     = datetime.now()
            duration   = (end_dt - start_dt).total_seconds() / 60   # phút
            fee        = calc_fee(duration)

            c.execute(
                "UPDATE sessions SET end_time=?, duration=?, fee=?, status='OUT' WHERE id=?",
                (end_dt.strftime("%Y-%m-%d %H:%M:%S"), duration, fee, session_id)
            )
            print(f"[SESSION] Xe {plate} ra lúc {end_dt}, {duration:.1f} phút, phí {fee:.0f}đ")
        else:
            print(f"[WARN] Không tìm thấy lượt gửi đang mở cho UID {uid} - biển {plate}")

    conn.commit()
    conn.close()
