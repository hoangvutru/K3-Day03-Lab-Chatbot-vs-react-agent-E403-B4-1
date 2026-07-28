import contextlib
import io
import unittest
from unittest.mock import patch

from src.app import run_baseline_chatbot, run_baseline_suite


class CountingProvider:
    def __init__(self):
        self.calls = []

    def generate(self, prompt, system_prompt=""):
        self.calls.append((prompt, system_prompt))
        return "Câu trả lời kiểm thử"


class BaselineProtocolTests(unittest.TestCase):
    def test_one_llm_call_and_zero_tool_calls_for_one_case(self):
        provider = CountingProvider()

        with contextlib.redirect_stdout(io.StringIO()):
            result = run_baseline_chatbot("Câu hỏi", provider)

        self.assertEqual(len(provider.calls), 1)
        self.assertEqual(result["llm_calls"], 1)
        self.assertEqual(result["tool_calls"], 0)

    def test_five_cases_make_five_llm_calls_and_never_call_tools(self):
        provider = CountingProvider()
        cases = [
            {
                "id": index,
                "category": "test",
                "question": f"Câu hỏi {index}",
                "expected_behavior": "test",
            }
            for index in range(1, 6)
        ]

        with patch("src.tools.get_weather") as weather_tool, patch(
            "src.tools.search_flights"
        ) as flight_tool, contextlib.redirect_stdout(io.StringIO()):
            results = run_baseline_suite(cases, provider)

        self.assertEqual(len(provider.calls), 5)
        self.assertEqual([result["llm_calls"] for result in results], [1] * 5)
        self.assertEqual(sum(result["tool_calls"] for result in results), 0)
        weather_tool.assert_not_called()
        flight_tool.assert_not_called()


if __name__ == "__main__":
    unittest.main()
