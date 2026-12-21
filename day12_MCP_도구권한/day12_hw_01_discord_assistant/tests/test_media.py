"""임시 체크포인트에 이미지 요청을 저장하고 명시적 --generate일 때만 생성한다."""
import asyncio
import sys
from pathlib import Path

from fastmcp import Client
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import MessagesState, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from tool_policy import IMAGE, review

async def main():
    args = {"filename": "study-banner", "prompt": "가로 16:9 한국어 스터디 공지 배너. 남색 배경에 민트와 금빛으로 입체적으로 겹쳐진 문서 카드와 돋보기. 왼쪽에 크고 선명하게 ‘RAG 평가 스터디’, 그 아래 ‘금요일 저녁 7시’ 두 줄만 배치."}

    def gate(state: MessagesState, runtime: Runtime):
        return {"messages": [("assistant", "yes" if review(IMAGE, args, "", runtime) else "no")]}

    builder = StateGraph(MessagesState)
    builder.add_node("gate", gate)
    builder.set_entry_point("gate")
    builder.set_finish_point("gate")
    graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "image-test"}}
    for action in ["reject", "approve"]:
        start = graph.invoke({"messages": []}, config)
        assert start["__interrupt__"][0].value["action_requests"][0]["name"] == IMAGE
        result = graph.invoke(Command(resume={"decisions": [{"type": action}]}), config)
        print(action, result["messages"][-1].content, flush=True)
        assert (result["messages"][-1].content == "yes") == (action == "approve")
    async with Client(str(HERE / "media_server.py"), timeout=240) as client:
        assert (await client.call_tool("generate_image", dict(args, filename="../escape"))).content[0].text.startswith("[오류]")
        if "--generate" in sys.argv:
            filename = (await client.call_tool("generate_image", args)).content[0].text
            print(filename, flush=True)
            assert filename.startswith("study-banner") and (HERE / "outputs" / filename).read_bytes().startswith(b"\x89PNG")
            (HERE / "outputs/test_media.txt").write_text(f"경로 이탈 차단, 거절과 승인 확인, PNG 생성 성공 {filename}\n", encoding="utf-8")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
