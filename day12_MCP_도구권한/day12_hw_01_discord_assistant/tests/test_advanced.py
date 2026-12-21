"""연습 채널에서만 실행한다. --post를 줄 때만 전송을 승인한다."""
import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from assistant_graph import open_graph, turn, read_messages, attachment
from tool_policy import IMAGE, SEND, ALLOWED, SEARCH

async def run(tmp):
    post = "--post" in sys.argv
    async with open_graph(tmp/"todos.db", tmp/"test.db") as (g, group, channels):
        assert channels["공부"] == "1584475150475075584"
        tools = await group.list_tools()
        assert ALLOWED <= {t.name for t in tools}
        assert len(tools) == 35
        (HERE/"outputs/advanced.mmd").write_text(g.get_graph().draw_mermaid(),encoding="utf8")
        print("35 tools OK", flush=True)
        assert len(attachment("study-banner.png")["data"]) <= 1398100
        result = await turn(g, "media", "스터디 공지 배너 이미지를 만들어 줘")
        assert result["pending"][0]["name"] == IMAGE
        denied = await turn(g, "media", decisions=[False])
        assert "거절" in denied["reply"]
        print("image rejection OK",flush=True)
        config = {"configurable":{"thread_id":"media"}}
        await g.aupdate_state(config, {"banner":"study-banner.png"}, as_node="publish")
        for key,question in [("video","RAG 평가 영상 3개 찾아서 공부 채널에 올려 줘"),("banner","방금 만든 이미지를 공부 채널에 첨부해 줘")]:
            if "--only" in sys.argv and key != sys.argv[-1]:
                continue
            result = await turn(g,"media",question)
            if "pending" not in result:
                print(result["reply"][:110],flush=True)
            action = result["pending"][0]
            assert action["name"] == SEND and action["args"]["channel_id"] == channels["공부"]
            content = action["args"]["content"]
            if key == "video":
                assert content.count("youtube.com/watch?v=") == 3
            else:
                assert action["args"]["attachments"][0]["filename"] == "study-banner.jpg"
            print(key,"paused",flush=True)
            result = await turn(g,"media",decisions=[post])
            if not post:
                assert "거절" in result["reply"]
                continue
            messages = await read_messages(group,channels["공부"],3)
            row = next(m for m in messages if m["content"] == content)
            if key == "banner":
                info = await group.call_tool("discord_discord_get_message_attachments", {"channel_id":channels["공부"],"message_id":row["id"]})
                assert "study-banner.jpg" in str(info)
            print(key,"delivered",flush=True)
            (HERE/f"outputs/test_{key}.txt").write_text(f"35개 중 12개 허용. 이미지 생성 거절 확인. 전송 승인 후 #공부 수신 확인\n{content}\n" + ("study-banner.jpg 첨부 확인\n" if key=="banner" else ""),encoding="utf8")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    with TemporaryDirectory() as tmp:
        asyncio.run(run(Path(tmp)))
