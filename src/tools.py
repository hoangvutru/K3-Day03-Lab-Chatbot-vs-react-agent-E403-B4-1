"""Công cụ tra cứu cho Trợ lý tư vấn khóa học Coursera.

Các tool chỉ đọc dữ liệu CSV cục bộ. Kết quả luôn là JSON để ReAct Agent có
thể dùng Observation một cách ổn định, kể cả khi không có API key của LLM.
"""

from __future__ import annotations

import ast
import csv
import json
import math
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT_DIR / "data" / "coursera-course-dataset" / "coursera_courses.csv"

STOP_WORDS = {
    "a", "an", "and", "are", "bat", "biet", "ca", "cho", "con", "course", "cua",
    "các", "cac", "dau", "deo", "em",
    "for", "gi", "gì", "hoc", "học", "i", "in", "is", "khoa", "khóa", "la",
    "là", "muon", "muốn", "of", "phu", "phù", "the", "thi", "thì", "to", "toi",
    "suc", "tao", "tôi", "va", "và", "vat", "voi", "với",
}

VI_EN_PHRASES = {
    "khoa hoc": "course",
    "tri tue nhan tao": "artificial intelligence",
    "khoa hoc du lieu": "data science",
    "phan tich du lieu": "data analysis analytics",
    "lap trinh": "programming",
    "an ninh mang": "cybersecurity security",
    "kinh doanh": "business",
    "tiep thi": "marketing",
    "tai chinh": "finance",
    "thiet ke": "design",
    "quan ly du an": "project management",
    "nguoi moi": "beginner",
    "co ban": "beginner fundamentals",
    "trung cap": "intermediate",
    "nang cao": "advanced",
}


def _plain_text(value: Any) -> str:
    text = unicodedata.normalize("NFD", str(value or "").lower())
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = text.replace("đ", "d")
    return re.sub(r"[^a-z0-9+#.]+", " ", text).strip()


def _expand_vietnamese(text: str) -> str:
    normalized = _plain_text(text)
    for source, target in VI_EN_PHRASES.items():
        normalized = normalized.replace(source, f"{source} {target}")
    return normalized


def _tokens(text: str) -> list[str]:
    return [
        token
        for token in _expand_vietnamese(text).split()
        if len(token) > 1 and token not in STOP_WORDS
    ]


def _parse_list(value: str) -> list[str]:
    if not value or value == "[]":
        return []
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except (SyntaxError, ValueError):
        pass
    return [item.strip() for item in value.split(",") if item.strip()]


def _number(value: str, default: float = 0.0) -> float:
    try:
        normalized = str(value).replace(",", "").strip().lower()
        multiplier = 1.0
        if normalized.endswith("k"):
            normalized, multiplier = normalized[:-1], 1_000.0
        elif normalized.endswith("m"):
            normalized, multiplier = normalized[:-1], 1_000_000.0
        return float(normalized) * multiplier
    except (TypeError, ValueError):
        return default


class CourseCatalog:
    """Nạp và tìm kiếm catalog bằng BM25 rút gọn, không cần thư viện ngoài."""

    def __init__(self, csv_path: str | Path | None = None):
        configured_path = os.getenv("COURSE_DATASET_PATH")
        self.csv_path = Path(csv_path or configured_path or DEFAULT_DATASET)
        self.courses: list[dict[str, Any]] = []
        self.document_frequency: Counter[str] = Counter()
        self._load()

    def _load(self) -> None:
        if not self.csv_path.exists():
            raise FileNotFoundError(
                f"Không tìm thấy dataset tại '{self.csv_path}'. "
                "Hãy tải coursera_courses.csv hoặc cấu hình COURSE_DATASET_PATH."
            )

        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as source:
            for index, row in enumerate(csv.DictReader(source), start=1):
                skills = _parse_list(row.get("course_skills", ""))
                summary = " ".join(_parse_list(row.get("course_summary", "")))
                course = {
                    "course_id": f"CRS-{index:04d}",
                    "title": row.get("course_title", "").strip(),
                    "organization": row.get("course_organization", "").strip(),
                    "certificate_type": row.get("course_certificate_type", "").strip(),
                    "duration": row.get("course_time", "").strip(),
                    "rating": _number(row.get("course_rating", "")),
                    "reviews": int(_number(row.get("course_reviews_num", ""))),
                    "difficulty": row.get("course_difficulty", "").strip(),
                    "url": row.get("course_url", "").strip(),
                    "enrolled": int(_number(row.get("course_students_enrolled", ""))),
                    "skills": skills,
                    "summary": summary,
                    "description": row.get("course_description", "").strip(),
                }
                course["_title_tokens"] = Counter(_tokens(course["title"]))
                course["_skill_tokens"] = Counter(_tokens(" ".join(skills)))
                course["_body_tokens"] = Counter(
                    _tokens(f"{summary} {course['organization']}")
                )
                all_tokens = (
                    set(course["_title_tokens"])
                    | set(course["_skill_tokens"])
                    | set(course["_body_tokens"])
                )
                self.document_frequency.update(all_tokens)
                self.courses.append(course)

    def _idf(self, token: str) -> float:
        total = len(self.courses)
        frequency = self.document_frequency.get(token, 0)
        return math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))

    @staticmethod
    def _public(course: dict[str, Any], score: float | None = None) -> dict[str, Any]:
        result = {key: value for key, value in course.items() if not key.startswith("_")}
        result["skills"] = result["skills"][:8]
        result["description"] = result["description"][:350]
        if score is not None:
            result["match_score"] = round(min(100.0, score), 1)
        return result

    def search(
        self,
        query: str,
        difficulty: str = "",
        organization: str = "",
        min_rating: float = 0.0,
        duration: str = "",
        certificate_type: str = "",
        sort_by: str = "relevance",
        max_results: int = 5,
    ) -> list[dict[str, Any]]:
        query_tokens = Counter(_tokens(query))
        wanted_difficulty = _plain_text(difficulty)
        wanted_org = _plain_text(organization)
        wanted_duration = _plain_text(duration)
        wanted_certificate = _plain_text(certificate_type)
        ranked: list[tuple[float, dict[str, Any]]] = []

        for course in self.courses:
            if wanted_difficulty and wanted_difficulty not in _plain_text(course["difficulty"]):
                continue
            if wanted_org and wanted_org not in _plain_text(course["organization"]):
                continue
            if min_rating and course["rating"] < float(min_rating):
                continue
            if wanted_duration and wanted_duration not in _plain_text(course["duration"]):
                continue
            if (
                wanted_certificate
                and wanted_certificate not in _plain_text(course["certificate_type"])
            ):
                continue

            relevance = 0.0
            matched = 0
            strong_matched = 0
            for token, query_count in query_tokens.items():
                title_count = course["_title_tokens"].get(token, 0)
                skill_count = course["_skill_tokens"].get(token, 0)
                body_count = course["_body_tokens"].get(token, 0)
                if title_count or skill_count or body_count:
                    matched += 1
                    if title_count or skill_count:
                        strong_matched += 1
                    field_weight = min(2, title_count) * 4.5
                    field_weight += min(2, skill_count) * 3.5
                    field_weight += min(2, body_count) * 0.8
                    relevance += self._idf(token) * field_weight * min(2, query_count)

            coverage = 1.0
            if query_tokens:
                if matched == 0 or strong_matched == 0:
                    continue
                coverage = matched / len(query_tokens)
                if len(query_tokens) >= 4 and coverage < 0.25:
                    continue
            quality = (course["rating"] / 5.0) * 4.0
            popularity = min(3.0, math.log10(course["enrolled"] + 1) * 0.6)
            raw_score = relevance * (0.65 + coverage) + quality + popularity
            if query_tokens and _plain_text(query) == _plain_text(course["title"]):
                raw_score += 10_000.0
            ranked.append((raw_score, course))

        sort_keys = {
            "rating": lambda item: (
                item[1]["rating"],
                item[1]["reviews"],
                item[1]["enrolled"],
            ),
            "reviews": lambda item: (
                item[1]["reviews"],
                item[1]["rating"],
                item[1]["enrolled"],
            ),
            "enrolled": lambda item: (
                item[1]["enrolled"],
                item[1]["rating"],
                item[1]["reviews"],
            ),
            "relevance": lambda item: (
                item[0],
                item[1]["rating"],
                item[1]["enrolled"],
            ),
        }
        ranked.sort(key=sort_keys.get(sort_by, sort_keys["relevance"]), reverse=True)
        if not ranked:
            return []

        best_score = ranked[0][0]
        return [
            self._public(course, 100 * score / best_score)
            for score, course in ranked[: max(1, min(int(max_results), 10))]
        ]

    def find_by_title(self, title: str) -> dict[str, Any] | None:
        wanted = _plain_text(title)
        if not wanted:
            return None
        exact = next(
            (course for course in self.courses if _plain_text(course["title"]) == wanted),
            None,
        )
        if exact:
            return self._public(exact)
        matches = self.search(title, max_results=1)
        return matches[0] if matches else None


_CATALOG: CourseCatalog | None = None


def get_catalog() -> CourseCatalog:
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = CourseCatalog()
    return _CATALOG


def _json_result(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def search_courses(
    query: str = "",
    difficulty: str = "",
    organization: str = "",
    min_rating: float = 0.0,
    duration: str = "",
    certificate_type: str = "",
    sort_by: str = "relevance",
    max_results: int = 5,
) -> str:
    """Tìm và xếp hạng khóa học theo mục tiêu/kỹ năng của sinh viên."""
    try:
        courses = get_catalog().search(
            query=query,
            difficulty=difficulty,
            organization=organization,
            min_rating=min_rating,
            duration=duration,
            certificate_type=certificate_type,
            sort_by=sort_by,
            max_results=max_results,
        )
        return _json_result({
            "ok": True,
            "query": query,
            "filters": {
                "difficulty": difficulty,
                "organization": organization,
                "min_rating": min_rating,
                "duration": duration,
                "certificate_type": certificate_type,
                "sort_by": sort_by,
            },
            "count": len(courses),
            "courses": courses,
        })
    except Exception as exc:
        return _json_result({"ok": False, "error": str(exc), "courses": []})


def get_course_details(title: str) -> str:
    """Lấy thông tin chi tiết của khóa học gần đúng theo tiêu đề."""
    try:
        course = get_catalog().find_by_title(title)
        if not course:
            return _json_result({"ok": False, "error": f"Không tìm thấy khóa học '{title}'."})
        return _json_result({"ok": True, "course": course})
    except Exception as exc:
        return _json_result({"ok": False, "error": str(exc)})


def compare_courses(course_a: str, course_b: str) -> str:
    """So sánh hai khóa học dựa hoàn toàn trên dữ liệu CSV."""
    try:
        first = get_catalog().find_by_title(course_a)
        second = get_catalog().find_by_title(course_b)
        missing = [
            name
            for name, course in ((course_a, first), (course_b, second))
            if course is None
        ]
        if missing:
            return _json_result({
                "ok": False,
                "error": f"Không tìm thấy: {', '.join(missing)}.",
            })
        return _json_result({"ok": True, "course_a": first, "course_b": second})
    except Exception as exc:
        return _json_result({"ok": False, "error": str(exc)})


TOOL_SCHEMAS = {
    "search_courses": {
        "description": "Tìm Top-N khóa học theo mục tiêu, kỹ năng và bộ lọc.",
        "parameters": [
            "query",
            "difficulty",
            "organization",
            "min_rating",
            "duration",
            "certificate_type",
            "sort_by",
            "max_results",
        ],
    },
    "get_course_details": {
        "description": "Tra cứu thông tin một khóa học theo tên.",
        "parameters": ["title"],
    },
    "compare_courses": {
        "description": "So sánh hai khóa học theo dữ liệu thật.",
        "parameters": ["course_a", "course_b"],
    },
}

AVAILABLE_TOOLS = {
    "search_courses": search_courses,
    "get_course_details": get_course_details,
    "compare_courses": compare_courses,
}
