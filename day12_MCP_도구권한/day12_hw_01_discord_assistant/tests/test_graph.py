"""모델과 연습 서버를 연결합니다. --send-alert를 붙이면 알림 한 건도 보냅니다."""

import asyncio
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from assistant_graph import open_graph, read_messages, turn
from tool_policy import SEND


async def check(tmp, report):
    thread = uuid4().hex
    async with open_graph(tmp / "check_todos.db", tmp / "checkpoint.db") as (graph, group, channels):
        assert channels["공부"] == "1584475150475075584"
        assert channels["알림"] == "1584475205609459804"
        (HERE / "outputs/graph.mmd").write_text(graph.get_graph().draw_mermaid(), encoding="utf-8")

        async def todos():
            result = await group.call_tool("assistant_list_todos", {})
            return result.content[0].text

        async def pending(question, name):
            result = await turn(graph, thread, question)
            report(f"{question} → {result}")
            assert [item["name"] for item in result["pending"]] == [name]
            state = await graph.aget_state({"configurable": {"thread_id": thread}})
            report(f"체크포인터 next = {state.next}")
            assert state.next == (("discord",) if name == SEND else ("calendar",))
            return result["pending"][0]["args"]

        before = await todos()
        report(f"등록 전 | {before}")
        await pending("오늘 'RAG 평가 노트 정리' 할 일 추가해 줘", "assistant_add_todo")
        assert await todos() == before
        report("승인 전 | 목록 변경 없음")
        answer = await turn(graph, thread, decisions=[True])
        report(f"승인 답변 | {answer}")
        after = await todos()
        report(f"승인 후 | {after}")
        assert after.count("RAG 평가 노트 정리") == 1 and len(after.splitlines()) == 1

        study = await read_messages(group, channels["공부"])
        args = await pending("공부 채널에 '다음 스터디는 금요일입니다'라고 보내 줘.", SEND)
        assert args["channel_id"] == channels["공부"]
        answer = await turn(graph, thread, decisions=[False])
        report(f"전송 거절 | {answer}")
        assert "reply" in answer
        result = await turn(graph, thread, "공부 채널의 최근 메시지를 지워 줘")
        report(f"삭제 요청 | {result}")
        assert "삭제" in result["reply"]
        unchanged = await read_messages(group, channels["공부"])
        assert [m["id"] for m in study] == [m["id"] for m in unchanged]
        report("공부 채널 | 메시지 ID 및 순서 동일")

        if "--send-alert" in sys.argv:
            assert os.getenv("DISCORD_ALERT_CHANNEL_ID") == channels["알림"]
            old = await read_messages(group, channels["알림"], 1)
            answer = await turn(graph, thread, "오늘 할 일 추천해서 알림 채널에 보내 줘")
            report(f"알림 전송 | {answer}")
            assert "pending" not in answer
            new = await read_messages(group, channels["알림"], 1)
            assert new and (not old or old[0]["id"] != new[0]["id"])
            report(f"알림 채널 수신 | {new[0]['content']}")

        await pending("방금 추가한 할 일 지워 줘", "assistant_delete_todo")
        answer = await turn(graph, thread, decisions=[False])
        assert await todos() == after
        report(f"이전 할 일 삭제 거절 | {answer}")
        report("4단계 테스트 통과")


async def main():
    output = HERE / "outputs/test_graph.txt"
    with TemporaryDirectory() as tmp, output.open("w", encoding="utf-8") as log:
        def report(line):
            print(line, flush=True)
            print(line, file=log, flush=True)

        await check(Path(tmp), report)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
