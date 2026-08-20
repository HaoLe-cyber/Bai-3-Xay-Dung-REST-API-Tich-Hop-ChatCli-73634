# REST API Integration with ChatClient & Tool Calling

## Mô tả
Dự án được triển khai cho bài tập **[PTIT - K24 - AI_Integration] Session 02**.
Hệ thống cung cấp REST API xây dựng bằng **FastAPI** (Python), tích hợp **ChatClient** kết nối với OpenAI LLM (`gpt-4o-mini`) và tự động kích hoạt **Tool Calling (Function Calling)** khi người dùng yêu cầu tra cứu thông tin đặc thù.

### Các Tool được hỗ trợ sẵn:
1. `get_weather`: Tra cứu thời tiết hiện tại của một địa điểm.
2. `convert_currency`: Quy đổi tỷ giá tiền tệ (USD, EUR, VND).

---

## Cấu trúc thư mục
```text
.
├── main.py            # Code chính chứa REST API, ChatClient Service và Tool definitions
├── requirements.txt   # Các thư viện phụ thuộc
├── .env.example       # File mẫu cấu hình biến môi trường
└── README.md          # Hướng dẫn sử dụng
```

---

## Hướng dẫn cài đặt và chạy ứng dụng

### 1. Chuẩn bị môi trường
Yêu cầu Python 3.9 trở lên.

```bash
# Tạo môi trường ảo (Virtual environment)
python -m venv venv

# Kích hoạt môi trường ảo
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
```

### 2. Cấu hình biến môi trường
Tạo file `.env` từ file mẫu `.env.example` và điền OpenAI API Key của bạn:

```bash
cp .env.example .env
```

Mở file `.env` và cập nhật:
```env
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxxxxxxxxxx
```

### 3. Chạy Server
```bash
python main.py
# Hoặc chạy bằng uvicorn trực tiếp:
# uvicorn main:app --reload --port 8000
```

Server sẽ khởi chạy tại URL: `http://localhost:8000`

---

## Hướng dẫn Test REST API

### 1. Truy cập Swagger UI Auto-Docs
Mở trình duyệt và truy cập: `http://localhost:8000/docs`

### 2. Sử dụng cURL test Endpoint `/api/v1/chat`

**Test câu hỏi kích hoạt đồng thời 2 Tools:**
```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/chat' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
  "message": "Thời tiết ở Hà Nội hôm nay thế nào và 100 USD bằng bao nhiêu VND?"
}'
```

**Kết quả phản hồi mẫu (JSON):**
```json
{
  "success": true,
  "answer": "Thời tiết tại Hà Nội hôm nay có nhiệt độ 28°C, trời nhiều mây và độ ẩm khoảng 75%.\n\nVề tỷ giá, 100 USD hiện tương đương 2,540,000.00 VND.",
  "tools_called": [
    {
      "tool_name": "get_weather",
      "arguments": {
        "location": "Hà Nội"
      },
      "result": "Thời tiết tại Hà Nội: Nhiệt độ 28°C, trời nhiều mây, độ ẩm 75%."
    },
    {
      "tool_name": "convert_currency",
      "arguments": {
        "amount": 100,
        "from_curr": "USD",
        "to_curr": "VND"
      },
      "result": "100.0 USD = 2,540,000.00 VND"
    }
  ]
}
```

---

## Giải thích Code

1. **Schema Định nghĩa Tools (`TOOLS_SCHEMA`)**: Định nghĩa cấu trúc các hàm theo chuẩn JSON Schema của OpenAI để LLM hiểu được các tham số đầu vào và vai trò của từng hàm.
2. **Luồng xử lý 2-pass (Tool Calling Loop)**:
   - **Pass 1**: `ChatClient` gửi tin nhắn kèm danh sách `tools`. Nếu câu hỏi yêu cầu dữ liệu thực tế, LLM trả về thông tin `tool_calls` chứa tên hàm và tham số đã bóc tách.
   - **Thực thi**: Service thực thi trực tiếp các hàm Python cục bộ tương ứng (`get_weather`, `convert_currency`).
   - **Pass 2**: `ChatClient` phản hồi kết quả của hàm lại cho LLM để LLM tổng hợp thành câu trả lời tự nhiên nhất cho người dùng.
3. **Chuẩn hóa REST API**: Dùng FastAPI cùng Pydantic để validate dữ liệu đầu vào và đầu ra, tự động sinh tài liệu Swagger UI chuẩn OpenAPI.