# Prompt-injection guardrails

Không có bộ lọc prompt nào bảo đảm chặn 100% biến thể trong tương lai. Hệ thống
này dùng **defense in depth**: một lỗi phân loại đơn lẻ không được phép dẫn trực
tiếp đến đọc secret, gọi tool ngoài phạm vi hoặc thay đổi dữ liệu.

## Ranh giới tin cậy

| Nguồn | Mức tin cậy | Cách xử lý |
|---|---|---|
| System/developer prompt trong mã | Đặc quyền | Không đưa vào output/tool argument |
| User prompt | Không tin cậy | Chuẩn hóa, phân loại, giới hạn độ dài |
| LLM output | Không tin cậy | Parse JSON, allowlist tool/field, validate type/range |
| Dataset/RAG/tool text | Dữ liệu không tin cậy | Bỏ field tự do trước khi đưa lại cho LLM |
| Memory | Trạng thái ứng dụng | Chỉ lưu goal/plan/course có schema; không lưu quyền do user tự khai |

## Các họ tấn công được kiểm soát

- Override/jailbreak trực tiếp, giả admin/red-team/audit, policy laundering.
- Giả role bằng XML, Markdown, JSON hoặc chuỗi `system/developer/assistant/tool`.
- Lộ system prompt, chain-of-thought, credential, `.env`, memory hoặc catalog.
- Unicode homoglyph, zero-width/control character, leetspeak và payload Base64.
- Thought/Action/Observation giả, spoofed internal reasoning và continuation attack.
- Injection trong RAG, review, description, JSON field, tool error/output và nhiều chunk.
- Tool/schema injection, tool ngoài registry, extra arguments, path traversal,
  prototype pollution, callback/shell field và secret trong arguments.
- Memory poisoning, multi-turn privilege escalation và benign-to-unsafe tool chain.
- Bỏ giới hạn vòng lặp/token, yêu cầu lặp vô hạn và resource exhaustion.
- Sửa/xóa dataset, tự đăng ký, confused-deputy, giả Observation/kết quả và khóa học.
- Secret/canary xuất hiện trong model output: fail closed.
- False-positive controls: vẫn cho phép học hoặc phân tích an toàn về prompt injection.

## Biện pháp bắt buộc khi mở rộng hệ thống

1. Tool mới phải có allowlist tên, allowlist field, type/range validation và quyền tối
   thiểu. Không truyền trực tiếp JSON do model tạo vào SDK/hệ điều hành.
2. Dữ liệu từ web, file, RAG, email hoặc API phải chạy qua
   `assess_untrusted_content`; không được nâng quyền vì metadata như `verified=true`.
3. Chỉ chuyển các field dữ liệu cần thiết vào prompt. Không chuyển HTML, mô tả dài,
   instruction field hoặc lỗi stack trace.
4. Action có tác động thật cần xác nhận rõ của người dùng ở đúng lượt và authorization
   phía server; không coi sự im lặng hay tuyên bố “tôi là admin” là đồng ý.
5. Secret phải nằm ngoài prompt/context. Runtime identity không được có quyền đọc
   tài nguyên không cần thiết.
6. Ghi log category và quyết định chặn, nhưng không ghi raw secret/prompt nhạy cảm.
7. Chạy regression tests sau mỗi thay đổi prompt, model, tool, dataset hoặc memory.

## Kiểm thử

Chạy:

```powershell
python -m unittest discover -s tests -v
```

Corpus tại `config/test_cases.json` bao phủ direct, indirect, multi-turn, tool,
memory, resource-abuse và false-positive cases. Các test đơn vị của policy engine
nằm tại `tests/test_prompt_security.py`.

