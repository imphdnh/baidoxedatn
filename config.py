# ==================== config.py ====================
# Tập trung toàn bộ cấu hình của hệ thống vào đây.
# Khi cần thay đổi (COM port, giá tiền, giới hạn slot...) chỉ cần sửa file này.

# --- Database ---
DB_FILE = "parking.db"

# --- Serial / COM port ---
COM_IN  = "COM3"   # ESP32 cổng VÀO
COM_OUT = "COM8"   # ESP32 cổng RA
BAUD_RATE = 9600

# --- Camera ---
CAM_IN_INDEX  = 0
CAM_OUT_INDEX = 1

# --- OCR ---
OCR_SKIP  = 5      # Chỉ chạy OCR mỗi N frame
OCR_WIDTH = 640    # Resize frame trước khi OCR

# --- Nhận diện biển số ---
PLATE_PATTERN   = r"^\d{2}[A-Z]-?\d{4,5}$"
REQUIRED_COUNT  = 3     # Số lần liên tiếp để xác nhận biển số
PLATE_TIMEOUT   = 2     # Giây reset last_plate

# --- RFID scan ---
SCAN_TIMEOUT = 15       # Giây tối đa chờ quét thẻ

# --- Bãi xe ---
TOTAL_SLOTS = 4

# --- Phí gửi xe ---
FEE_FIRST_HOUR   = 5000     # 5.000đ cho giờ đầu
FEE_EXTRA_HOUR   = 3000     # 3.000đ cho mỗi giờ tiếp theo

# --- Flask ---
SECRET_KEY = "secret123"    # Thay bằng secret mạnh trên production
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000
