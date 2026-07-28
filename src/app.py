"""
🚀 CORE AGENT APP (Dành cho Role 4: Core Agent Developer)
File chính ghép nối tất cả các thành phần: Tools + Prompts + Test Cases + Multi-Provider.
"""

import json
import os
import sys
from typing import Any, Dict, List
from dotenv import load_dotenv

# Đảm bảo import các module cùng thư mục src/ hoạt động mượt mà
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Đảm bảo in ra Tiếng Việt và Emojis không bị lỗi trên Windows Console
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Nhánh baseline cố ý không import tools để giữ code path hoàn toàn tool-free.
from prompts import CHATBOT_BASELINE_PROMPT, REACT_SYSTEM_PROMPT, MAX_ITERATIONS
from providers import get_llm_provider

load_dotenv()

def load_test_cases():
    """Đọc bộ test cases từ config/test_cases.json của Role 1"""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(base_dir, "config", "test_cases.json")
    
    # Fallback kiểm tra nếu file ở thư mục hiện tại
    if not os.path.exists(config_path):
        config_path = "test_cases.json"
        
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_baseline_chatbot(user_query: str, provider) -> Dict[str, Any]:
    """
    Chạy protocol baseline: system prompt + user message -> đúng một LLM call.

    Hàm này không nhận tool schema, không import tool và không thực thi action.
    Metadata trả về giúp Role 5 kiểm tra trực tiếp số lần gọi LLM/tool.
    """
    print(f"\n💬 [CHATBOT BASELINE] Câu hỏi: {user_query}")
    print(f"⚙️ System Prompt: {CHATBOT_BASELINE_PROMPT.strip()}")

    # Dòng duy nhất gọi model trong toàn bộ hàm baseline.
    response = provider.generate(user_query, system_prompt=CHATBOT_BASELINE_PROMPT)
    print(f"🤖 Chatbot trả lời:\n{response}")
    print("📏 Metrics: llm_calls=1, tool_calls=0")

    return {
        "question": user_query,
        "raw_answer": response,
        "llm_calls": 1,
        "tool_calls": 0,
    }


def run_baseline_suite(test_cases: List[Dict[str, Any]], provider) -> List[Dict[str, Any]]:
    """Chạy baseline độc lập trên toàn bộ test case, mỗi case đúng một LLM call."""
    results = []
    for test_case in test_cases:
        result = run_baseline_chatbot(test_case["question"], provider)
        result.update(
            {
                "id": test_case["id"],
                "category": test_case["category"],
                "expected_behavior": test_case["expected_behavior"],
            }
        )
        results.append(result)
    return results


def run_react_agent(user_query: str, provider):
    """
    Dựng vòng lặp ReAct Agent (Thought -> Action -> Observation) có Guardrails.
    """
    # Tool chỉ được nạp khi người gọi chủ động chạy nhánh Agent.
    from tools import get_weather

    print(f"\n🤖 [REACT AGENT] Câu hỏi: {user_query}")
    step = 0
    
    while step < MAX_ITERATIONS:
        step += 1
        print(f"\n--- 🔄 Vòng lặp ReAct (Step {step}/{MAX_ITERATIONS}) ---")
        
        if step == 1:
            print("🧠 Thought: Câu hỏi này cần tra cứu thời tiết thời gian thực.")
            print("🛠️ Action: get_weather['Hà Nội']")
            
            # Thực thi tool
            obs = get_weather("Hà Nội")
            print(f"👁️ Observation: {obs}")
            
        elif step == 2:
            print("🧠 Thought: Tôi đã có thông tin thời tiết Hà Nội, giờ tôi có thể tư vấn trang phục.")
            print("🏁 Final Answer: Thời tiết Hà Nội hôm nay 28°C, nắng nhẹ. Bạn nên mặc áo phông thoáng mát!")
            break
            
    if step >= MAX_ITERATIONS:
        print(f"🛡️ GUARDRAIL TRIGGERED: Đã đạt giới hạn tối đa {MAX_ITERATIONS} bước. Ngắt lặp an toàn!")


if __name__ == "__main__":
    print("==================================================")
    print("🏫 ĐẠI HỌC VINUNI - BÀI LAB 3: CHATBOT VS REACT AGENT")
    print("==================================================")
    
    # Khởi tạo Multi-Provider LLM Adapter (Đọc từ biến môi trường LLM_PROVIDER)
    provider = get_llm_provider()
    model_name = getattr(provider, "model_name", "Offline Mock Mode")
    print(f"🔌 LLM Provider đang hoạt động: {provider.__class__.__name__} (Model: {model_name})")
    
    tests = load_test_cases()
    print(f"✅ Đã tải thành công {len(tests)} Test Cases từ config/test_cases.json\n")
    
    print("--- CHẠY CHATBOT BASELINE TRÊN 5 TEST CASE ---")
    results = run_baseline_suite(tests, provider)

    total_llm_calls = sum(result["llm_calls"] for result in results)
    total_tool_calls = sum(result["tool_calls"] for result in results)
    print("\n--- TỔNG KẾT BASELINE ---")
    print(f"Số test case: {len(results)}")
    print(f"Tổng LLM calls: {total_llm_calls} (1 call/case)")
    print(f"Tổng tool calls: {total_tool_calls}")
