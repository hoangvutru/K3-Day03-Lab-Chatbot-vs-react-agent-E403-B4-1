"""Các tool deterministic cho Trợ lý tư vấn khóa học sinh viên.

Module này chỉ dùng dữ liệu mẫu cục bộ, không gọi LLM, API hay cơ sở dữ liệu.
Vì vậy cùng một input luôn tạo ra cùng một output và có thể test độc lập trước
khi tích hợp vào Agent.
"""

from __future__ import annotations

import unicodedata
from typing import Any


# Catalog mẫu do nhóm kiểm soát. Khi có dữ liệu chính thức, chỉ cần thay lớp dữ
# liệu này; contract của các tool bên dưới không cần thay đổi.
COURSE_CATALOG: dict[str, dict[str, Any]] = {
    "CS101": {
        "name": "Nhập môn lập trình Python",
        "department": "Công nghệ thông tin",
        "credits": 3,
        "level": "Cơ bản",
        "prerequisites": [],
        "topics": ["python", "lập trình", "thuật toán"],
    },
    "CS201": {
        "name": "Cấu trúc dữ liệu và giải thuật",
        "department": "Công nghệ thông tin",
        "credits": 4,
        "level": "Trung cấp",
        "prerequisites": ["CS101"],
        "topics": ["lập trình", "cấu trúc dữ liệu", "giải thuật"],
    },
    "DS201": {
        "name": "Phân tích dữ liệu với Python",
        "department": "Khoa học dữ liệu",
        "credits": 3,
        "level": "Trung cấp",
        "prerequisites": ["CS101", "MATH101"],
        "topics": ["python", "dữ liệu", "thống kê"],
    },
    "MATH101": {
        "name": "Toán cao cấp cho kỹ thuật",
        "department": "Toán ứng dụng",
        "credits": 3,
        "level": "Cơ bản",
        "prerequisites": [],
        "topics": ["toán", "đại số", "giải tích"],
    },
    "UX101": {
        "name": "Nhập môn thiết kế trải nghiệm người dùng",
        "department": "Thiết kế",
        "credits": 2,
        "level": "Cơ bản",
        "prerequisites": [],
        "topics": ["ux", "thiết kế", "nghiên cứu người dùng"],
    },
}


def _normalize_text(value: str) -> str:
    """Chuẩn hóa chuỗi để tìm kiếm không phân biệt hoa/thường và dấu."""
    decomposed = unicodedata.normalize("NFD", value.strip().casefold())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def _validate_non_empty_string(value: object, field_name: str) -> str | None:
    """Trả về thông báo lỗi nếu value không phải chuỗi có nội dung."""
    if not isinstance(value, str) or not value.strip():
        return f"LỖI: '{field_name}' phải là chuỗi không rỗng."
    return None


def search_courses(keyword: str, department: str = "") -> str:
    """Tìm các khóa học trong catalog theo từ khóa và khoa.

    Contract:
        Name: ``search_courses`` (tên duy nhất trong ``AVAILABLE_TOOLS``).
        Purpose: Dùng khi sinh viên muốn tìm môn theo tên, mã môn, chủ đề hoặc
            khoa; không dùng để kiểm tra điều kiện tiên quyết hay đăng ký môn.
        Input schema: ``keyword`` (str, required, không rỗng) và ``department``
            (str, optional, mặc định "" nghĩa là mọi khoa).
        Output schema: Chuỗi gồm số kết quả và mỗi dòng có ``mã | tên | khoa |
            số tín chỉ | trình độ``, sắp xếp tăng dần theo mã môn.
        Error semantics: Input sai hoặc không có kết quả trả chuỗi bắt đầu bằng
            ``LỖI:``; hàm không ném lỗi nghiệp vụ.
        Side effect: Read-only; không thay đổi catalog hay trạng thái đăng ký.
        Example: ``search_courses("python")`` trả về CS101 và DS201.
        Safety: Kiểm tra type/chuỗi rỗng và chặn exception ngoài dự kiến để
            không làm dừng Agent.
    """
    try:
        error = _validate_non_empty_string(keyword, "keyword")
        if error:
            return error
        if not isinstance(department, str):
            return "LỖI: 'department' phải là chuỗi."

        normalized_keyword = _normalize_text(keyword)
        normalized_department = _normalize_text(department)
        matches: list[tuple[str, dict[str, Any]]] = []

        for code, course in sorted(COURSE_CATALOG.items()):
            searchable_text = " ".join(
                [code, course["name"], course["department"], *course["topics"]]
            )
            keyword_matches = normalized_keyword in _normalize_text(searchable_text)
            department_matches = (
                not normalized_department
                or normalized_department in _normalize_text(course["department"])
            )
            if keyword_matches and department_matches:
                matches.append((code, course))

        if not matches:
            suffix = f" thuộc khoa '{department.strip()}'" if department.strip() else ""
            return f"LỖI: Không tìm thấy khóa học phù hợp với '{keyword.strip()}'{suffix}."

        rows = [f"Tìm thấy {len(matches)} khóa học:"]
        rows.extend(
            f"- {code} | {course['name']} | {course['department']} | "
            f"{course['credits']} tín chỉ | {course['level']}"
            for code, course in matches
        )
        return "\n".join(rows)
    except Exception:
        return "LỖI: Không thể tìm khóa học do dữ liệu đầu vào hoặc catalog không hợp lệ."


def get_course_details(course_code: str) -> str:
    """Tra cứu thông tin chi tiết của một khóa học theo mã môn.

    Contract:
        Name: ``get_course_details``.
        Purpose: Dùng khi đã biết mã môn và cần xem tên, khoa, tín chỉ, trình
            độ, chủ đề và môn tiên quyết; không dùng để tìm theo từ khóa.
        Input schema: ``course_code`` (str, required, ví dụ ``"CS101"``).
        Output schema: Một chuỗi có các field ``Mã``, ``Tên``, ``Khoa``,
            ``Tín chỉ``, ``Trình độ``, ``Tiên quyết`` và ``Chủ đề``.
        Error semantics: Mã rỗng, sai type hoặc không tồn tại trả chuỗi bắt đầu
            bằng ``LỖI:`` và không làm crash chương trình.
        Side effect: Read-only.
        Example: ``get_course_details("cs101")`` trả chi tiết môn CS101.
        Safety: Chuẩn hóa mã, kiểm tra input và chặn exception ngoài dự kiến.
    """
    try:
        error = _validate_non_empty_string(course_code, "course_code")
        if error:
            return error

        normalized_code = course_code.strip().upper()
        course = COURSE_CATALOG.get(normalized_code)
        if course is None:
            return f"LỖI: Không tìm thấy khóa học có mã '{course_code.strip()}'."

        prerequisites = ", ".join(course["prerequisites"]) or "Không có"
        topics = ", ".join(course["topics"])
        return (
            f"Mã: {normalized_code}\n"
            f"Tên: {course['name']}\n"
            f"Khoa: {course['department']}\n"
            f"Tín chỉ: {course['credits']}\n"
            f"Trình độ: {course['level']}\n"
            f"Tiên quyết: {prerequisites}\n"
            f"Chủ đề: {topics}"
        )
    except Exception:
        return "LỖI: Không thể đọc thông tin khóa học do input hoặc catalog không hợp lệ."


def check_course_eligibility(course_code: str, completed_courses: list[str]) -> str:
    """Kiểm tra sinh viên đã đủ môn tiên quyết để học một khóa hay chưa.

    Contract:
        Name: ``check_course_eligibility``.
        Purpose: Dùng trước khi tư vấn đăng ký một môn cụ thể; không dùng để
            thực hiện đăng ký hoặc kiểm tra xung đột lịch học.
        Input schema: ``course_code`` (str, required) và ``completed_courses``
            (list[str], required; có thể là list rỗng).
        Output schema: Chuỗi bắt đầu bằng ``ĐỦ ĐIỀU KIỆN:`` hoặc
            ``CHƯA ĐỦ ĐIỀU KIỆN:``, kèm mã môn và các môn còn thiếu.
        Error semantics: Mã không tồn tại hoặc list sai schema trả chuỗi bắt
            đầu bằng ``LỖI:``; đây là dữ liệu để Agent xử lý, không phải exception.
        Side effect: Read-only; không đăng ký môn và không lưu hồ sơ sinh viên.
        Example: ``check_course_eligibility("CS201", ["CS101"])`` trả kết quả
            đủ điều kiện; list rỗng trả còn thiếu CS101.
        Safety: Kiểm tra từng phần tử trong list, chuẩn hóa mã và chặn exception
            ngoài dự kiến để không làm dừng Agent.
    """
    try:
        error = _validate_non_empty_string(course_code, "course_code")
        if error:
            return error
        if not isinstance(completed_courses, list):
            return "LỖI: 'completed_courses' phải là list các mã môn dạng chuỗi."
        if any(not isinstance(code, str) or not code.strip() for code in completed_courses):
            return "LỖI: Mỗi phần tử trong 'completed_courses' phải là chuỗi không rỗng."

        normalized_code = course_code.strip().upper()
        course = COURSE_CATALOG.get(normalized_code)
        if course is None:
            return f"LỖI: Không tìm thấy khóa học có mã '{course_code.strip()}'."

        completed = {code.strip().upper() for code in completed_courses}
        missing = [code for code in course["prerequisites"] if code not in completed]
        if missing:
            return (
                f"CHƯA ĐỦ ĐIỀU KIỆN: Môn {normalized_code} còn thiếu môn tiên quyết: "
                f"{', '.join(missing)}."
            )
        return f"ĐỦ ĐIỀU KIỆN: Sinh viên có thể học môn {normalized_code}."
    except Exception:
        return "LỖI: Không thể kiểm tra điều kiện học do input hoặc catalog không hợp lệ."


# JSON Schema tối giản để Role 4 có thể đưa thẳng cho Agent/LLM khi tích hợp.
TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "search_courses": {
        "name": "search_courses",
        "description": "Tìm khóa học theo từ khóa và tùy chọn lọc theo khoa.",
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "minLength": 1},
                "department": {"type": "string", "default": ""},
            },
            "required": ["keyword"],
            "additionalProperties": False,
        },
    },
    "get_course_details": {
        "name": "get_course_details",
        "description": "Lấy chi tiết một khóa học từ mã môn.",
        "input_schema": {
            "type": "object",
            "properties": {"course_code": {"type": "string", "minLength": 1}},
            "required": ["course_code"],
            "additionalProperties": False,
        },
    },
    "check_course_eligibility": {
        "name": "check_course_eligibility",
        "description": "Kiểm tra các môn tiên quyết sinh viên đã hoàn thành.",
        "input_schema": {
            "type": "object",
            "properties": {
                "course_code": {"type": "string", "minLength": 1},
                "completed_courses": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                },
            },
            "required": ["course_code", "completed_courses"],
            "additionalProperties": False,
        },
    },
}


# Chỉ các tool đúng chủ đề tư vấn khóa học được Agent sử dụng.
AVAILABLE_TOOLS = {
    "search_courses": search_courses,
    "get_course_details": get_course_details,
    "check_course_eligibility": check_course_eligibility,
}


# Hai tool cũ được giữ để test baseline của nhánh khác vẫn patch được. Chúng
# không nằm trong AVAILABLE_TOOLS nên Agent tư vấn khóa học sẽ không gọi chúng.
def get_weather(location: str) -> str:
    """Tool mẫu cũ, chỉ giữ tương thích; input sai trả ``LỖI:`` an toàn."""
    if not isinstance(location, str) or not location.strip():
        return "LỖI: 'location' phải là chuỗi không rỗng."
    locations = {
        "ha noi": "Thời tiết Hà Nội: 28°C, Nắng nhẹ, Độ ẩm 65%.",
        "tp.hcm": "Thời tiết TP.HCM: 33°C, Nắng nóng, Có mây.",
        "da nang": "Thời tiết Đà Nẵng: 30°C, Gió nhẹ, Mát mẻ.",
    }
    normalized_location = _normalize_text(location)
    for key, result in locations.items():
        if key in normalized_location:
            return result
    return f"LỖI: Không tìm thấy dữ liệu thời tiết cho địa điểm '{location.strip()}'."


def search_flights(origin: str, destination: str) -> str:
    """Tool mẫu cũ, chỉ giữ tương thích; input sai trả ``LỖI:`` an toàn."""
    origin_error = _validate_non_empty_string(origin, "origin")
    if origin_error:
        return origin_error
    destination_error = _validate_non_empty_string(destination, "destination")
    if destination_error:
        return destination_error
    return (
        f"Chuyến bay từ {origin.strip()} -> {destination.strip()} ngày mai:\n"
        "1. VN123 (08:00) - Giá: 1,500,000 VNĐ (Còn vé)\n"
        "2. VJ456 (14:30) - Giá: 1,200,000 VNĐ (Còn vé)"
    )
