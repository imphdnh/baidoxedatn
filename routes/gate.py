"""
routes/gate.py
==============
Điều khiển thủ công barrier và LED từ giao diện web.
"""

from flask import Blueprint, jsonify
from hardware.serial_comm import (
    arduino_in, arduino_out,
    serial_lock_in, serial_lock_out,
    safe_write,
)

gate_bp = Blueprint("gate", __name__)


# ─── Helper ───────────────────────────────────

def _get_ser_and_lock(gate: str):
    if gate == "in":
        return arduino_in, serial_lock_in
    return arduino_out, serial_lock_out


def open_gate(gate: str = "in"):
    ser, lock = _get_ser_and_lock(gate)
    safe_write(ser, lock, "OPEN_GATE")
    print(f"[MANUAL] Sent OPEN_GATE to Arduino {gate.upper()}")


def close_gate(gate: str = "in"):
    ser, lock = _get_ser_and_lock(gate)
    safe_write(ser, lock, "CLOSE_GATE")
    print(f"[MANUAL] Sent CLOSE_GATE to Arduino {gate.upper()}")


# ─── Routes ───────────────────────────────────

@gate_bp.route("/gate/<direction>/<action>", methods=["POST"])
def control_gate(direction, action):
    if direction not in ("in", "out") or action not in ("open", "close"):
        return jsonify({"error": "Invalid command"}), 400

    if action == "open":
        open_gate(direction)
    else:
        close_gate(direction)

    return jsonify({"status": f"Gate {direction} {action}ed successfully"})


@gate_bp.route("/led/toggle", methods=["POST"])
def toggle_led():
    safe_write(arduino_out, serial_lock_out, "TOGGLE_LED")
    print("[WEB] Sent TOGGLE_LED to Arduino OUT")
    return jsonify({"status": "LED toggled"})
