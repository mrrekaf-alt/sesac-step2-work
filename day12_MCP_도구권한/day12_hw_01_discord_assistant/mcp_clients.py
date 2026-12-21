"""서버 설정과 비밀값을 분리합니다. 설정 파일에 인증 정보를 쓰지 않습니다."""

import json
import os
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent


def prepare_env():
    values = dotenv_values(HERE.parents[2] / ".env")
    for name in ("DISCORD_TOKEN", "DISCORD_ALERT_CHANNEL_ID", "TIMELY_API_KEY", "UPSTAGE_API_KEY"):
        if values.get(name):
            os.environ.setdefault(name, values[name])


def load_config(db_path: Path | None = None) -> dict:
    """실행할 때만 서버별 환경변수를 추가하고 설정 파일은 변경하지 않습니다."""
    config = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))
    servers = config["mcpServers"]
    for server in servers.values():
        server["cwd"] = str(HERE)
        server["keep_alive"] = False
    if db_path is not None:
        servers["assistant"]["env"] = {"ASSISTANT_TODO_DB": str(db_path)}

    discord_env = servers["discord"]["env"]
    if "DISCORD_TOKEN" in discord_env:
        raise ValueError("mcp.json에서 DISCORD_TOKEN 항목을 제거해 주세요.")
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("저장소 최상위 .env의 DISCORD_TOKEN 설정을 확인해 주세요.")
    discord_env["DISCORD_TOKEN"] = token
    return config
