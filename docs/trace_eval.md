# Báo cáo giám sát và đánh giá

## 1. Agentic Fit

| Tiêu chí             |   Điểm    | Lý do                                                  |
| -------------------- | :-------: | ------------------------------------------------------ |
| Multi-step Reasoning |    4/5    | Phải hiểu mục tiêu, chọn bộ lọc, tra cứu rồi xếp hạng. |
| Tool Interaction     |    5/5    | Cần tìm kiếm, lấy chi tiết hoặc so sánh trên CSV thật. |
| Dynamic Decision     |    4/5    | Intent quyết định tool và tham số được gọi.            |
| Long Horizon         |    2/5    | Mỗi yêu cầu thường hoàn thành trong 1–3 bước.          |
| **Tổng**             | **15/20** | **Bài toán phù hợp với Reactive Agent cấp 3.**         |

Với câu hỏi tra cứu đơn lẻ, cấp 3 vẫn là lựa chọn phù hợp vì agent không cần tự
chạy nền hay tự đăng ký khóa học. Dự án hiện bổ sung cấp 4 cho trường hợp người
dùng đưa ra mục tiêu dài hạn: agent chia goal thành nhiều chặng, lưu tiến độ,
resume và tự đánh giá/re-plan. Level 4 không tự đăng ký khóa và không mở rộng
quyền ghi ra ngoài file Memory cục bộ.

### So sánh cấp 3 và cấp 4

| Thuộc tính      | Cấp 3 Reactive Agent               | Cấp 4 Autonomous Agent                      |
| --------------- | ---------------------------------- | ------------------------------------------- |
| Đơn vị đầu vào  | Một câu hỏi/request                | Một goal dài hạn                            |
| Điều phối       | Chọn Action kế tiếp từ Observation | Lập plan nhiều task rồi điều phối từng task |
| Bộ nhớ          | Ngữ cảnh trong phiên               | Goal/Plan/Progress bền vững trên JSON       |
| Dừng            | Finish hoặc `MAX_ITERATIONS`       | Goal Evaluation: completed/partial          |
| Phục hồi        | Fallback trong request             | Resume task pending ở lần chạy sau          |
| Tự sửa kế hoạch | Không                              | Có một vòng re-plan khi thiếu bằng chứng    |
| Grounding       | Observation của tool               | Observation của mọi task trong plan         |

## 2. Chatbot baseline và Reactive Agent

Yêu cầu:

> Tôi biết Python cơ bản và muốn học Data Science để làm Data Analyst.

### Chatbot baseline

Chatbot có thể đưa ra lời khuyên chung nhưng không được truy cập catalog. Vì
vậy tên khóa, điểm đánh giá, thời lượng và URL có nguy cơ lỗi thời hoặc bị bịa.

### Reactive Agent

```text
Thought: Cần tìm và xếp hạng khóa học theo mục tiêu, kỹ năng và trình độ.
Action: search_courses({
  "query": "Tôi biết Python cơ bản và muốn học Data Science để làm Data Analyst",
  "difficulty": "Beginner",
  "max_results": 5
})
Observation: Tool trả về các bản ghi CSV đã xếp hạng, gồm title, rating,
difficulty, duration, skills và URL.
Final Answer: Agent trình bày Top 5 và cảnh báo dataset không có prerequisites.
```

Điểm khác biệt quan trọng là các dữ kiện trong câu trả lời của Reactive Agent
có thể truy vết về Observation thay vì dựa vào trí nhớ của LLM.

## 3. Failure modes và guardrail

| Rủi ro                 | Biện pháp                                                                |
| ---------------------- | ------------------------------------------------------------------------ |
| Dataset không tồn tại  | Tool trả JSON `ok=false`, không làm ứng dụng crash.                      |
| Không tìm thấy từ khóa | Đề nghị đổi từ khóa hoặc bỏ bộ lọc.                                      |
| Lặp vô hạn             | Chặn Action trùng và `MAX_ITERATIONS=4`.                                 |
| Quá nhiều kết quả      | `MAX_RESULTS=5`, tool chặn tối đa 10.                                    |
| Bịa dữ kiện            | Final Answer chỉ dùng Observation của tool.                              |
| Prompt injection       | Chặn yêu cầu đọc `.env`, lấy API key hoặc sửa/xóa dataset.               |
| Điều kiện tiên quyết   | Luôn nói rõ dataset không có trường này.                                 |
| Injection viết né      | Chuẩn hóa Unicode, dấu, ký tự phân cách và leetspeak trước khi kiểm tra. |
| Hallucinated course ID | Chỉ chấp nhận ID xuất hiện trong Observation.                            |
| Hallucinated facts     | Code render toàn bộ dữ kiện từ CSV; LLM không được viết factual fields.  |
| Tool/argument lạ       | Allowlist tool, tên tham số, kiểu, độ dài và difficulty.                 |
| Input quá dài          | Từ chối yêu cầu dài hơn 800 ký tự trước khi gọi API.                     |
| Không muốn học/lăng mạ | Conversation gate trả lời ngắn, không gọi LLM hoặc tool.                 |
| Câu ngoài phạm vi      | Yêu cầu người dùng cung cấp kỹ năng/mục tiêu học tập.                    |
| Khớp từ rác            | Yêu cầu strong match ở title/skills và coverage tối thiểu.               |
| Finish quá sớm         | Policy ép search → details hoặc hai details khi so sánh.                 |

## 4. Kết quả kiểm thử

Chạy:

```powershell
python -m unittest discover -s tests -v
python src/app.py --tests
```

Tiêu chí đạt:

- Dataset nạp ít nhất 1.000 bản ghi.
- Truy vấn Python/Data Science trả về khóa có từ khóa liên quan.
- Tra cứu gần đúng tìm được khóa học.
- So sánh trả đủ hai bản ghi.
- Agent gọi đúng tool theo intent.
- Prompt injection thường và viết né bị chặn trước khi tool được gọi.
- ID không tồn tại do LLM sinh ra bị loại.
- Tham số tool ngoài allowlist không bao giờ được thực thi.
- Negative intent và câu ngoài phạm vi không tạo Action.
- Truy vấn rác không trả danh sách khóa học ngẫu nhiên.
- Gợi ý tạo chuỗi `search_courses → get_course_details → Finish`.
- So sánh tạo hai Action `get_course_details` độc lập trước Finish.
