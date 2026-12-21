"""모델과 실제 전송 없이 2단계 도구 목록과 승인 미들웨어를 검증합니다."""

import sys
from pathlib import Path
from types import SimpleNamespace

from langchain_core.messages import AIMessage
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.graph import START, END, MessagesState, StateGraph
from langgraph.runtime import Runtime

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from tool_policy import ALLOWED, CHANGES, SEARCH, IMAGE, SEND, allowed_tools, approval, interrupt_on


def pauses(gate, name, args):
    def review(state: MessagesState, runtime: Runtime):
        return gate.after_model(state, runtime) or {}

    builder = StateGraph(MessagesState)
    builder.add_node("review", review)
    builder.add_edge(START, "review")
    builder.add_edge("review", END)
    msg = AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "check"}])
    result = builder.compile().invoke({"messages": [msg]})
    return bool(result.get("__interrupt__"))


def main():
    source = (HERE / "outputs/test_mcp_clients.txt").read_text(encoding="utf-8").splitlines()
    tools = [SimpleNamespace(name=line.split()[0]) for line in source if "readOnlyHint=" in line]
    assert len(tools) == 33
    tools.extend([SimpleNamespace(name=SEARCH), SimpleNamespace(name=IMAGE)])
    names = {t.name for t in allowed_tools(tools + [SimpleNamespace(name="discord_unknown")])}
    assert names == ALLOWED and len(names) == 12
    assert not any(n.startswith("discord_") and "delete" in n for n in names)
    lines = [f"35개 중 {len(names)}개 허용, {len(tools) - len(names)}개 제외", *sorted(names)]
    alert = next(row.split()[1] for row in source if row.startswith("알림 "))
    study = next(row.split()[1] for row in source if row.startswith("공부 "))
    lines += ["", "승인 규칙 대상", *interrupt_on(alert)]
    for label, name, args, configured, expected in [
        ("알림 채널", SEND, {"channel_id": alert}, alert, False),
        ("공부 채널", SEND, {"channel_id": study}, alert, True),
        ("알림 ID 미설정", SEND, {"channel_id": alert}, "", True),
        ("채널 인자 누락", SEND, {}, alert, True),
        ("할 일 조회", "assistant_list_todos", {}, alert, False),
        ("영상 검색", SEARCH, {}, alert, False),
        ("이미지 생성", IMAGE, {}, alert, True),
        *((name, name, {}, alert, True) for name in sorted(CHANGES)),
    ]:
        actual = pauses(approval(configured), name, args)
        assert actual == expected, label
        lines.append(f"{label} → {'승인 대기' if actual else '바로 실행'}")
    wrong_gate = HumanInTheLoopMiddleware(interrupt_on={"add_todo": True})
    assert not pauses(wrong_gate, "assistant_add_todo", {})
    lines.append("접두사 누락 실험 | add_todo 규칙은 assistant_add_todo 호출을 멈추지 못함")
    lines.append("삭제·관리·미등록 도구 제외 확인. 실제 도구 호출 없이 검사 완료.")
    report = "\n".join(lines)
    print(report)
    (HERE / "outputs/test_advanced_policy.txt").write_text(report + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
