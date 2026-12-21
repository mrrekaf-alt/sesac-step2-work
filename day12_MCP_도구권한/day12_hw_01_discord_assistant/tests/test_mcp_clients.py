"""과제 폴더에서 uv run python tests/test_mcp_clients.py 로 실행합니다."""

import asyncio
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import dotenv_values
from fastmcp import ClientGroup

HERE = Path(__file__).resolve().parents[1]
OUTPUT = HERE / "outputs" / "test_mcp_clients.txt"
LIST_CHANNELS = "discord_discord_list_channels"
READ_MESSAGES = "discord_discord_read_messages"


def load_config(db_path: Path) -> dict:
    """실행할 때만 서버별 환경변수를 추가하고 설정 파일은 변경하지 않습니다."""
    config = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))
    servers = config["mcpServers"]
    for server in servers.values():
        server["cwd"] = str(HERE)
        server["keep_alive"] = False
    servers["assistant"]["env"] = {"ASSISTANT_TODO_DB": str(db_path)}

    discord_env = servers["discord"]["env"]
    if "DISCORD_TOKEN" in discord_env:
        raise ValueError("mcp.json에서 DISCORD_TOKEN 항목을 제거해 주세요.")
    token = os.getenv("DISCORD_TOKEN") or dotenv_values(HERE.parents[2] / ".env").get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("저장소 최상위 .env의 DISCORD_TOKEN 설정을 확인해 주세요.")
    discord_env["DISCORD_TOKEN"] = token
    return config


async def check_clients(db_path: Path, report):
    config = load_config(db_path)
    guild_id = config["mcpServers"]["discord"]["env"]["DISCORD_ALLOWED_GUILDS"]
    async with ClientGroup.from_config(config) as group:
        tools = await group.list_tools()
        names = {tool.name for tool in tools}
        assistant = sum(name.startswith("assistant_") for name in names)
        discord = sum(name.startswith("discord_discord_") for name in names)
        report(f"[도구 목록] assistant {assistant}개, discord {discord}개, 전체 {len(tools)}개")
        for tool in sorted(tools, key=lambda t: t.name):
            hints = tool.annotations
            read = hints.read_only_hint if hints else None
            destructive = hints.destructive_hint if hints else None
            report(f"{tool.name} readOnlyHint={read} destructiveHint={destructive}")

        assert (assistant, discord, len(tools)) == (6, 27, 33), "도구 수와 접두사를 확인해 주세요."
        assert db_path.is_file(), "비서 서버의 임시 DB가 생성되지 않았습니다."
        assert {LIST_CHANNELS, READ_MESSAGES, "discord_discord_send_message",
                "discord_discord_add_reaction"} <= names

        # 도구 목록에는 쓰기 도구도 있지만, 실제로 호출하는 것은 아래 두 조회 도구뿐입니다.
        result = await group.call_tool(LIST_CHANNELS, {"guild_id": guild_id})
        report("\n[텍스트 채널]")
        channels = {}
        for category in result.structured_content.values():
            for channel in category:
                if channel["type"] == "GuildText":
                    name, channel_id = channel["name"], channel["id"]
                    report(f"{name} {channel_id}")
                    channels[name] = channel_id
        assert {"공부", "알림"} <= channels.keys(), "공부·알림 텍스트 채널을 확인해 주세요."

        result = await group.call_tool(READ_MESSAGES, {"channel_id": channels["공부"], "limit": 10})
        assert result.structured_content["guild_id"] == guild_id
        messages = result.structured_content["messages"]
        report(f"\n[공부 채널 최근 메시지 {len(messages)}개]")
        assert len(messages) == 10, "공부 채널의 메시지 수와 메시지 기록 보기 권한을 확인해 주세요."
        for i, message in enumerate(messages, 1):
            content = message["content"]
            assert content.strip(), "메시지 본문이 비어 있습니다. Message Content Intent를 확인해 주세요."
            report(f"{i}. {content}")


async def main():
    lines = []

    def report(line):
        print(line, flush=True)
        lines.append(line)

    with TemporaryDirectory() as temp:
        await check_clients(Path(temp) / "check_todos.db", report)
    report("\n2단계 테스트 통과. 서버 연결을 종료하고 임시 DB를 정리했습니다.")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
