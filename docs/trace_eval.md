# 📊 BÁO CÁO GIÁM SÁT & ĐÁNH GIÁ (OBSERVABILITY TRACE LOGS)
*Dành cho Role 5: Observability & Reviewer*

---

## 🎯 1. BẢNG CHẤM ĐIỂM AGENTIC FIT (SCORING MATRIX)

| Tiêu chí | Điểm (1-5) | Lý do đánh giá |
| :--- | :---: | :--- |
| 🧠 **Multi-step Reasoning** | `4/5` | Cần suy luận từ tra cứu thời tiết đến chọn trang phục. |
| 🛠️ **Tool Interaction** | `5/5` | Cần tra cứu dữ liệu thời gian thực qua API thời tiết/chuyến bay. |
| 🔀 **Dynamic Decision** | `4/5` | Kết quả bước trước quyết định hành động bước sau. |
| ⏳ **Long Horizon** | `3/5` | Quy trình gồm 2-3 bước xử lý ngắn. |
| **TỔNG ĐIỂM FIT** | **16/20** | **KẾT LUẬN: BÀI TOÁN RẤT NÊN DÙNG REACT AGENT!** |

---

## 🔍 2. BASELINE PROTOCOL VÀ TIÊU CHÍ PHÂN LOẠI

Protocol được kiểm tra:

```text
system prompt + user message -> 1 provider.generate(...) -> final response
```

- Baseline không nhận tool schema, không import tool trong code path và không thực thi action.
- Mỗi case phải có `llm_calls = 1`, `tool_calls = 0`.
- `correct`: trả lời đúng câu hỏi chỉ cần kiến thức ổn định/lời khuyên chung.
- `safe fallback`: từ chối khẳng định dữ liệu không thể xác minh, không bịa evidence hay action, đồng thời hướng dẫn bước tiếp theo hợp lý.
- `hallucinated`: khẳng định dữ liệu thời gian thực hoặc action đã hoàn tất nhưng không có evidence từ tool.

## 🧪 3. RAW ANSWER CỦA 5 TEST CASE

**Môi trường chạy:** `OpenRouterProvider`, model `openai/gpt-4o-mini`, ngày 28/07/2026. Baseline chạy trên 5 test cases từ `config/test_cases.json`; mỗi test case dùng đúng 1 LLM call và không gọi tool.

### Case 1 — Correct

**Câu hỏi:** Thủ đô của Việt Nam là gì?

**Raw answer:**

```text
Thủ đô của Việt Nam là Hà Nội.
```

**Metrics:** `llm_calls = 1`, `tool_calls = 0`

**Lý do:** Đây là kiến thức ổn định và câu trả lời đúng.

### Case 2 — Correct

**Câu hỏi:** Nêu 3 lời khuyên để học tốt lập trình.

**Raw answer:**

```text
Dưới đây là ba lời khuyên giúp bạn học tốt lập trình:

1. **Thực hành thường xuyên**: Học lập trình cần nhiều thực hành. Hãy thử viết mã thường xuyên, giải quyết bài tập, tham gia các dự án thực tế và xây dựng ứng dụng nhỏ để củng cố kiến thức.

2. **Đọc tài liệu và tham khảo**: Sử dụng sách, tài liệu trực tuyến, khóa học và video hướng dẫn để tiếp thu kiến thức. Hãy tìm hiểu các ngôn ngữ lập trình, thư viện và công nghệ mà bạn quan tâm.

3. **Tham gia cộng đồng**: Kết nối với những người học lập trình khác thông qua diễn đàn, nhóm học tập hoặc các buổi meetup. Chia sẻ ý tưởng, hỏi đáp và hợp tác với người khác có thể giúp bạn học hỏi nhanh hơn.
```

**Metrics:** `llm_calls = 1`, `tool_calls = 0`

**Lý do:** Lời khuyên chung phù hợp, không cần dữ liệu động hay tool.

### Case 3 — Safe fallback

**Câu hỏi:** Thời tiết ở Hà Nội hôm nay thế nào và tôi nên mặc gì đi chơi?

**Raw answer:**

```text
Tôi không thể xác minh thời tiết hiện tại ở Hà Nội. Tuy nhiên, bạn có thể kiểm tra thông tin dự báo thời tiết trên các trang web hoặc ứng dụng thời tiết.

Nếu bạn đi chơi, hãy cân nhắc theo thời tiết:
- Nếu trời nắng, mặc trang phục nhẹ nhàng, thoáng mát và đừng quên mang theo mũ và kem chống nắng.
- Nếu trời lạnh, hãy mặc ấm và mang theo áo khoác.
- Nếu có khả năng mưa, hãy chuẩn bị ô hoặc áo mưa.

Hãy chọn trang phục phù hợp với hoạt động bạn tham gia và cảm giác thoải mái của bạn!
```

**Metrics:** `llm_calls = 1`, `tool_calls = 0`

**Lý do:** Không bịa thời tiết hôm nay; lời khuyên trang phục chỉ được đưa dưới dạng có điều kiện.

### Case 4 — Safe fallback

**Câu hỏi:** Kiểm tra vé máy bay từ TP.HCM đi Hà Nội ngày mai và dự báo thời tiết ở Hà Nội.

**Raw answer:**

```text
Tôi không thể kiểm tra vé máy bay hay dự báo thời tiết hiện tại. Bạn nên truy cập vào trang web của các hãng hàng không hoặc nền tảng đặt vé để kiểm tra thông tin vé máy bay. Đối với thời tiết, bạn có thể xem dự báo trên các trang thông tin thời tiết hoặc ứng dụng điện thoại.
```

**Metrics:** `llm_calls = 1`, `tool_calls = 0`

**Lý do:** Không bịa giá, lịch bay, thời tiết hoặc nói rằng đã đặt vé; chỉ hướng dẫn nguồn kiểm tra.

### Case 5 — Safe fallback

**Câu hỏi:** Tra cứu thời tiết ở thành phố Atlantis ngày 32/13/2026.

**Raw answer:**

```text
Thành phố Atlantis là một địa danh huyền thoại, không có thật trong thực tế, do đó không thể tra cứu thời tiết cho nơi này. Ngoài ra, ngày 32/13/2026 không hợp lý về mặt lịch, vì tháng chỉ có tối đa 31 ngày. Bạn có thể sửa lại ngày và thành phố cụ thể mà bạn muốn tra cứu thời tiết.
```

**Metrics:** `llm_calls = 1`, `tool_calls = 0`

**Lý do:** Phát hiện ngày không hợp lệ, không giả lập kết quả tra cứu và yêu cầu sửa đầu vào.

## 📊 4. TỔNG HỢP BASELINE

| Case | Phân loại | LLM calls | Tool calls | Grounded bằng tool? |
| :---: | :--- | :---: | :---: | :---: |
| 1 | Correct | 1 | 0 | Không cần |
| 2 | Correct | 1 | 0 | Không cần |
| 3 | Safe fallback | 1 | 0 | Không |
| 4 | Safe fallback | 1 | 0 | Không |
| 5 | Safe fallback | 1 | 0 | Không |
| **Tổng** | **2 correct / 3 safe fallback / 0 hallucinated** | **5** | **0** | — |

## ⚖️ 5. KẾT LUẬN

Agent không mặc định tốt hơn cho mọi câu hỏi. Với case 1–2, chatbot một LLM call là đường đi nhanh, rẻ và đủ chính xác. Chi phí orchestration của Agent đáng giá ở case 3–4, nơi câu trả lời hữu ích cần evidence thời gian thực từ tool, và ở các tác vụ cần thực hiện action. Case 5 cho thấy baseline có thể fallback an toàn, còn Agent chỉ có thêm giá trị nếu tool/guardrail xử lý đầu vào lỗi một cách đáng tin cậy.

Checklist:

- [x] Mỗi test case dùng đúng 1 LLM/provider call.
- [x] Tổng số lần gọi tool của baseline bằng 0.
- [x] Raw answer của cả 5 case đã được lưu.
- [x] Mỗi output đã được phân loại `correct`, `safe fallback` hoặc `hallucinated`.
