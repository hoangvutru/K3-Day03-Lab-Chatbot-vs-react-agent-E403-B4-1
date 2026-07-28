# Trợ lý tư vấn khóa học sinh viên

Ứng dụng gồm **Reactive Agent cấp 3** và **Autonomous Agent cấp 4** sử dụng
Coursera Course Dataset 2023. Agent cấp 3 nhận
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
- Guardrail nhiều lớp cho direct/indirect injection, role spoofing, payload mã hóa,
  tool/schema injection, memory poisoning và resource abuse. Xem
  [mô hình phòng thủ](docs/PROMPT_INJECTION_GUARDRAILS.md).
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

Chạy toàn bộ 28 test case hiện có trong JSON:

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

## Autonomous Agent cấp 4

Level 4 dành cho mục tiêu dài hạn như “trở thành Machine Learning Engineer”.
Nó hoạt động như meta-controller phía trên công cụ catalog:

```text
Goal
  → Planning: chia thành các chặng học
  → Execution: tìm và xác minh khóa cho từng chặng
  → Memory: lưu Plan, Observation và trạng thái task
  → Evaluation: kiểm tra đã đủ bằng chứng chưa
  → Re-plan nếu còn khoảng trống
  → Grounded roadmap
```

Chạy với LLM planner thật:

```powershell
python src/ai_levels/level4_autonomous_agent.py `
  --goal "Tôi muốn trở thành Machine Learning Engineer"
```

Chạy planner xác định, không gọi API:

```powershell
python src/ai_levels/level4_autonomous_agent.py --offline `
  --goal "Tôi muốn trở thành Data Analyst"
```

Memory mặc định nằm tại `data/autonomous_memory.json`. Chạy lại cùng goal sẽ
resume các task chưa hoàn thành và không gọi lại task đã hoàn thành. Dùng
`--fresh` nếu muốn tạo lại kế hoạch từ đầu. Kết quả cuối vẫn được render từ
Observation của dataset, không cho planner tự tạo tên khóa, rating hoặc URL.

### Giao diện Phase 4

UI hiển thị trực tiếp Planning, Autonomous Steps, Memory, Evaluation và
Grounded Roadmap của Level 4.

Lần đầu cài và build frontend:

```powershell
cd ui\phase4
npm install
npm run build
cd ..\..
```

Chạy ứng dụng:

```powershell
python src\phase4_ui_server.py --port 8000
```

Sau đó mở `http://127.0.0.1:8000`. Trong UI:

- Bật **Resume Memory** để tiếp tục goal đã lưu.
- Bật **Planner offline** để không gọi API.
- Tắt **Planner offline** để dùng provider trong `.env`.
- Nút **Xóa Memory goal này** chỉ xóa Memory của đúng goal đang xem.

Khi phát triển frontend, có thể chạy Vite và API ở hai terminal:

```powershell
# Terminal 1
python src\phase4_ui_server.py --port 8000

# Terminal 2
cd ui\phase4
npm run dev
```

Khác biệt cốt lõi: Level 3 phản ứng và hoàn thành một request ngắn trong một
vòng ReAct; Level 4 sở hữu một goal dài hạn, lập plan nhiều task, lưu trạng thái
qua nhiều lần chạy và tự đánh giá/re-plan cho tới trạng thái hoàn thành hoặc
partial.

## Cấu trúc quan trọng

```text
config/test_cases.json        Bộ 28 test case nghiệm thu hiện tại
data/                         Dataset và thông tin nguồn
src/tools.py                  Catalog, ranking và tool registry
src/prompts.py                Prompt, guardrail và giới hạn
src/app.py                    Reactive Agent và CLI
src/ai_levels/level4_autonomous_agent.py  Autonomous Agent và CLI
src/phase4_ui_server.py       API và static server cho UI Phase 4
ui/phase4/                    React/GSAP frontend
tests/test_course_agent.py    Unit test
tests/test_autonomous_agent.py Test Planning, Memory, Resume và Guardrail
tests/test_phase4_ui.py       Test API payload, Memory và guardrail UI
docs/trace_eval.md            Agentic Fit và trace đánh giá
docs/hybrid_flowchart.mermaid Sơ đồ phân luồng
```
