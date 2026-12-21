"""프로젝트 설정에 적힌 명령과 도구 이름을 실제 Discord 서버로 검증한다."""
import asyncio
import sys
import tomllib
from pathlib import Path
from fastmcp import Client

HERE = Path(__file__).resolve().parents[1]

async def main():
    raw = (HERE/"codex_mcp.toml").read_text(encoding="utf8")
    assert "DISCORD_TOKEN" not in raw
    conf = tomllib.loads(raw)["mcp_servers"]["sesac_discord"]
    assert conf["tools"] == {"discord_send_message": {"approval_mode": "prompt"}}
    config = {"command":conf["command"],"args":conf["args"],"cwd":str(HERE)}
    async with Client({"mcpServers":{"sesac_discord":config}}) as client:
        names = {t.name for t in await client.list_tools()}
        assert set(conf["enabled_tools"]) <= names
        result = await client.call_tool("discord_list_channels", {"guild_id":"1584474997341167666"})
        assert "1584475205609459804" in str(result)
    text = "stdio connected, channel lookup OK\n" + "\n".join(conf["enabled_tools"]) + "\ndiscord_send_message approval_mode=prompt (configuration checked)\n"
    print(text)
    (HERE/"outputs/test_codex.txt").write_text(text,encoding="utf8")

if __name__ == "__main__":
    asyncio.run(main())
