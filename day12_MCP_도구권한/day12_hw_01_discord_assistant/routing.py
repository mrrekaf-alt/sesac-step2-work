"""Jev로 이번 요청의 유형을 고릅니다."""

import os

from langchain_typesafe import Choice, TypeSafeClassifier

QUESTION = Choice(
    instructions=(
        "영상 검색은 자료 조사, 이미지 생성이나 첨부는 이미지 만들기입니다. 채널 게시가 포함되어도 이 두 유형이 우선입니다. 그 외 할 일 추천을 채널로 보내는 등 "
        "디스코드 동작이 포함되면 디스코드를 선택하세요. 이어지는 질문은 앞 유형을 참고하세요."
    ),
    criteria={
        "자료 조사": "유튜브 영상 검색과 검색 결과 공유",
        "이미지 만들기": "이미지·배너 생성 또는 만들어 둔 이미지 첨부",
        "할 일": "개인 할 일 등록·조회·수정·삭제, 일정 추천, 공휴일과 남은 날짜 계산",
        "디스코드": "서버나 채널의 글을 읽거나 요약하고, 알림이나 추천을 특정 채널에 보내는 요청",
        "일반 대화": "인사, 잡담과 도구가 필요 없는 일반 질문",
    },
)


def classify(text: str, previous: str = ""):
    jev = TypeSafeClassifier(model="jev", api_key=os.getenv("TIMELY_API_KEY"), base_url="https://api.timelyrouter.ai")
    result = jev.invoke({
        "state": f"앞 유형: {previous or '없음'}\n이번 요청: {text}",
        "questions": {"route": QUESTION},
    })
    return result.choices["route"]
