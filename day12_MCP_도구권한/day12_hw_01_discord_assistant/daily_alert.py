"""매일 아침 모델 없이 연습 서버에만 알림을 보낸다."""
import asyncio
import argparse
from datetime import date
from fastmcp import ClientGroup
from mcp_clients import prepare_env, load_config, HERE

ALERT = "1584475205609459804"


async def run(send=False):
    prepare_env()
    config = load_config()
    config["mcpServers"].pop("media")
    guild = config["mcpServers"]["discord"]["env"]["DISCORD_ALLOWED_GUILDS"]
    if guild != "1584474997341167666":
        raise ValueError("연습 서버를 확인하세요.")
    async with ClientGroup.from_config(config) as group:
        listing = await group.call_tool("discord_discord_list_channels", {"guild_id": guild})
        if not any(c["id"] == ALERT and c["name"] == "알림" for items in listing.structured_content.values() for c in items):
            raise ValueError("알림 채널을 확인하세요.")
        today = date.today()
        tasks = await group.call_tool("assistant_list_todos", {"date": str(today)})
        holidays = await group.call_tool("assistant_find_public_holidays", {"year": today.year, "month": today.month})
        body = f"📅 {today} 오늘 할 일\n{tasks.content[0].text}\n\n이번 달 공휴일\n{holidays.content[0].text}"
        if not send:
            print(body)
            return
        body = body.replace("@", "＠")[:1900]
        await group.call_tool("discord_discord_send_message", {"channel_id": ALERT, "content": body})
        recent = await group.call_tool("discord_discord_read_messages", {"channel_id": ALERT, "limit": 3})
        if not any(m["content"] == body for m in recent.structured_content["messages"]):
            raise RuntimeError("수신 확인 실패")
        print("Daily alert verified")
        (HERE / "outputs/test_daily.txt").write_text(f"{today} 연습 서버 #알림 수신 내용 일치\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--send", action="store_true")
    asyncio.run(run(parser.parse_args().send))
