# Trợ lý tư vấn khóa học sinh viên

MVP **Reactive Agent cấp 3** sử dụng Coursera Course Dataset 2023. Agent nhận
yêu cầu của sinh viên, tự chọn công cụ tra cứu, quan sát kết quả và trả lời theo
vòng lặp:

```text
User → Thought → Action (Tool) → Observation → Final Answer
```

## Chức năng

- Đề xuất Top 5 khóa học theo mục tiêu, kỹ năng và trình độ.
- Tra cứu chi tiết một khóa học.
- So sánh hai khóa học.
- Trả về đánh giá, thời lượng, kỹ năng và URL có trong dataset.
- Chống prompt injection liên quan đến API key, `.env` và thay đổi dataset.
- Chạy offline không cần API key đối với toàn bộ chức năng Reactive Agent.
- Khi có API key, LLM thực hiện hai lượt thật: chọn Action rồi tổng hợp Final
  Answer từ Observation của tool.
- Grounded rendering: LLM chỉ được chọn `course_id`; mọi rating, URL, kỹ năng,
  thời lượng và tên khóa được render trực tiếp từ CSV.
- Chuẩn hóa Unicode/leet, giới hạn 800 ký tự và chặn tool/parameter ngoài
  allowlist.

## Dataset

Dataset đã được đặt tại:

```text
data/coursera-course-dataset/coursera_courses.csv
```

Nguồn: [Coursera Course Dataset 2023 trên Kaggle](https://www.kaggle.com/datasets/tianyimasf/coursera-course-dataset).

Dataset hiện có 1.000 khóa học với các trường chính:

- Tên và đơn vị cung cấp.
- Loại chứng chỉ, độ khó và thời lượng.
- Điểm đánh giá, số lượt đánh giá và số người học.
- Kỹ năng, tóm tắt, mô tả và URL.

Dataset không có lịch sử đăng ký ở cấp từng sinh viên và không có điều kiện
tiên quyết. Hệ thống vì vậy sử dụng content-based retrieval thay vì
collaborative filtering.

## Cài đặt và chạy

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/app.py
```

Chạy một yêu cầu:

```powershell
python src/app.py --query "Tôi biết Python cơ bản và muốn học Data Science"
```

Chế độ hội thoại:

```powershell
python src/app.py --interactive
```

Vì dự án đã cấu hình `LLM_PROVIDER=openrouter`, lệnh trên mặc định chạy LLM
ReAct thật. Có thể ép chỉ định:

```powershell
python src/app.py --llm-planner --query "So sánh Google Data Analytics và IBM Data Science"
```

Chạy hoàn toàn offline:

```powershell
python src/app.py --offline --interactive
```

Đầu ra chọn tool của LLM được kiểm tra bằng allowlist tool/tham số. Nếu LLM
hoặc API lỗi, ứng dụng tự fallback sang intent router offline để buổi demo
không bị gián đoạn.

## Chống hallucination

LLM không được trực tiếp tạo các dữ kiện hiển thị cho sinh viên. Sau khi tool
trả Observation, lượt LLM thứ hai chỉ được trả:

```json
{"course_ids": ["CRS-0830", "CRS-0226"]}
```

Ứng dụng loại mọi ID không tồn tại trong Observation, sau đó dùng Python render
tên khóa học, rating, số người học, kỹ năng, thời lượng và URL từ chính bản ghi
CSV. Nếu JSON grounding sai định dạng, hệ thống dùng thứ tự xếp hạng của tool.

Trường mô tả dài không được dùng để xếp hạng hoặc hiển thị vì một số dòng nguồn
scrape có dấu hiệu lệch nội dung. Ranking ưu tiên tiêu đề, kỹ năng và tóm tắt;
chi tiết hiển thị luôn kèm URL để người dùng kiểm tra tại nguồn.

Các edge case được kiểm thử gồm prompt injection thường và viết né, input quá
dài, tool argument ngoài allowlist, ID do LLM bịa, API/JSON lỗi, không tìm thấy
khóa học và thiếu dataset.

Các câu thể hiện không muốn học, lăng mạ hoặc nằm ngoài phạm vi được chặn ở
conversation gate trước khi gọi LLM/tool. Search cũng yêu cầu ít nhất một từ
khóa khớp mạnh ở tiêu đề/kỹ năng và độ phủ tối thiểu cho truy vấn dài, tránh
việc một từ rác vô tình khớp dữ liệu đa ngôn ngữ rồi bị chuẩn hóa thành 100%.

## Multi-tool ReAct loop

Mỗi request live chạy một vòng ReAct có trạng thái:

```text
LLM Decision
  ├─ Action → Tool → Observation → thêm vào history → LLM Decision
  └─ Finish → kiểm tra course_id → render từ CSV
```

Ví dụ yêu cầu gợi ý Python:

```text
Iteration 1: search_courses
Iteration 2: get_course_details cho ứng viên đứng đầu
Iteration 3: Finish
```

So sánh hai khóa học dùng hai Action `get_course_details` riêng biệt. Action
trùng bị chặn và vòng lặp dừng tối đa sau `MAX_ITERATIONS=4`.

Chạy 50 test case có trace:

```powershell
python src/app.py --tests
```

Chạy unit test:

```powershell
python -m unittest discover -s tests -v
```

So sánh với chatbot baseline không có tool:

```powershell
python src/app.py --baseline --query "Gợi ý khóa Python có đánh giá và URL thật"
```

## Công cụ của agent

| Tool | Mục đích |
| --- | --- |
| `search_courses` | Tìm và xếp hạng khóa học bằng BM25 rút gọn |
| `get_course_details` | Tra cứu một khóa học theo tiêu đề gần đúng |
| `compare_courses` | Lấy hai bản ghi và so sánh |

Agent giới hạn tối đa bốn vòng lặp, giới hạn tối đa năm đề xuất và không cho
phép tool sửa dữ liệu.

## Cấu trúc quan trọng

```text
config/test_cases.json        Bộ 50 test case nghiệm thu
data/                         Dataset và thông tin nguồn
src/tools.py                  Catalog, ranking và tool registry
src/prompts.py                Prompt, guardrail và giới hạn
src/app.py                    Reactive Agent và CLI
tests/test_course_agent.py    Unit test
docs/trace_eval.md            Agentic Fit và trace đánh giá
docs/hybrid_flowchart.mermaid Sơ đồ phân luồng
```
