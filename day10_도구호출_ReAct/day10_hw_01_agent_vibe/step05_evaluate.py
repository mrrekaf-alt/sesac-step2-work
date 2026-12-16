"""다섯 질문의 도구 순서를 비교합니다. --live일 때만 API를 호출합니다."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import step02_todo
from openai import APIError
from step04_agent import HERE, MODEL, build_agent, run_agent, show_messages

OUTPUT = HERE / "outputs" / "05_tool_order.json"

# 예상은 비교에만 사용합니다. 모델에는 질문만 전달합니다.
CASES = [
    ("2026년 12월 공휴일을 찾아 그날 볼 모의 면접 영상 한 편을 검색하고, 제목과 링크를 그날 할 일로 등록해 줘.",
     ["get_special_days", "search_youtube", "add_todo"]),
    ("2026년 12월 25일에 등록된 할 일을 보여 줘.", ["list_todos"]),
    ("면접 직전에 긴장을 푸는 방법을 한 문장으로 알려 줘.", []),
    ("2026년 11월 공휴일이 언제야?", ["get_special_days"]),
    ("STAR 기법 면접 답변 영상 하나를 찾아 조회수와 길이도 알려 줘.",
     ["search_youtube", "get_video_details"]),
]


def evaluate():
    agent = build_agent()
    cases = []
    # 앞선 질문의 영향은 없애되, 등록과 조회는 같은 임시 DB를 사용합니다.
    with TemporaryDirectory() as folder, patch.object(
        step02_todo, "DB_PATH", Path(folder) / "todos.db"
    ):
        for question, expected in CASES:
            result = run_agent(agent, question)
            records = show_messages(result["messages"])
            actual = [call["name"] for msg in records for call in msg.get("tool_calls", [])]
            cases.append({
                "today": result["today"], "question": question,
                "expected": expected, "actual": actual, "messages": records,
            })
    report = {"model": MODEL, "cases": cases}
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="실제 모델을 호출하고 기록을 갱신합니다.")
    args = parser.parse_args()
    if args.live:
        try:
            report = evaluate()
        except APIError as error:
            raise SystemExit(f"Solar 요청 실패 ({type(error).__name__})") from None
    else:
        if not OUTPUT.exists():
            raise SystemExit("저장된 결과가 없습니다. --live로 먼저 실행해 주세요.")
        report = json.loads(OUTPUT.read_text(encoding="utf-8"))
        print("저장된 실행 결과를 표시합니다.")
    for number, case in enumerate(report["cases"], 1):
        print(f"\n[{number}] {case['question']}")
        print("예상:", " → ".join(case["expected"]) or "없음")
        print("실제:", " → ".join(case["actual"]) or "없음")
        print("일치" if case["expected"] == case["actual"] else "차이 있음")
        print(case["messages"][-1]["content"])


if __name__ == "__main__":
    main()
