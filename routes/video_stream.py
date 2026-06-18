"""
routes/video_stream.py
======================
MJPEG streaming endpoint cho 2 camera IN và OUT.

URL sử dụng trong HTML:
    <img src="/video_feed/in"  ...>
    <img src="/video_feed/out" ...>

Trình duyệt tự động duy trì kết nối streaming nhờ chuẩn
multipart/x-mixed-replace — không cần JavaScript reload ảnh.
"""

from flask import Blueprint, Response
from hardware.camera import generate_mjpeg

video_bp = Blueprint("video_stream", __name__)


def _mjpeg_response(which: str) -> Response:
    return Response(
        generate_mjpeg(which),
        mimetype="multipart/x-mixed-replace; boundary=frame",
        # Tắt buffer để frame đến tay client ngay lập tức
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma":        "no-cache",
            "X-Accel-Buffering": "no",   # tắt buffer nếu đứng sau Nginx
        },
    )


@video_bp.route("/video_feed/in")
def video_feed_in():
    """Stream MJPEG camera cổng VÀO."""
    return _mjpeg_response("in")


@video_bp.route("/video_feed/out")
def video_feed_out():
    """Stream MJPEG camera cổng RA."""
    return _mjpeg_response("out")
