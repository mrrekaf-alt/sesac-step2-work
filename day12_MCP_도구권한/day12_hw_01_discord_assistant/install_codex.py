"""Codex 사용자 설정에 이 연습 서버 하나만 추가한다. 기존 항목은 덮어쓰지 않는다."""
import json
import os
import shutil
import tomllib
from pathlib import Path

here = Path(__file__).resolve().parent
target = Path(os.getenv("CODEX_HOME", Path.home() / ".codex")) / "config.toml"
template = (here / "codex_mcp.toml").read_text(encoding="utf8")
uv = shutil.which("uv")
if not uv:
    raise RuntimeError("uv 실행 경로 확인 필요")
block = template.replace('command = "uv"', 'command = ' + json.dumps(uv) + '\ncwd = ' + json.dumps(str(here),ensure_ascii=False))
current = target.read_text(encoding="utf-8-sig") if target.exists() else ""
if "sesac_discord" in tomllib.loads(current).get("mcp_servers", {}):
    raise SystemExit("sesac_discord already registered")
tomllib.loads(current + "\n" + block)
target.parent.mkdir(exist_ok=True)
with target.open("a", encoding="utf8") as f:
    f.write("\n" + block)
print("sesac_discord registered")
