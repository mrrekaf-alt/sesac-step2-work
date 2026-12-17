"""1단계 · Jev 발화 분류와 면접관 선택. 실행 명령은 uv run python step01_router.py"""

import json
import os
import re
import sys
from functools import partial
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import dotenv_values
from langchain_typesafe import Choice, TypeSafeClassifier
from langgraph.graph import END, START, StateGraph, add_messages
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
QUESTION_NODES = {"기술": "기술 질문", "인성": "인성 질문", "압박": "압박 질문"}


class InterviewState(TypedDict):
    messages: Annotated[list, add_messages]
    company: str
    job: str
    interviewer: str | None
    current_question: str | None
    intent: str | None
    intent_probs: dict[str, float]
    interviewer_probs: dict[str, float]


def new_state(company: str, job: str) -> InterviewState:
    return {
        "messages": [], "company": company, "job": job,
        "interviewer": None, "current_question": None, "intent": None,
        "intent_probs": {}, "interviewer_probs": {},
    }


def load_env():
    for folder in (HERE, *HERE.parents):
        if (folder / "pyproject.toml").is_file() and (folder / ".env").is_file():
            key = dotenv_values(folder / ".env").get("TIMELY_API_KEY")
            if key:
                os.environ["TIMELY_API_KEY"] = key
            break


def create_classifier():
    load_env()
    if not os.getenv("TIMELY_API_KEY"):
        raise RuntimeError("저장소 맨 위 .env의 TIMELY_API_KEY 설정을 확인해 주세요.")
    return TypeSafeClassifier(
        model="jev", api_key=os.environ["TIMELY_API_KEY"],
        base_url="https://api.timelyrouter.ai", timeout=30,
    )


def classify_intent(state: InterviewState, *, classifier, question):
    text = state["messages"][-1].content
    # 선택 전에는 "아무거나 해 줘"처럼 맥락이 필요한 요청이 있다.
    context = text
    if state["interviewer"] is None:
        context = {
            "현재 단계": "면접관 선택 대기 중. 기술, 인성, 압박 중 어느 면접으로 시작할지 사용자에게 물었다.",
            "사용자 발화": text,
        }
    answer = classifier.invoke({
        "state": context,
        "questions": {"intent": question},
    }).choices["intent"]
    return {
        "intent": answer.choice,
        "intent_probs": answer.probabilities,
        "interviewer_probs": {},  # 직전 턴의 선택 확률을 다시 표시하지 않는다.
    }


def select_interviewer(state: InterviewState, *, classifier, question):
    answer = classifier.invoke({
        "state": state["messages"][-1].content,
        "questions": {"interviewer": question},
    }).choices["interviewer"]
    return {"interviewer": answer.choice, "interviewer_probs": answer.probabilities}


def clear_request(text: str) -> bool:
    """한 종류를 명시한 선택 표현만 통과시킨다. 실제 선택은 Jev가 한다."""
    text = re.sub(r"\s+", "", text).rstrip(".!~")
    if sum(name in text for name in QUESTION_NODES) != 1:
        return False
    if re.search(r"회사|직무|말고|제외|싫|고민|않|하지마", text):
        return False
    # '인성'처럼 이름만 답하거나 '압박 면접으로 할래'처럼 직접 요청한 경우
    selection = r"(기술|인성|압박)(면접관?)?(으로|로|을|를)?"
    request = r"(시작|선택|진행|부탁)?(해줘|해주세요|할래요?|할게요?|하자|해요?|합니다|요|입니다|원해요?|원합니다|하고싶어요?)?"
    return bool(re.search(selection + request + "$", text))


def route_intent(state: InterviewState) -> str:
    if state["intent"] == "면접관 선택":
        if state["interviewer"] is None and clear_request(state["messages"][-1].content):
            return "면접관 고르기"
        return "진행 안내"
    if state["intent"] == "면접 답변":
        return "답변 채점" if state["current_question"] else "진행 안내"
    return {"결과 요청": "결과 조회", "잡담": "잡담 응대"}[state["intent"]]


def route_interviewer(state: InterviewState) -> str:
    return QUESTION_NODES[state["interviewer"]]


# 1단계는 질문이나 점수를 만들지 않고 도착한 위치만 표시한다.
def question_placeholder(state: InterviewState):
    text = f"[{state['interviewer']} 질문] 답변을 기다립니다."
    return {"messages": [("assistant", text)], "current_question": text}


def evaluate_answer(state: InterviewState):
    return {"messages": [("assistant", "[답변 채점] 답변을 받았습니다.")], "current_question": None}


def show_result(state: InterviewState):
    return {"messages": [("assistant", "[결과 조회] 아직 채점 기록이 없습니다.")]}


def small_talk(state: InterviewState):
    return {"messages": [("assistant", "[잡담 응대] 면접 연습을 이어 갈까요?")]}


def guide_user(state: InterviewState):
    if state["intent"] == "면접관 선택" and (
        state["interviewer"] or re.search(r"회사|직무", state["messages"][-1].content)
    ):
        text = "회사, 직무, 면접관을 바꾸려면 새 세션을 열어 주세요."
    elif state["interviewer"] is None:
        text = "기술, 인성, 압박 중 하나를 골라 이름을 말해 주세요."
    else:
        text = "현재 답변을 기다리는 질문이 없습니다."
    return {"messages": [("assistant", text)]}


def build_graph(classifier):
    # 실험 파일에서는 질문 정의만 읽는다. 분류 결과는 매번 Jev에 요청한다.
    questions = json.loads((OUTPUTS / "01_jev_choice.json").read_text(encoding="utf-8"))["questions"]
    graph = StateGraph(InterviewState)
    graph.add_node("발화 분류", partial(
        classify_intent, classifier=classifier, question=Choice(**questions["intent"])
    ))
    graph.add_node("면접관 고르기", partial(
        select_interviewer, classifier=classifier, question=Choice(**questions["interviewer"])
    ))
    placeholders = {
        "기술 질문": question_placeholder, "인성 질문": question_placeholder,
        "압박 질문": question_placeholder, "답변 채점": evaluate_answer,
        "결과 조회": show_result, "잡담 응대": small_talk, "진행 안내": guide_user,
    }
    for name, node in placeholders.items():
        graph.add_node(name, node)
        graph.add_edge(name, END)
    graph.add_edge(START, "발화 분류")
    graph.add_conditional_edges("발화 분류", route_intent, [
        "면접관 고르기", "답변 채점", "결과 조회", "잡담 응대", "진행 안내",
    ])
    graph.add_conditional_edges("면접관 고르기", route_interviewer, list(QUESTION_NODES.values()))
    return graph.compile()


def run_turn(graph, state: InterviewState, text: str):
    """체크포인터를 붙이기 전까지는 직전 상태에 새 입력 하나를 더해 실행한다."""
    inputs = {**state, "messages": [*state["messages"], ("user", text)]}
    path = []
    for event in graph.stream(inputs, stream_mode=["updates", "values"], version="v2"):
        if event["type"] == "updates":
            path.extend(event["data"])
        elif event["type"] == "values":
            state = event["data"]
    return state, path


def save_graph(graph):
    """컴파일 결과의 노드와 엣지를 그대로 그린다. 좌표만 1단계 배치에 맞춘다."""
    view = graph.get_graph()
    positions = {
        START: (840, 102), "발화 분류": (840, 246), "면접관 고르기": (380, 455),
        "기술 질문": (150, 675), "인성 질문": (380, 675), "압박 질문": (610, 675),
        "답변 채점": (840, 675), "결과 조회": (1070, 675),
        "잡담 응대": (1300, 675), "진행 안내": (1530, 675), END: (840, 858),
    }
    names = {START: "START", END: "END"}
    image = Image.new("RGB", (1680, 946), "#f6f9fd")
    draw = ImageDraw.Draw(image)
    navy, blue, gray = "#193655", "#2558bb", "#5b718c"

    def label(x, y, text, size, color=navy, anchor="mm"):
        font = ImageFont.truetype("malgunbd.ttf", size)
        draw.text((x, y), text, font=font, fill=color, anchor=anchor)

    label(50, 54, "면접 롤플레잉  /  1단계", 23, blue, "lm")
    label(50, 109, "발화 분류와 면접관 선택", 40, navy, "lm")
    label(1630, 58, "파란색 노드  ·  Jev 호출", 22, blue, "rm")
    label(1630, 100, "흰색 노드  ·  자리 표시", 22, gray, "rm")

    # 같은 목적지로 합쳐지는 선은 한 줄로 겹쳐 그린다.
    for edge in view.edges:
        x, y = positions[edge.source]
        tx, ty = positions[edge.target]
        color = blue if edge.conditional else gray
        level = 780 if edge.target == END else y + 92
        bottom = ty - 42
        draw.line([(x, y), (x, level), (tx, level), (tx, bottom)], fill=color, width=4)
        draw.polygon([(tx - 9, bottom - 16), (tx + 9, bottom - 16), (tx, bottom)], fill=color)

    for name in view.nodes:
        x, y = positions[name]
        if name in names:
            width, fill, border, ink = 85, navy, navy, "white"
        elif name in ("발화 분류", "면접관 고르기"):
            width, fill, border, ink = 151, blue, blue, "white"
        else:
            width, fill, border, ink = 102, "white", "#9ab1ca", navy
        draw.rounded_rectangle((x - width, y - 40, x + width, y + 40), 20, fill, border, 3)
        label(x, y - 2, names.get(name, name), 28, ink)

    label(400, 370, "최초 선택", 20, blue, "lm")
    label(400, 517, "저장된 면접관에 따라 분기", 19, blue, "lm")
    for name, condition in [("답변 채점", "질문에 답변"), ("결과 조회", "결과 요청"),
                            ("잡담 응대", "잡담"), ("진행 안내", "선택 불명확·진행 불가")]:
        x = positions[name][0]
        draw.rectangle((x - 110, 448, x + 110, 491), fill="#f6f9fd")
        label(x, 468, condition, 20, blue)
    image.save(OUTPUTS / "01_graph.png")
    return [
        {"from": names.get(e.source, e.source), "to": names.get(e.target, e.target),
         "conditional": e.conditional} for e in view.edges
    ]


def run_tests(graph):
    """그룹마다 새 상태로 시작하고 같은 그룹 안에서는 대화와 면접관을 이어 간다."""
    scenarios = {
        "기술 선택과 변경 방지": [
            ("기술 면접으로 시작해 줘", "기술 질문"),
            ("압박 면접으로 할래", "진행 안내"),
            ("회사 바꿔 줘", "진행 안내"),
        ],
        "인성 선택": [("인성 면접으로 할래", "인성 질문")],
        "다시 선택": [("면접 시작하자", "진행 안내"), ("인성", "인성 질문")],
        "선택 위임": [("아무거나 해 줘", "진행 안내")],
        "여러 유형": [("기술이랑 인성 중 고민돼", "진행 안내")],
        "부정 표현": [("압박 면접은 싫어요", "진행 안내")],
        "거부": [("압박 면접은 하지 마", "진행 안내")],
        "의미 질문": [("기술 면접이 뭐예요?", "진행 안내")],
        "선택 보류": [("압박 면접으로 할지 모르겠어", "진행 안내")],
        "직무 변경": [("기술 직무로 바꿔 줘", "진행 안내")],
        "첫 질문 전 답변": [("잘 모르겠습니다", "진행 안내")],
        "선택 전 회사 변경": [("회사 바꿔 줘", "진행 안내")],
        "연속 대화": [
            ("압박 면접으로 할래", "압박 질문"),
            ("오늘 날씨 어때", "잡담 응대"),
            ("결과 보여 줘", "결과 조회"),
            ("잘 모르겠습니다", "답변 채점"),
        ],
    }
    results = []
    for scenario, cases in scenarios.items():
        state = new_state("네이버", "AI 엔지니어")
        for text, target in cases:
            before = state
            state, path = run_turn(graph, before, text)
            expected = ["발화 분류"]
            interviewer = before["interviewer"]
            pending = before["current_question"]
            if target in QUESTION_NODES.values():
                expected.append("면접관 고르기")
                interviewer = target.split()[0]
                pending = f"[{interviewer} 질문] 답변을 기다립니다."
            elif target == "답변 채점":
                pending = None
            expected.append(target)
            checks = {
                "경로": path == expected,
                "면접관": state["interviewer"] == interviewer,
                "질문": state["current_question"] == pending,
                "회사와 직무": state["company"] == before["company"] and state["job"] == before["job"],
                "확률": (
                    len(state["intent_probs"]) == 4
                    and len(state["interviewer_probs"]) == (3 if "면접관 고르기" in expected else 0)
                ),
                "대화": len(state["messages"]) == len(before["messages"]) + 2,
            }
            if target == "진행 안내" and not interviewer:
                hint = "새 세션" if re.search(r"회사|직무", text) else "기술, 인성, 압박"
                checks["안내 문구"] = hint in state["messages"][-1].content
            record = {
                "scenario": scenario, "input": text, "expected_path": expected, "path": path,
                "state": {**state, "messages": [
                    {"role": msg.type, "content": msg.content} for msg in state["messages"]
                ]},
                "checks": checks, "passed": all(checks.values()),
            }
            results.append(record)
            print(f"\n[{'통과' if record['passed'] else '실패'}] {scenario} / {text}")
            print(f"발화 유형 {state['intent']} {state['intent_probs']}")
            print(f"면접관 {state['interviewer']} / 이번 선택 확률 {state['interviewer_probs']}")
            print(f"{state['company']} · {state['job']} / 대기 중인 질문 {state['current_question']}")
            print(" → ".join(path), "/", state["messages"][-1].content, flush=True)
    return results


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    app = build_graph(create_classifier())
    edges = save_graph(app)
    results = run_tests(app)
    passed = sum(row["passed"] for row in results)
    report = {"model": "jev", "passed": passed, "total": len(results), "edges": edges, "tests": results}
    (OUTPUTS / "01_test_results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\n{passed}/{len(results)} 통과 · {OUTPUTS}")
    if passed != len(results):
        raise SystemExit(1)
