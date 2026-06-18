"""
routes/camera_api.py
====================
API cho phép frontend đổi camera IN / OUT đang dùng mà không cần restart server.
"""

import cv2

from flask import Blueprint, jsonify, request

from hardware.camera import (
    cap_in, cap_out,
    cam_swap_lock,
    _init_camera,
)
import hardware.camera as cam_state   # để ghi lại biến toàn cục cap_in / cap_out

camera_api_bp = Blueprint("camera_api", __name__)

_cam_in_source  = 0
_cam_out_source = 2


@camera_api_bp.route("/api/camera/list")
def camera_list():
    """Trả về các index phổ biến (frontend tự chọn)."""
    return jsonify({"available": [0, 1, 2]})


@camera_api_bp.route("/api/camera/config")
def camera_config():
    return jsonify({
        "cam_in":         _cam_in_source,
        "cam_out":        _cam_out_source,
        "cam_in_opened":  cam_state.cap_in.isOpened()  if cam_state.cap_in  else False,
        "cam_out_opened": cam_state.cap_out.isOpened() if cam_state.cap_out else False,
    })


@camera_api_bp.route("/api/camera/set", methods=["POST"])
def camera_set():
    global _cam_in_source, _cam_out_source

    which = request.form.get("which", "").strip()
    index = request.form.get("index", "").strip()

    if which not in ("in", "out"):
        return jsonify({"success": False, "message": "Tham số 'which' phải là 'in' hoặc 'out'"}), 400

    try:
        index = int(index)
    except ValueError:
        pass   # giữ nguyên string cho URL rtsp/http

    new_cap = cv2.VideoCapture(index)
    if not new_cap.isOpened():
        return jsonify({"success": False, "message": f"Không thể mở camera: {index}"}), 400

    new_cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    new_cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    new_cap.set(cv2.CAP_PROP_FOCUS, 0)

    with cam_swap_lock:
        if which == "in":
            if cam_state.cap_in is not None:
                cam_state.cap_in.release()
            cam_state.cap_in = new_cap
            _cam_in_source   = index
            msg = f"✅ Đã đổi Camera IN sang: {index}"
        else:
            if cam_state.cap_out is not None:
                cam_state.cap_out.release()
            cam_state.cap_out = new_cap
            _cam_out_source   = index
            msg = f"✅ Đã đổi Camera OUT sang: {index}"

    print(f"[CAMERA] {msg}")
    return jsonify({"success": True, "message": msg})
