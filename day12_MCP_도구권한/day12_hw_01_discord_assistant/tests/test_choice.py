"""모델 선택지와 확률을 네 문장으로 확인합니다."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from mcp_clients import prepare_env
from routing import classify


def main():
    prepare_env()
    samples = [
        "내일 'RAG 평가 노트 정리' 할 일 추가해 줘",
        "오늘 할 일 추천해서 알림 채널에 보내 줘",
        "공부 채널의 최근 메시지 10개를 세 줄로 요약해 줘",
        "안녕",
    ]
    lines = []
    for question in samples:
        answer = classify(question)
        lines.append(f"{question}\n{answer.choice} {answer.probabilities}")
    report = "\n\n".join(lines)
    print(report)
    (HERE / "outputs/test_choice.txt").write_text(report + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
