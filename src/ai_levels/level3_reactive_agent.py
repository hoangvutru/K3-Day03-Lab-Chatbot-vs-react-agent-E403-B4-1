"""Demo riêng cấp độ 3: Reactive Agent có khả năng gọi tool catalog."""

import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import CourseReactiveAgent


if __name__ == "__main__":
    agent = CourseReactiveAgent()
    agent.run("Tôi muốn học phân tích dữ liệu bằng Python ở mức cơ bản")
