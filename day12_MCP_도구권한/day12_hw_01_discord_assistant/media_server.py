"""11일차 YouTube 검색과 12일차 실습 06의 Codex 이미지 도구를 제공한다."""

import json
from html import unescape

import requests
from dotenv import dotenv_values
import os
import re
import shutil
import signal
import subprocess
from pathlib import Path

from fastmcp import FastMCP

# 저장 위치와 Codex 실행 설정
HERE = Path(__file__).resolve().parent  # 이 실습 폴더
OUTPUTS = HERE / "outputs"  # 만든 이미지를 저장하는 폴더
CODEX_MODEL = "gpt-6-luna"  # 이미지 생성 도구를 부를 Codex 모델(GPT-6 Luna)
CODEX_TIMEOUT = 180  # codex exec 한 번의 최대 실행 시간(초)
NAME_RULE = re.compile(r"[A-Za-z0-9_-]{1,40}")  # 파일 이름에 쓸 수 있는 글자: 영문, 숫자, -, _ 로 1~40자
CODEX_REQUEST = """이미지 생성 도구로 이미지를 한 장만 만듭니다.
파일을 만들거나 고치지 말고, 셸 명령도 실행하지 않습니다.
그림 설명: {prompt}"""  # codex exec 에 보내는 요청. {prompt} 자리에 그림 설명이 들어갑니다

mcp = FastMCP("media")  # 서버 이름입니다. 연결하면 클라이언트가 이 이름을 받습니다


def save_path(filename):
    """파일 이름을 검사해 outputs/ 안의 저장 경로를 돌려줍니다. 쓸 수 없는 이름이면 None 을 돌려줍니다."""
    name = filename.strip().removesuffix(".png")  # 모델이 .png 를 붙여 보내도 받습니다
    if not NAME_RULE.fullmatch(name):  # / 나 .. 가 들어간 이름은 outputs/ 밖을 가리킬 수 있으므로 받지 않습니다
        return None
    path = OUTPUTS / f"{name}.png"
    number = 2
    while path.exists():  # 같은 이름의 파일이 있으면 덮어쓰지 않고 -2, -3 을 붙입니다
        path = OUTPUTS / f"{name}-{number}.png"
        number += 1
    return path


def stop_codex(process):
    """시간 안에 끝나지 않은 codex 와, codex 가 띄운 하위 프로그램까지 모두 끝냅니다."""
    if os.name == "nt":  # Windows: 프로세스 묶음(/T)을 강제로(/F) 끝냅니다
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:  # Mac, Linux: 새 세션으로 띄운 프로세스 묶음 전체에 종료 신호를 보냅니다
        os.killpg(process.pid, signal.SIGKILL)
    process.communicate()  # 남은 출력을 비우고 프로세스가 끝나기를 기다립니다


def read_events(stdout):
    """codex exec --json 의 출력에서 스레드 ID 와 Codex 의 마지막 답을 꺼냅니다."""
    thread_id, last_answer = None, ""
    for line in stdout.splitlines():
        if not line.startswith("{"):  # JSON 이벤트가 아닌 안내 줄은 건너뜁니다
            continue
        event = json.loads(line)
        if event.get("type") == "thread.started":
            thread_id = event["thread_id"]
        item = event.get("item", {})
        if event.get("type") == "item.completed" and item.get("type") == "agent_message":
            last_answer = item.get("text", "")
    return thread_id, last_answer


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True})  # 파일을 새로 쓰지만 덮어쓰지 않고, 바깥 서비스(Codex)를 씁니다
def generate_image(prompt: str, filename: str) -> str:
    """그림 설명(prompt)으로 Codex 가 이미지를 한 장 만들어 outputs 폴더에 PNG 로 저장하고, 저장한 경로를 돌려줍니다. filename 은 확장자 없이 영문, 숫자, -, _ 로 짓습니다. 한 장에 30초에서 몇 분이 걸립니다."""
    # 파일 이름 검사: 쓸 수 없는 이름이면 Codex 를 부르기 전에 안내 문장을 돌려줍니다
    target = save_path(filename)
    if target is None:
        return f"[오류] 파일 이름 {filename!r} 는 쓸 수 없습니다. 확장자 없이 영문, 숫자, -, _ 로 40자 안에서 짓습니다(예: portfolio-cover)."
    # codex 명령 찾기
    codex = shutil.which("codex")  # Windows 에서는 codex.cmd 처럼 확장자가 붙은 실제 경로를 찾습니다
    if codex is None:
        return "[오류] codex 명령을 찾지 못했습니다. 터미널에서 npm install -g @openai/codex 로 Codex CLI 를 설치하고 터미널을 다시 엽니다."
    # codex exec 명령 만들기: 대화 없이 한 번 실행하고 끝나는 옵션들
    OUTPUTS.mkdir(exist_ok=True)
    command = [codex, "exec",
               "--skip-git-repo-check",  # 실습 폴더가 Git 저장소가 아니어도 실행합니다
               "--ignore-user-config",  # 내 config.toml(연결한 MCP 서버 등)을 읽지 않습니다. 로그인 정보는 그대로 씁니다
               "-m", CODEX_MODEL,  # 이미지 생성 도구를 부를 Codex 모델
               "-s", "read-only",  # Codex 는 파일을 쓰지 않습니다. 이미지 복사는 이 서버가 합니다
               "-C", str(OUTPUTS),  # Codex 의 작업 폴더
               "--json",  # 진행 이벤트를 한 줄에 하나씩 JSON 으로 출력합니다
               "-"]  # 요청은 표준 입력으로 보냅니다
    # codex exec 실행: 요청을 표준 입력으로 보내고, 시간이 넘으면 멈춥니다
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding="utf-8", errors="replace",
                               start_new_session=(os.name != "nt"))  # Mac, Linux 에서 시간 초과 때 하위 프로그램까지 함께 끝내려고 새 세션으로 띄웁니다
    try:
        stdout, stderr = process.communicate(CODEX_REQUEST.format(prompt=prompt),  # codex 의 표준 입력으로 보낼 요청(그림 설명을 넣은 CODEX_REQUEST)
                                             timeout=CODEX_TIMEOUT)  # 이 시간(초) 안에 끝나지 않으면 TimeoutExpired 로 멈춥니다
    except subprocess.TimeoutExpired:
        stop_codex(process)
        return f"[오류] Codex 가 {CODEX_TIMEOUT}초 안에 이미지를 만들지 못해 멈췄습니다. 잠시 뒤 다시 하거나 그림 설명을 짧게 줄입니다."
    # 결과 읽기: 실패했으면 종료 코드와 오류 끝부분을 안내합니다
    thread_id, _ = read_events(stdout)
    if process.returncode != 0 or thread_id is None:
        return f"[오류] Codex 실행 실패({process.returncode}). 로그인을 확인해 주세요."
    # 이미지 찾아 복사: Codex 가 저장한 원본을 outputs/ 로 복사하고 저장 경로를 돌려줍니다
    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))  # Codex 설정 폴더
    # 이 스레드 폴더의 PNG 를 만든 시각 차례로 정렬합니다
    images = sorted((codex_home / "generated_images" / thread_id).glob("*.png"), key=lambda path: path.stat().st_mtime)
    if not images:  # 이미지 없이 끝났으면 Codex 의 마지막 답에 까닭이 있습니다
        return "[오류] 생성된 이미지가 없습니다."
    OUTPUTS.mkdir(exist_ok=True)
    shutil.copyfile(images[-1], target)  # 가장 나중에 만든 이미지를 outputs/ 로 복사합니다
    return target.name


@mcp.tool(annotations={"readOnlyHint": True})
def search_videos(query: str, count: int = 3) -> str:
    """YouTube에서 주제와 관련된 영상 1~5개의 제목, 채널명, 게시일, 링크를 조회한다."""
    if not query.strip() or not 1 <= count <= 5:
        return "[오류] 검색어와 1~5 사이의 개수를 입력하세요."
    key = os.getenv("YOUTUBE_API_KEY") or dotenv_values(HERE.parents[2] / ".env").get("YOUTUBE_API_KEY")
    if not key:
        return "[오류] YouTube 키를 확인해 주세요."
    params = dict(part="snippet", q=query, type="video", maxResults=count, regionCode="KR",
                  relevanceLanguage="ko", key=key)
    try:
        res = requests.get("https://www.googleapis.com/youtube/v3/search", params=params, timeout=12)
        res.raise_for_status()
        lines = []
        for item in res.json()["items"]:
            info = item["snippet"]
            title = unescape(info["title"]).replace("@", "＠")
            channel = info["channelTitle"].replace("@", "＠")
            lines.append(f"{title} · {channel} ({info['publishedAt'][:10]})\nhttps://www.youtube.com/watch?v={item['id']['videoId']}")
        return "\n\n".join(lines) or "[오류] 검색 결과가 없습니다."
    except (requests.RequestException, KeyError, ValueError, TypeError):
        return "[오류] YouTube 연결, 키 또는 할당량을 확인해 주세요."


if __name__ == "__main__":
    mcp.run()  # stdio 로 실행합니다(표준 입력으로 요청을 받고 표준 출력으로 답합니다)
