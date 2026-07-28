"""Unit test độc lập cho các tool trước khi tích hợp Agent."""

import unittest

from src.tools import (
    AVAILABLE_TOOLS,
    TOOL_SCHEMAS,
    check_course_eligibility,
    get_course_details,
    search_courses,
)


class SearchCoursesTests(unittest.TestCase):
    def test_search_is_accent_and_case_insensitive(self):
        result = search_courses("PYTHON")
        self.assertIn("CS101", result)
        self.assertIn("DS201", result)

    def test_search_can_filter_department(self):
        result = search_courses("lap trinh", "CONG NGHE THONG TIN")
        self.assertIn("CS101", result)
        self.assertIn("CS201", result)
        self.assertNotIn("DS201", result)

    def test_invalid_and_unknown_inputs_return_error(self):
        for value in (None, 123, "   "):
            with self.subTest(value=value):
                self.assertTrue(search_courses(value).startswith("LỖI:"))
        self.assertTrue(search_courses("y học").startswith("LỖI:"))
        self.assertTrue(search_courses("python", None).startswith("LỖI:"))


class CourseDetailsTests(unittest.TestCase):
    def test_known_course_returns_complete_contract(self):
        result = get_course_details("cs201")
        for field in ("Mã:", "Tên:", "Khoa:", "Tín chỉ:", "Trình độ:", "Tiên quyết:", "Chủ đề:"):
            self.assertIn(field, result)
        self.assertIn("CS101", result)

    def test_unknown_or_invalid_code_returns_error(self):
        for value in ("UNKNOWN", "", None, 101):
            with self.subTest(value=value):
                self.assertTrue(get_course_details(value).startswith("LỖI:"))


class EligibilityTests(unittest.TestCase):
    def test_student_is_eligible(self):
        result = check_course_eligibility("CS201", ["cs101"])
        self.assertTrue(result.startswith("ĐỦ ĐIỀU KIỆN:"))

    def test_missing_prerequisites_are_reported(self):
        result = check_course_eligibility("DS201", ["CS101"])
        self.assertTrue(result.startswith("CHƯA ĐỦ ĐIỀU KIỆN:"))
        self.assertIn("MATH101", result)

    def test_invalid_inputs_return_error_without_crashing(self):
        cases = [
            (None, []),
            ("UNKNOWN", []),
            ("CS201", None),
            ("CS201", "CS101"),
            ("CS201", ["CS101", 123]),
        ]
        for course_code, completed in cases:
            with self.subTest(course_code=course_code, completed=completed):
                result = check_course_eligibility(course_code, completed)
                self.assertTrue(result.startswith("LỖI:"))


class ToolRegistryTests(unittest.TestCase):
    def test_available_tools_contains_only_course_advisor_tools(self):
        expected = {
            "search_courses",
            "get_course_details",
            "check_course_eligibility",
        }
        self.assertEqual(set(AVAILABLE_TOOLS), expected)
        self.assertEqual(set(TOOL_SCHEMAS), expected)
        self.assertTrue(all(callable(tool) for tool in AVAILABLE_TOOLS.values()))

    def test_every_registered_tool_has_contract_docstring(self):
        for name, tool in AVAILABLE_TOOLS.items():
            with self.subTest(tool=name):
                doc = tool.__doc__ or ""
                for contract_field in (
                    "Name:",
                    "Purpose:",
                    "Input schema:",
                    "Output schema:",
                    "Error semantics:",
                    "Side effect:",
                    "Example:",
                    "Safety:",
                ):
                    self.assertIn(contract_field, doc)


if __name__ == "__main__":
    unittest.main()
