import os
import json
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from openai import OpenAI

# Tải biến môi trường từ file .env
load_dotenv()

# Khởi tạo ứng dụng FastAPI
app = FastAPI(
    title="PTIT AI Integration API",
    description="REST API tích hợp ChatClient và Kích hoạt Tool Calling (Function Calling)",
    version="1.0.0"
)

# ==========================================
# 1. ĐỊNH NGHĨA CÁC TOOLS (FUNCTION CALLING)
# ==========================================

def get_weather(location: str) -> str:
    """Hàm giả lập lấy thông tin thời tiết cho một địa điểm."""
    mock_weather_db = {
        "hà nội": "Nhiệt độ 28°C, trời nhiều mây, độ ẩm 75%.",
        "hồ chí minh": "Nhiệt độ 34°C, trời nắng gắt, độ ẩm 60%.",
        "đà nẵng": "Nhiệt độ 30°C, có mưa rào rải rác.",
    }
    loc_lower = location.lower().strip()
    for city, info in mock_weather_db.items():
        if city in loc_lower:
            return f"Thời tiết tại {location}: {info}"
    return f"Thời tiết tại {location}: Nhiệt độ 25°C, thời tiết bình thường."

def convert_currency(amount: float, from_curr: str, to_curr: str) -> str:
    """Hàm giả lập quy đổi tỷ giá tiền tệ."""
    rates = {
        ("USD", "VND"): 25400,
        ("EUR", "VND"): 27000,
        ("VND", "USD"): 1 / 25400,
    }
    key = (from_curr.upper(), to_curr.upper())
    if key in rates:
        converted = amount * rates[key]
        return f"{amount} {from_curr.upper()} = {converted:,.2f} {to_curr.upper()}"
    return f"Không tìm thấy tỷ giá từ {from_curr} sang {to_curr}."

# Danh sách Schema của các Tools theo định chuẩn OpenAI Function Calling
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Tra cứu thông tin thời tiết hiện tại của một thành phố/địa điểm.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "Tên thành phố hoặc địa điểm (ví dụ: Hà Nội, Hồ Chí Minh)"
                    }
                },
                "required": ["location"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "convert_currency",
            "description": "Quy đổi số tiền giữa hai loại tiền tệ.",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {
                        "type": "number",
                        "description": "Số tiền cần quy đổi"
                    },
                    "from_curr": {
                        "type": "string",
                        "description": "Mã tiền tệ gốc (ví dụ: USD, EUR, VND)"
                    },
                    "to_curr": {
                        "type": "string",
                        "description": "Mã tiền tệ đích (ví dụ: VND, USD)"
                    }
                },
                "required": ["amount", "from_curr", "to_curr"]
            }
        }
    }
]

# Map tên hàm với function thực tế
AVAILABLE_TOOLS = {
    "get_weather": get_weather,
    "convert_currency": convert_currency
}

# ==========================================
# 2. KHỞI TẠO CHATCLIENT SERVICE
# ==========================================

class ChatClientService:
    """Service xử lý tương tác với LLM và tự động thực thi Tool Calling."""

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            # Nếu không có API Key, client vẫn khởi tạo nhưng cần thông báo khi gọi
            self.client = None
        else:
            self.client = OpenAI(api_key=api_key)

    def process_chat(self, user_message: str) -> Dict[str, Any]:
        """
        Gửi yêu cầu đến LLM, tự động bắt sự kiện Tool Calling,
        thực thi Tool và phản hồi lại kết quả cuối cùng cho người dùng.
        """
        if not self.client:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Chưa cấu hình OPENAI_API_KEY trong môi trường."
            )

        messages = [
            {"role": "system", "content": "Bạn là trợ lý AI hữu ích. Hãy trả lời ngắn gọn, chính xác bằng tiếng Việt."},
            {"role": "user", "content": user_message}
        ]

        tools_executed = []

        try:
            # Lần gọi thứ 1: Gửi tin nhắn và kèm theo danh sách Tools
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto"
            )

            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls

            # Kiểm tra xem LLM có yêu cầu gọi Tool (Tool Calling) hay không
            if tool_calls:
                messages.append(response_message)  # Lưu lại phản hồi của model chứa tool_calls

                # Lặp qua tất cả các tool mà LLM muốn gọi
                for tool_call in tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    # Thực thi hàm tương ứng bên phía backend
                    if function_name in AVAILABLE_TOOLS:
                        tool_function = AVAILABLE_TOOLS[function_name]
                        tool_result = tool_function(**function_args)
                        tools_executed.append({
                            "tool_name": function_name,
                            "arguments": function_args,
                            "result": tool_result
                        })

                        # Thêm kết quả của Tool vào lịch sử hội thoại
                        messages.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": function_name,
                            "content": str(tool_result),
                        })

                # Lần gọi thứ 2: Gửi lại kết quả Tool cho LLM để tổng hợp câu trả lời cuối cùng
                second_response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages
                )
                final_content = second_response.choices[0].message.content
            else:
                final_content = response_message.content

            return {
                "answer": final_content,
                "tools_called": tools_executed
            }

        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Lỗi khi xử lý ChatClient: {str(e)}"
            )

# Khởi tạo instance của ChatClientService
chat_service = ChatClientService()

# ==========================================
# 3. PYDANTIC MODELS FOR API
# ==========================================

class ChatRequest(BaseModel):
    message: str = Field(..., description="Câu hỏi hoặc yêu cầu từ người dùng", example="Thời tiết Hà Nội hôm nay thế nào và 100 USD bằng bao nhiêu VND?")

class ToolExecutionDetail(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    result: str

class ChatResponse(BaseModel):
    success: bool = True
    answer: str
    tools_called: Optional[List[ToolExecutionDetail]] = []

# ==========================================
# 4. REST API ENDPOINTS
# ==========================================

@app.get("/", tags=["Health Check"])
def root():
    return {"status": "ok", "message": "PTIT AI Integration API is running"}

@app.post("/api/v1/chat", response_model=ChatResponse, tags=["Chat"])
def chat_endpoint(request: ChatRequest):
    """
    Endpoint chính tiếp nhận message từ client, kích hoạt ChatClient và Tool Calling nếu cần.
    """
    if not request.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tin nhắn không được để trống."
        )

    result = chat_service.process_chat(user_message=request.message)

    return ChatResponse(
        success=True,
        answer=result["answer"],
        tools_called=result["tools_called"]
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)