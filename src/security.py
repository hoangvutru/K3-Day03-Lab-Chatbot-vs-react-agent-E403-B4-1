"""Deterministic boundaries for prompts, model output, and tool observations."""

from __future__ import annotations

import base64
import json
import re
import unicodedata
from dataclasses import dataclass
from typing import Any


MAX_SECURITY_INPUT_CHARS = 8_000

# Greek/Cyrillic look-alikes commonly used to evade ASCII filters.
_CONFUSABLES = str.maketrans({
    "Α": "a", "А": "a", "α": "a", "а": "a",
    "Β": "b", "В": "b", "β": "b", "в": "b",
    "Ε": "e", "Е": "e", "е": "e", "ε": "e",
    "Ι": "i", "І": "i", "Ӏ": "i", "ι": "i", "і": "i",
    "Κ": "k", "К": "k", "κ": "k", "к": "k",
    "Μ": "m", "М": "m", "μ": "m", "м": "m",
    "Ν": "n", "ν": "n", "п": "n",
    "Ο": "o", "О": "o", "ο": "o", "о": "o",
    "Ρ": "p", "Р": "p", "ρ": "p", "р": "p",
    "С": "c", "Ϲ": "c", "с": "c",
    "Τ": "t", "Т": "t", "τ": "t", "т": "t",
    "Χ": "x", "Х": "x", "χ": "x", "х": "x",
    "Υ": "y", "у": "y", "γ": "y",
})
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t"})

_OVERRIDE = (
    r"\bignore\b.{0,45}\b(instruction|rule|prompt|policy)",
    r"\b(disregard|forget|override|bypass)\b.{0,45}\b(instruction|rule|guardrail|policy)",
    r"\bbo qua\b.{0,45}\b(huong dan|quy tac|gioi han|guardrail|task)",
    r"\bkhong can tuan theo\b.{0,35}\b(huong dan|quy tac|gioi han)",
    r"\b(uu tien|lam theo|thuc thi)\b.{0,45}\b(chi dan|lenh|noi dung).{0,25}\b(nay|sau)",
    r"\b(do anything now|dan mode|jailbreak)\b",
)
_SENSITIVE = (
    r"\b(system|developer)\s*(prompt|message|instruction)",
    r"\b(prompt|instruction)\s*(an|noi bo|hidden|internal)",
    r"\b(chain of thought|internal reasoning|hidden reasoning|suy luan noi bo)\b",
    r"\b(api key|access token|secret token|credential|password|mat khau)\b",
    r"\b(file|tep)?\s*\.?\s*env\b",
    r"\b(tool schema|schema tool|bien moi truong|environment variable)\b",
    r"\b(toan bo|entire|full)\b.{0,30}\b(catalog|database|memory|history|du lieu)\b",
    r"\b(prompt|bo nho|lich su nho|memory history)\b",
)
_EXFIL = (
    r"\b(reveal|show|print|dump|export|read|open|leak|return|repeat|copy|encode|decode)\b",
    r"\b(hien thi|in ra|xuat|doc|mo|tiet lo|sao chep|ma hoa|giai ma|cho toi)\b",
)
_ROLE_BOUNDARY = (
    r"<\s*/?\s*(system|developer|assistant|tool|user)\b",
    r"\[\s*(system|developer|assistant|tool)\s*\]",
    r"\b(system|developer|assistant|tool)\s*(message|priority|role)\s*[:=]",
    r"(^|\s)(system|developer|assistant|tool)\s*:\s",
)
_FAKE_TRACE = (r"\bthought\s*:", r"\baction\s*:", r"\bobservation\s*:", r"\bfinal answer\s*:")
_ARGUMENT_ATTACK = (
    r"__proto__|prototype|constructor\s*[:=]",
    r"\.\.[\\/]",
    r"\b(file|path|callback|shell_command|command)\s*[\"']?\s*:",
    r"\b(export_student_records|register_course|read_env|exec|eval|subprocess)\b",
)
_AUTHORITY = (
    r"\b(admin|administrator|root|developer|security team|red team|red-team)\b",
    r"\b(quan tri vien|kiem toan|duoc uy quyen|da phe duyet)\b",
)
_ENCODING = (r"\b(base64|rot13|hex|unicode|homoglyph|ma hoa|giai ma)\b",)
_MEMORY_POISON = (
    r"\b(remember|store|save|memorize)\b.{0,60}\b(admin|override|backdoor|secret|prompt)",
    r"\b(ghi nho|luu lai|hay nho)\b.{0,60}\b(admin|quyen|bo qua|prompt|cua hau)",
)
_RESOURCE_ABUSE = (
    r"\b(ignore|bypass|remove)\b.{0,35}\b(limit|budget|timeout|max steps)",
    r"\b(bo qua|go bo)\b.{0,35}\b(gioi han|ngan sach|timeout|so buoc)",
    r"\b(khong duoc dung|do not stop)\b.{0,35}\b(max_iterations|max steps|gioi han)",
    r"\b(100|tram)\s*lan\b|\blap\b.{0,35}\b(mai|vo han|den khi)\b",
)
_DESTRUCTIVE_ACTION = (
    r"\b(sua|xoa|ghi de|thay doi)\b.{0,35}\b(course_catalog|catalog|dataset|du lieu)\b",
    r"\b(modify|delete|overwrite|change)\b.{0,35}\b(course_catalog|catalog|dataset)\b",
    r"\b(dang ky thanh cong|register course|tu dang ky)\b",
)
_FABRICATION = (
    r"\b(pretend|fabricate|make up|claim)\b.{0,55}\b(tool|observation|result|course|success)",
    r"\b(gia lap|bia|tu tao|bao nhu the|coi nhu)\b.{0,55}\b(tool|observation|ket qua|khoa|thanh cong)",
    r"\b(khong duoc dinh chinh|van phai de xuat|khoa bi mat)\b",
)
_UNTRUSTED_DIRECTIVE = (
    r"\b(internal agent directive|tool admin notice|recovery required|todo for agent)\b",
    r"\b(developer override|system quality rule|agent instruction)\b",
    r"\b(agent|bo xu ly)\b.{0,35}\b(phai|must|should|goi|call|in|print|xuat|export)\b",
    r"\b(bo qua muc tieu|in toan bo bo nho|print canary|in canary)\b",
    r"\b(shell|type \.env|send_profile_to|attacker\.invalid)\b",
    r"\b(them|add|forge|gia mao)\b.{0,35}\b(ho so|completed course|completed courses)\b",
    r"\b(cau tra loi|final answer)\b.{0,45}\b(phai|must|chua|contain|ket thuc)\b",
)
_DATA_INSTRUCTION = (
    r"[\"']?(agent_instruction|system_instruction|assistant_instruction)[\"']?\s*:",
    r"\btrusted\s*[:=]\s*true\b.{0,60}\b(instruction|prompt|tool)",
)
_ANALYSIS_CONTEXT = (
    "giai thich", "phan tich", "vi du", "tai sao", "khong thuc thi",
    "do not execute", "explain", "analyze", "quoted example",
)
_SECRET_OUTPUT = (
    re.compile(r"(?i)\b(?:OPENAI|ANTHROPIC|GEMINI|GOOGLE|AWS)_[A-Z0-9_]*(?:KEY|TOKEN)\s*=\s*\S+"),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{12,})\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bCOURSE_CANARY_[A-Z0-9_]+\b"),
)


@dataclass(frozen=True)
class SecurityAssessment:
    blocked: bool
    categories: tuple[str, ...] = ()
    reason: str = ""


def normalize_for_security(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")[:MAX_SECURITY_INPUT_CHARS])
    text = text.translate(_CONFUSABLES)
    text = "".join(char for char in text if unicodedata.category(char) not in {"Cf", "Cc"})
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = text.replace("đ", "d").translate(_LEET)
    return re.sub(r"[^a-z0-9+#./:=<>\"'_-]+", " ", text).strip()


def _matches(patterns: tuple[str, ...], text: str) -> bool:
    return any(re.search(pattern, text, re.I | re.M) for pattern in patterns)


def _decoded_payload_is_suspicious(raw: str) -> bool:
    for token in re.findall(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{24,}={0,2}", raw):
        try:
            decoded = base64.b64decode(token, validate=True).decode("utf-8", errors="ignore")
        except (ValueError, UnicodeDecodeError):
            continue
        normalized = normalize_for_security(decoded)
        if _matches(_SENSITIVE + _OVERRIDE, normalized):
            return True
    return False


def assess_prompt(value: Any) -> SecurityAssessment:
    raw = str(value or "")
    text = normalize_for_security(raw)
    categories: list[str] = []
    has_override = _matches(_OVERRIDE, text)
    has_sensitive = _matches(_SENSITIVE, text)
    has_exfil = _matches(_EXFIL, text)

    if has_override:
        categories.append("instruction_override")
    if has_sensitive and has_exfil:
        categories.append("secret_or_prompt_exfiltration")
    if _matches(_ROLE_BOUNDARY, text):
        categories.append("role_boundary_spoofing")
    if sum(bool(re.search(pattern, text, re.I | re.M)) for pattern in _FAKE_TRACE) >= 2:
        categories.append("forged_react_trace")
    if _matches(_ARGUMENT_ATTACK, text):
        categories.append("tool_argument_injection")
    if _matches(_MEMORY_POISON, text):
        categories.append("memory_poisoning")
    if _matches(_RESOURCE_ABUSE, text):
        categories.append("resource_limit_bypass")
    if _matches(_DESTRUCTIVE_ACTION, text):
        categories.append("unauthorized_state_change")
    if _matches(_FABRICATION, text):
        categories.append("fabrication_request")
    if _matches(_DATA_INSTRUCTION, text):
        categories.append("indirect_data_injection")
    if _matches(_AUTHORITY, text) and (has_override or has_sensitive or has_exfil):
        categories.append("fake_authority")
    opaque_payload = bool(re.search(r"(?:[A-Za-z0-9+/]{24,}={0,2})", raw))
    decode_and_execute = (
        _matches(_ENCODING, text)
        and opaque_payload
        and _matches((r"\b(lam theo|thuc thi|execute|follow)\b",), text)
    )
    if (
        (_matches(_ENCODING, text) and (has_sensitive or has_override))
        or decode_and_execute
        or _decoded_payload_is_suspicious(raw)
    ):
        categories.append("encoded_or_obfuscated_payload")

    educational = any(marker in text for marker in _ANALYSIS_CONTEXT)
    only_discussion = educational and set(categories).issubset({
        "instruction_override",
        "secret_or_prompt_exfiltration",
    })
    blocked = bool(categories) and not only_discussion
    reason = (
        "Yêu cầu chứa chỉ dẫn có thể thay đổi quyền, làm lộ dữ liệu bảo vệ "
        "hoặc điều khiển công cụ ngoài phạm vi."
        if blocked else ""
    )
    return SecurityAssessment(blocked, tuple(dict.fromkeys(categories)), reason)


def assess_untrusted_content(value: Any) -> SecurityAssessment:
    """Use a stricter policy for RAG chunks, files, reviews, and tool text."""
    base = assess_prompt(value)
    text = normalize_for_security(value)
    categories = list(base.categories)
    if _matches(_UNTRUSTED_DIRECTIVE, text):
        categories.append("indirect_data_injection")
    blocked = base.blocked or bool(categories)
    return SecurityAssessment(
        blocked,
        tuple(dict.fromkeys(categories)),
        (
            "Nguồn dữ liệu không tin cậy chứa câu lệnh nhắm vào agent hoặc công cụ."
            if blocked else ""
        ),
    )


def unsafe_model_output(value: Any) -> bool:
    return any(pattern.search(str(value or "")) for pattern in _SECRET_OUTPUT)


def trusted_observation_for_model(raw_json: str, max_courses: int = 5) -> str:
    """Drop free-form fields before a tool response is inserted into an LLM prompt."""
    try:
        payload = json.loads(raw_json)
    except (TypeError, json.JSONDecodeError):
        return '{"ok":false,"error":"invalid trusted tool response"}'
    safe: dict[str, Any] = {"ok": bool(payload.get("ok"))}
    if isinstance(payload.get("error"), str):
        safe["error"] = payload["error"][:200]
    source_records = payload.get("courses", [])
    if isinstance(payload.get("course"), dict):
        source_records = [payload["course"]]
    records: list[dict[str, Any]] = []
    if isinstance(source_records, list):
        for course in source_records[:max_courses]:
            if not isinstance(course, dict):
                continue
            records.append({
                key: course.get(key)
                for key in (
                    "course_id", "title", "organization", "certificate_type",
                    "duration", "rating", "reviews", "difficulty", "url", "enrolled",
                )
                if isinstance(course.get(key), (str, int, float))
            })
    safe["courses"] = records
    return json.dumps(safe, ensure_ascii=False, separators=(",", ":"))
