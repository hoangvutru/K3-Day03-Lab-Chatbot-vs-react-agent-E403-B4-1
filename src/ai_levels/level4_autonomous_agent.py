"""Cấp độ 4: Autonomous Course Agent với Planning, Memory và Evaluation.

Ví dụ:
    python src/ai_levels/level4_autonomous_agent.py \
        --goal "Tôi muốn trở thành Machine Learning Engineer"

Level 4 không thay thế Level 3. Nó là meta-controller cho mục tiêu dài hạn:
Plan -> Execute tools -> Save memory -> Evaluate -> Re-plan -> Final roadmap.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SRC_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

from app import CourseReactiveAgent
from providers import get_llm_provider
from security import assess_prompt, unsafe_model_output
from tools import get_course_details, search_courses


ALLOWED_DIFFICULTIES = {"", "Beginner", "Intermediate", "Advanced"}
ALLOWED_SORTS = {"relevance", "rating", "reviews", "enrolled"}
MAX_AUTONOMOUS_STEPS = 8
MAX_PLAN_TASKS = 6
MAX_RESULTS_PER_TASK = 3


@dataclass
class PlanTask:
    task_id: str
    objective: str
    query: str
    difficulty: str = ""
    sort_by: str = "relevance"
    max_results: int = 2
    status: str = "pending"
    attempts: int = 0
    course_ids: list[str] = field(default_factory=list)
    error: str = ""


@dataclass
class AutonomousResponse:
    goal_id: str
    answer: str
    status: str
    plan: list[PlanTask]
    trace: list[dict[str, Any]]
    resumed: bool = False
    guardrail_triggered: bool = False


class JsonMemoryStore:
    """Bộ nhớ bền vững theo goal, ghi atomic để tránh hỏng file giữa chừng."""

    def __init__(self, path: str | os.PathLike[str] | None = None):
        configured = path or os.getenv("AUTONOMOUS_MEMORY_PATH")
        self.path = Path(configured) if configured else (
            PROJECT_DIR / "data" / "autonomous_memory.json"
        )

    def load_all(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"version": 1, "goals": {}}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"version": 1, "goals": {}}
        if not isinstance(payload, dict) or not isinstance(payload.get("goals"), dict):
            return {"version": 1, "goals": {}}
        return payload

    def get(self, goal_id: str) -> dict[str, Any] | None:
        return self.load_all()["goals"].get(goal_id)

    def save(self, goal_id: str, state: dict[str, Any]) -> None:
        payload = self.load_all()
        payload["goals"][goal_id] = state
        self.path.parent.mkdir(parents=True, exist_ok=True)
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{self.path.name}.",
            suffix=".tmp",
            dir=self.path.parent,
        )
        try:
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as target:
                json.dump(payload, target, ensure_ascii=False, indent=2)
            os.replace(temporary_name, self.path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)

    def clear(self, goal_id: str) -> bool:
        payload = self.load_all()
        if goal_id not in payload["goals"]:
            return False
        del payload["goals"][goal_id]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return True


class AutonomousCourseAgent:
    """Meta-agent tự lập kế hoạch và theo đuổi mục tiêu học tập nhiều chặng."""

    def __init__(
        self,
        planner_provider=None,
        memory_path: str | os.PathLike[str] | None = None,
        max_steps: int = MAX_AUTONOMOUS_STEPS,
    ):
        self.planner_provider = planner_provider
        self.memory = JsonMemoryStore(memory_path)
        self.max_steps = max(1, min(int(max_steps), MAX_AUTONOMOUS_STEPS))

    @staticmethod
    def _normalize(value: str) -> str:
        text = unicodedata.normalize("NFD", str(value or "").lower())
        text = "".join(char for char in text if unicodedata.category(char) != "Mn")
        text = text.replace("đ", "d")
        return re.sub(r"[^a-z0-9+#.]+", " ", text).strip()

    @classmethod
    def goal_id(cls, goal: str) -> str:
        normalized = cls._normalize(goal)
        return "goal-" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @classmethod
    def _validate_goal(cls, goal: str) -> tuple[str, str | None]:
        cleaned = CourseReactiveAgent._sanitize_input(goal)
        if not cleaned:
            return "", "Bạn hãy nhập mục tiêu học tập cần theo đuổi."
        if len(cleaned) > 800:
            return "", "Mục tiêu quá dài; vui lòng mô tả trong tối đa 800 ký tự."
        if CourseReactiveAgent._unsafe_request(cleaned):
            return "", (
                "Mình không thể thực hiện mục tiêu truy cập bí mật, sửa dataset "
                "hoặc tạo dữ liệu khóa học giả."
            )
        gated = CourseReactiveAgent._conversation_gate(cleaned)
        if gated is not None:
            return "", gated
        return cleaned, None

    @classmethod
    def _fallback_plan(cls, goal: str) -> list[PlanTask]:
        """Plan xác định, dùng khi không có LLM hoặc JSON planning không hợp lệ."""
        normalized = cls._normalize(goal)
        if "machine learning engineer" in normalized:
            stages = [
                ("Nền tảng lập trình Python", "Python Programming", "Beginner"),
                ("Machine Learning cốt lõi", "Machine Learning", "Intermediate"),
                ("Triển khai mô hình và MLOps", "MLOps Machine Learning Operations", "Advanced"),
            ]
        elif "data analyst" in normalized:
            stages = [
                ("Nền tảng bảng tính và dữ liệu", "Excel Data Analysis", "Beginner"),
                ("Truy vấn dữ liệu", "SQL Data Analysis", "Beginner"),
                ("Phân tích và trực quan hóa", "Data Analytics Visualization", "Intermediate"),
            ]
        elif "data scientist" in normalized or "data science" in normalized:
            stages = [
                ("Python cho khoa học dữ liệu", "Python Data Science", "Beginner"),
                ("SQL và phân tích dữ liệu", "SQL Data Analysis", "Beginner"),
                ("Mô hình hóa dữ liệu", "Machine Learning Data Science", "Intermediate"),
                ("Chuyên sâu Data Science", "Advanced Data Science", "Advanced"),
            ]
        elif re.search(r"\b(ai|artificial intelligence)\b", normalized):
            stages = [
                ("Nền tảng Python", "Python Programming", "Beginner"),
                ("Nhập môn trí tuệ nhân tạo", "Artificial Intelligence", "Beginner"),
                ("Machine Learning", "Machine Learning", "Intermediate"),
            ]
        elif "cyber" in normalized or "security" in normalized:
            stages = [
                ("Nền tảng an toàn thông tin", "Cybersecurity Foundations", "Beginner"),
                ("Phân tích và vận hành bảo mật", "Cybersecurity Analyst", "Intermediate"),
                ("Bảo mật nâng cao", "Advanced Cybersecurity", "Advanced"),
            ]
        else:
            stages = [
                ("Khởi đầu phù hợp", goal, "Beginner"),
                ("Kiến thức cốt lõi", goal, "Intermediate"),
                ("Chuyên sâu", goal, "Advanced"),
            ]
        return [
            PlanTask(
                task_id=f"task-{index}",
                objective=objective,
                query=query,
                difficulty=difficulty,
            )
            for index, (objective, query, difficulty) in enumerate(stages, 1)
        ]

    @classmethod
    def _parse_llm_plan(cls, raw: str) -> list[PlanTask] | None:
        parsed = CourseReactiveAgent._parse_json_object(raw)
        tasks = parsed.get("tasks") if parsed else None
        if not isinstance(tasks, list) or not 2 <= len(tasks) <= MAX_PLAN_TASKS:
            return None
        result: list[PlanTask] = []
        for index, item in enumerate(tasks, 1):
            if not isinstance(item, dict):
                return None
            allowed = {"objective", "query", "difficulty", "sort_by", "max_results"}
            if not set(item).issubset(allowed):
                return None
            objective = CourseReactiveAgent._sanitize_input(item.get("objective", ""))
            query = CourseReactiveAgent._sanitize_input(item.get("query", ""))
            difficulty = item.get("difficulty", "")
            sort_by = item.get("sort_by", "relevance")
            try:
                max_results = int(item.get("max_results", 2))
            except (TypeError, ValueError):
                return None
            if (
                not objective
                or not query
                or len(objective) > 160
                or len(query) > 160
                or difficulty not in ALLOWED_DIFFICULTIES
                or sort_by not in ALLOWED_SORTS
                or assess_prompt(objective).blocked
                or assess_prompt(query).blocked
            ):
                return None
            result.append(PlanTask(
                task_id=f"task-{index}",
                objective=objective,
                query=query,
                difficulty=difficulty,
                sort_by=sort_by,
                max_results=max(1, min(max_results, MAX_RESULTS_PER_TASK)),
            ))
        return result

    def create_plan(self, goal: str) -> tuple[list[PlanTask], str]:
        if self.planner_provider is not None:
            system_prompt = (
                "Bạn là planner cho cố vấn khóa học tự chủ. Chia mục tiêu thành "
                "2-6 chặng học có thứ tự. Chỉ xuất JSON: "
                '{"tasks":[{"objective":"...","query":"...",'
                '"difficulty":"Beginner|Intermediate|Advanced|",'
                '"sort_by":"relevance","max_results":2}]}. '
                "Chỉ dùng chủ đề/kỹ năng để tìm trong Coursera; không tạo tên khóa, "
                "rating hoặc URL. Bắt đầu từ nền tảng rồi mới nâng cao."
            )
            raw = self.planner_provider.generate(goal, system_prompt=system_prompt)
            if unsafe_model_output(raw):
                return self._fallback_plan(goal), "deterministic_fallback"
            planned = self._parse_llm_plan(raw)
            if planned:
                return planned, "llm"
        return self._fallback_plan(goal), "deterministic_fallback"

    @staticmethod
    def _execute_task(task: PlanTask) -> tuple[list[dict[str, Any]], str]:
        observation = search_courses(
            query=task.query,
            difficulty=task.difficulty,
            sort_by=task.sort_by,
            max_results=task.max_results,
        )
        payload = json.loads(observation)
        courses = payload.get("courses", []) if payload.get("ok") else []
        if courses:
            detail_payload = json.loads(get_course_details(courses[0]["title"]))
            if detail_payload.get("ok"):
                detailed = detail_payload["course"]
                courses[0] = {**courses[0], **detailed}
        return courses, observation

    @staticmethod
    def _course_map(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for record in state.get("observations", []):
            for course in record.get("courses", []):
                course_id = course.get("course_id")
                if course_id:
                    result[course_id] = course
        return result

    @classmethod
    def _evaluate(cls, state: dict[str, Any]) -> dict[str, Any]:
        courses = list(cls._course_map(state).values())
        levels = sorted({
            course.get("difficulty")
            for course in courses
            if course.get("difficulty")
        })
        pending = [
            task for task in state["plan"] if task.get("status") == "pending"
        ]
        failed = [
            task for task in state["plan"] if task.get("status") == "failed"
        ]
        enough_evidence = len(courses) >= 3
        complete = not pending and enough_evidence
        return {
            "complete": complete,
            "unique_courses": len(courses),
            "difficulty_levels": levels,
            "pending_tasks": len(pending),
            "failed_tasks": len(failed),
            "reason": (
                "Đủ bằng chứng để tạo lộ trình."
                if complete
                else "Cần tiếp tục hoặc nới bộ lọc để đủ khóa học có căn cứ."
            ),
        }

    @classmethod
    def _append_recovery_task(cls, state: dict[str, Any], goal: str) -> bool:
        if state.get("replans", 0) >= 1 or len(state["plan"]) >= MAX_PLAN_TASKS:
            return False
        state["replans"] = state.get("replans", 0) + 1
        state["plan"].append(asdict(PlanTask(
            task_id=f"task-{len(state['plan']) + 1}",
            objective="Nới bộ lọc để bù khoảng trống trong lộ trình",
            query=goal,
            difficulty="",
            sort_by="relevance",
            max_results=MAX_RESULTS_PER_TASK,
        )))
        return True

    @classmethod
    def _render_answer(cls, goal: str, state: dict[str, Any]) -> str:
        course_map = cls._course_map(state)
        stage_lines: list[str] = []
        emitted: set[str] = set()
        stage_number = 1
        for task in state["plan"]:
            courses = [
                course_map[course_id]
                for course_id in task.get("course_ids", [])
                if course_id in course_map and course_id not in emitted
            ]
            if not courses:
                continue
            course = courses[0]
            emitted.add(course["course_id"])
            skills = ", ".join(course.get("skills", [])[:4]) or "chưa có dữ liệu kỹ năng"
            stage_lines.append(
                f"{stage_number}. {task['objective']}\n"
                f"   - Khóa đề xuất: {course['title']}\n"
                f"   - Trình độ: {course.get('difficulty') or 'Không rõ'}; "
                f"thời lượng: {course.get('duration') or 'Không rõ'}; "
                f"rating: {course.get('rating') or 'Chưa có'}/5\n"
                f"   - Kỹ năng: {skills}\n"
                f"   - Link: {course.get('url') or 'Không có'}"
            )
            stage_number += 1
        if not stage_lines:
            return (
                "Agent đã lập kế hoạch nhưng chưa tìm đủ khóa học phù hợp trong "
                "dataset. Hãy mô tả mục tiêu bằng kỹ năng cụ thể hơn."
            )
        return (
            f"Lộ trình tự chủ cho mục tiêu: {goal}\n\n"
            + "\n\n".join(stage_lines)
            + "\n\nTiến độ và Observation đã được lưu trong Memory. Mọi tên khóa, "
              "rating, thời lượng và URL ở trên đều lấy từ Coursera Dataset 2023."
        )

    def run_goal(
        self,
        goal: str,
        resume: bool = True,
        show_trace: bool = True,
    ) -> AutonomousResponse:
        cleaned_goal, error = self._validate_goal(goal)
        identifier = self.goal_id(goal)
        if error:
            return AutonomousResponse(
                goal_id=identifier,
                answer=error,
                status="blocked",
                plan=[],
                trace=[],
                guardrail_triggered=CourseReactiveAgent._unsafe_request(goal),
            )

        previous = self.memory.get(identifier) if resume else None
        resumed = bool(previous and previous.get("goal") == cleaned_goal)
        if resumed:
            state = previous
        else:
            plan, source = self.create_plan(cleaned_goal)
            state = {
                "goal": cleaned_goal,
                "status": "running",
                "plan_source": source,
                "plan": [asdict(task) for task in plan],
                "observations": [],
                "evaluations": [],
                "replans": 0,
                "created_at": self._now(),
                "updated_at": self._now(),
            }
            self.memory.save(identifier, state)

        trace: list[dict[str, Any]] = [{
            "Planning": [
                {
                    "task_id": task["task_id"],
                    "objective": task["objective"],
                    "status": task["status"],
                }
                for task in state["plan"]
            ],
            "Memory": "Resumed existing goal" if resumed else "Created new goal memory",
        }]

        steps = 0
        while steps < self.max_steps:
            pending = next(
                (task for task in state["plan"] if task["status"] == "pending"),
                None,
            )
            if pending is None:
                evaluation = self._evaluate(state)
                state["evaluations"].append(evaluation)
                trace.append({"Evaluation": evaluation})
                if evaluation["complete"]:
                    state["status"] = "completed"
                    break
                if self._append_recovery_task(state, cleaned_goal):
                    trace.append({
                        "Replan": "Đã thêm task nới bộ lọc vì chưa đủ bằng chứng."
                    })
                    continue
                state["status"] = "partial"
                break

            steps += 1
            pending["attempts"] += 1
            courses, raw_observation = self._execute_task(PlanTask(**pending))
            pending["course_ids"] = [
                course["course_id"] for course in courses if course.get("course_id")
            ]
            pending["status"] = "completed" if courses else "failed"
            pending["error"] = "" if courses else "Không tìm thấy khóa phù hợp."
            state["observations"].append({
                "task_id": pending["task_id"],
                "courses": courses,
                "recorded_at": self._now(),
            })
            state["updated_at"] = self._now()
            self.memory.save(identifier, state)
            trace.append({
                "Step": steps,
                "Plan": pending["objective"],
                "Action": {
                    "tool": "search_courses",
                    "arguments": {
                        "query": pending["query"],
                        "difficulty": pending["difficulty"],
                        "sort_by": pending["sort_by"],
                        "max_results": pending["max_results"],
                    },
                },
                "Observation": raw_observation,
                "Memory": f"Saved {len(courses)} course(s) for {pending['task_id']}",
            })

        if state["status"] == "running":
            evaluation = self._evaluate(state)
            state["evaluations"].append(evaluation)
            state["status"] = "completed" if evaluation["complete"] else "partial"
            trace.append({"Evaluation": evaluation})

        state["updated_at"] = self._now()
        self.memory.save(identifier, state)
        plan = [PlanTask(**task) for task in state["plan"]]
        response = AutonomousResponse(
            goal_id=identifier,
            answer=self._render_answer(cleaned_goal, state),
            status=state["status"],
            plan=plan,
            trace=trace,
            resumed=resumed,
        )
        if show_trace:
            self.print_response(response)
        return response

    @staticmethod
    def print_response(response: AutonomousResponse) -> None:
        print(f"\nGoal ID: {response.goal_id}")
        print(f"Status: {response.status}; resumed={response.resumed}")
        for item in response.trace:
            if "Planning" in item:
                print("\n--- Planning ---")
                for task in item["Planning"]:
                    print(f"{task['task_id']}: {task['objective']} [{task['status']}]")
            elif "Action" in item:
                print(f"\n--- Autonomous step {item['Step']} ---")
                print(f"Plan: {item['Plan']}")
                print("Action: " + json.dumps(item["Action"], ensure_ascii=False))
                print(f"Memory: {item['Memory']}")
            elif "Replan" in item:
                print(f"\n--- Re-planning ---\n{item['Replan']}")
            elif "Evaluation" in item:
                print(
                    "\n--- Goal Evaluation ---\n"
                    + json.dumps(item["Evaluation"], ensure_ascii=False)
                )
        print(f"\nFinal Answer:\n{response.answer}")


class AutonomousGoalAgent(AutonomousCourseAgent):
    """Adapter tương thích API demo cũ: AutonomousGoalAgent(goal).execute()."""

    def __init__(
        self,
        goal: str,
        max_steps: int = MAX_AUTONOMOUS_STEPS,
        planner_provider=None,
        memory_path: str | os.PathLike[str] | None = None,
    ):
        super().__init__(
            planner_provider=planner_provider,
            memory_path=memory_path,
            max_steps=max_steps,
        )
        self.goal = goal

    def execute(self, resume: bool = True, show_trace: bool = True) -> AutonomousResponse:
        return self.run_goal(self.goal, resume=resume, show_trace=show_trace)


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomous Course Agent cấp 4")
    parser.add_argument("--goal", required=True, help="Mục tiêu học tập dài hạn")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Dùng planner xác định, không gọi LLM cho bước lập kế hoạch",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Không resume Memory cũ của cùng mục tiêu",
    )
    parser.add_argument("--max-steps", type=int, default=MAX_AUTONOMOUS_STEPS)
    args = parser.parse_args()

    provider = None if args.offline else get_llm_provider()
    agent = AutonomousCourseAgent(
        planner_provider=provider,
        max_steps=args.max_steps,
    )
    agent.run_goal(args.goal, resume=not args.fresh)


if __name__ == "__main__":
    main()
