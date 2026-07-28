"""HTTP API và static server cho giao diện Autonomous Agent cấp 4.

Development:
    python src/phase4_ui_server.py --port 8000
    cd ui/phase4
    npm run dev

Production local:
    cd ui/phase4
    npm run build
    cd ../..
    python src/phase4_ui_server.py --port 8000
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


SRC_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SRC_DIR.parent
LEVELS_DIR = SRC_DIR / "ai_levels"
sys.path.insert(0, str(SRC_DIR))
sys.path.insert(0, str(LEVELS_DIR))

from level4_autonomous_agent import AutonomousCourseAgent
from providers import get_llm_provider


DEFAULT_DIST_DIR = PROJECT_DIR / "ui" / "phase4" / "dist"
MAX_REQUEST_BYTES = 16_384


class Phase4UIService:
    """Lớp dịch vụ tách khỏi HTTP để kiểm thử không cần mở port."""

    def __init__(self, memory_path: str | os.PathLike[str] | None = None):
        self.memory_path = memory_path

    def execute(self, payload: dict[str, Any]) -> dict[str, Any]:
        goal = str(payload.get("goal", ""))
        offline = bool(payload.get("offline", False))
        resume = bool(payload.get("resume", True))
        try:
            max_steps = int(payload.get("max_steps", 8))
        except (TypeError, ValueError):
            max_steps = 8

        provider = None if offline else get_llm_provider()
        agent = AutonomousCourseAgent(
            planner_provider=provider,
            memory_path=self.memory_path,
            max_steps=max_steps,
        )
        response = agent.run_goal(goal, resume=resume, show_trace=False)
        memory_state = agent.memory.get(response.goal_id) or {}
        return {
            "ok": response.status not in {"blocked"},
            "goal_id": response.goal_id,
            "status": response.status,
            "resumed": response.resumed,
            "guardrail_triggered": response.guardrail_triggered,
            "answer": response.answer,
            "plan_source": memory_state.get("plan_source", "not_created"),
            "created_at": memory_state.get("created_at"),
            "updated_at": memory_state.get("updated_at"),
            "replans": memory_state.get("replans", 0),
            "evaluations": memory_state.get("evaluations", []),
            "plan": [asdict(task) for task in response.plan],
            "trace": response.trace,
        }

    def inspect(self, goal: str) -> dict[str, Any]:
        identifier = AutonomousCourseAgent.goal_id(goal)
        agent = AutonomousCourseAgent(
            planner_provider=None,
            memory_path=self.memory_path,
        )
        state = agent.memory.get(identifier)
        return {
            "ok": state is not None,
            "goal_id": identifier,
            "state": state,
        }

    def reset(self, goal: str) -> dict[str, Any]:
        identifier = AutonomousCourseAgent.goal_id(goal)
        agent = AutonomousCourseAgent(
            planner_provider=None,
            memory_path=self.memory_path,
        )
        removed = agent.memory.clear(identifier)
        return {"ok": removed, "goal_id": identifier}


class Phase4RequestHandler(BaseHTTPRequestHandler):
    server_version = "Phase4CourseUI/1.0"
    service = Phase4UIService()
    dist_dir = DEFAULT_DIST_DIR

    def log_message(self, format_string: str, *args: Any) -> None:
        print(
            f"[ui] {self.address_string()} "
            f"{format_string % args}",
            flush=True,
        )

    def _json_response(
        self,
        payload: dict[str, Any],
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(encoded)

    def _read_json(self) -> dict[str, Any] | None:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            return None
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._json_response({
                "ok": True,
                "service": "phase4-autonomous-course-agent",
                "dist_ready": self.dist_dir.exists(),
            })
            return
        if parsed.path == "/api/memory":
            goal = parse_qs(parsed.query).get("goal", [""])[0]
            if not goal:
                self._json_response(
                    {"ok": False, "error": "Thiếu goal."},
                    HTTPStatus.BAD_REQUEST,
                )
                return
            self._json_response(self.service.inspect(goal))
            return
        self._serve_static(parsed.path)

    def do_POST(self) -> None:
        if self.path != "/api/goals":
            self._json_response(
                {"ok": False, "error": "Endpoint không tồn tại."},
                HTTPStatus.NOT_FOUND,
            )
            return
        payload = self._read_json()
        if payload is None:
            self._json_response(
                {"ok": False, "error": "JSON không hợp lệ hoặc quá lớn."},
                HTTPStatus.BAD_REQUEST,
            )
            return
        try:
            result = self.service.execute(payload)
        except Exception as exc:
            self._json_response(
                {
                    "ok": False,
                    "error": "Không thể chạy goal.",
                    "detail": str(exc)[:300],
                },
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return
        self._json_response(result)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/memory":
            self._json_response(
                {"ok": False, "error": "Endpoint không tồn tại."},
                HTTPStatus.NOT_FOUND,
            )
            return
        goal = parse_qs(parsed.query).get("goal", [""])[0]
        if not goal:
            self._json_response(
                {"ok": False, "error": "Thiếu goal."},
                HTTPStatus.BAD_REQUEST,
            )
            return
        self._json_response(self.service.reset(goal))

    def _serve_static(self, request_path: str) -> None:
        if not self.dist_dir.exists():
            self._json_response(
                {
                    "ok": False,
                    "error": "Frontend chưa build.",
                    "hint": "Chạy: cd ui/phase4 && npm install && npm run build",
                },
                HTTPStatus.SERVICE_UNAVAILABLE,
            )
            return

        relative = request_path.lstrip("/") or "index.html"
        candidate = (self.dist_dir / relative).resolve()
        root = self.dist_dir.resolve()
        if root not in candidate.parents and candidate != root:
            self._json_response(
                {"ok": False, "error": "Đường dẫn không hợp lệ."},
                HTTPStatus.BAD_REQUEST,
            )
            return
        if not candidate.is_file():
            candidate = root / "index.html"

        content = candidate.read_bytes()
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header(
            "Cache-Control",
            "no-cache" if candidate.name == "index.html" else "public, max-age=31536000",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    parser = argparse.ArgumentParser(description="UI server cho Agent cấp 4")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--dist",
        default=str(DEFAULT_DIST_DIR),
        help="Thư mục frontend đã build.",
    )
    parser.add_argument(
        "--memory",
        default=os.getenv("AUTONOMOUS_MEMORY_PATH"),
        help="Đường dẫn Memory JSON tùy chọn.",
    )
    args = parser.parse_args()

    Phase4RequestHandler.dist_dir = Path(args.dist)
    Phase4RequestHandler.service = Phase4UIService(args.memory)
    server = ThreadingHTTPServer((args.host, args.port), Phase4RequestHandler)
    print(
        f"Phase 4 UI đang chạy tại http://{args.host}:{args.port}",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng Phase 4 UI.", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
