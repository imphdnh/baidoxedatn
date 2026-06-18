"""
routes/dashboard.py
===================
Trang dashboard tổng quan và API dữ liệu biểu đồ.
"""

import sqlite3

from flask import Blueprint, jsonify, render_template

from config import DB_FILE, TOTAL_SLOTS

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@dashboard_bp.route("/api/dashboard-data")
def dashboard_data():
    conn = sqlite3.connect(DB_FILE)
    c    = conn.cursor()

    # Xe đang trong bãi
    c.execute("SELECT COUNT(*) FROM sessions WHERE status='IN'")
    in_count = c.fetchone()[0]

    # Xe đã ra
    c.execute("SELECT COUNT(*) FROM sessions WHERE status IN ('OUT','PAID_CASH','PAID_QR')")
    out_count = c.fetchone()[0]

    # Doanh thu hôm nay
    c.execute("SELECT IFNULL(SUM(fee),0) FROM sessions WHERE date(end_time)=date('now')")
    revenue_today = c.fetchone()[0]

    # Hôm nay: lượt vào / ra
    c.execute("SELECT COUNT(*) FROM sessions WHERE date(start_time)=date('now')")
    in_today = c.fetchone()[0]
    c.execute("""
        SELECT COUNT(*) FROM sessions
        WHERE date(end_time)=date('now') AND status IN ('OUT','PAID_CASH','PAID_QR')
    """)
    out_today = c.fetchone()[0]

    # Tổng lịch sử
    c.execute("SELECT COUNT(*) FROM sessions")
    in_total = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM sessions WHERE status IN ('OUT','PAID_CASH','PAID_QR')")
    out_total = c.fetchone()[0]
    c.execute("SELECT IFNULL(SUM(fee),0) FROM sessions")
    revenue_total = c.fetchone()[0]

    # Chart: lượt vào 7 ngày
    c.execute("""
        SELECT date(start_time), COUNT(*) FROM sessions
        WHERE date(start_time) >= date('now','-7 day')
        GROUP BY date(start_time)
    """)
    rows  = c.fetchall()
    dates  = [r[0] for r in rows]
    counts = [r[1] for r in rows]

    # Chart: lượt ra 7 ngày
    c.execute("""
        SELECT date(end_time), COUNT(*) FROM sessions
        WHERE end_time IS NOT NULL
          AND date(end_time) >= date('now','-7 day')
          AND status IN ('OUT','PAID_CASH','PAID_QR')
        GROUP BY date(end_time)
    """)
    out_map      = {r[0]: r[1] for r in c.fetchall()}
    out_counts_7d = [out_map.get(d, 0) for d in dates]

    # Chart: doanh thu 7 ngày
    c.execute("""
        SELECT date(end_time), IFNULL(SUM(fee),0) FROM sessions
        WHERE end_time IS NOT NULL
          AND date(end_time) >= date('now','-7 day')
          AND status IN ('OUT','PAID_CASH','PAID_QR')
        GROUP BY date(end_time)
    """)
    rev_map     = {r[0]: r[1] for r in c.fetchall()}
    revenue_7d  = [rev_map.get(d, 0) for d in dates]

    # Pie: thanh toán
    c.execute("""
        SELECT
            SUM(CASE WHEN status='PAID_CASH' THEN 1 ELSE 0 END),
            SUM(CASE WHEN status='PAID_QR'   THEN 1 ELSE 0 END),
            SUM(CASE WHEN status IN ('OUT','IN') THEN 1 ELSE 0 END)
        FROM sessions
    """)
    paid_cash, paid_qr, unpaid = c.fetchone()

    # Pie: trạng thái phiên
    c.execute("""
        SELECT
            SUM(CASE WHEN status='IN'        THEN 1 ELSE 0 END),
            SUM(CASE WHEN status='OUT'       THEN 1 ELSE 0 END),
            SUM(CASE WHEN status='PAID_CASH' THEN 1 ELSE 0 END),
            SUM(CASE WHEN status='PAID_QR'   THEN 1 ELSE 0 END)
        FROM sessions
    """)
    st_in, st_out_unpaid, st_cash, st_qr = c.fetchone()

    conn.close()

    return jsonify({
        "in_count":      in_count,
        "out_count":     out_count,
        "available":     TOTAL_SLOTS - in_count,
        "revenue_today": revenue_today,
        "in_today":      in_today,
        "out_today":     out_today,
        "in_total":      in_total,
        "out_total":     out_total,
        "revenue_total": revenue_total,
        "chart_labels":  dates,
        "chart_values":  counts,
        "pie_data": {
            "cash":   paid_cash or 0,
            "qr":     paid_qr   or 0,
            "unpaid": unpaid    or 0,
        },
        "chart_out_values":     out_counts_7d,
        "chart_revenue_values": revenue_7d,
        "status_pie": {
            "in":         st_in          or 0,
            "out_unpaid": st_out_unpaid  or 0,
            "cash":       st_cash        or 0,
            "qr":         st_qr          or 0,
        },
    })
