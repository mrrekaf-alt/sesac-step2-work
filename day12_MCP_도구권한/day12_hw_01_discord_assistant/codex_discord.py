"""Codex에서 실행할 PaSympa stdio 서버. 토큰을 명령 인자로 전달하지 않는다."""
import os
import subprocess
from mcp_clients import HERE, load_config, prepare_env

if __name__ == "__main__":
    prepare_env()
    settings = load_config()["mcpServers"]["discord"]
    env = {key: value for key, value in os.environ.items()
           if key.upper() in {"SYSTEMROOT", "PATH", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                              "TEMP", "TMP", "COMSPEC", "PATHEXT", "WINDIR"}}
    env.update(settings["env"])
    raise SystemExit(subprocess.call([settings["command"], *settings["args"]], cwd=HERE, env=env))
