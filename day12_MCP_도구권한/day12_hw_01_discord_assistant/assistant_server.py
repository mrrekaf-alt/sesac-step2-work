"""할 일과 공휴일, 남은 날을 관리하는 1단계 FastMCP 서버."""

import os
import sqlite3
from contextlib import closing
from datetime import date as Date
from pathlib import Path

import requests
from dotenv import dotenv_values
from fastmcp import FastMCP

HERE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("ASSISTANT_TODO_DB", HERE / "todos.db"))
HOLIDAY_URL = "https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService/getRestDeInfo"
DATE_ERROR = "실제로 존재하는 날짜를 YYYY-MM-DD 형식으로 입력해 주세요."
mcp = FastMCP("assistant")


def _parse_date(text: str) -> Date | None:
    """존재하는 날짜이면서 YYYY-MM-DD 형식인 경우만 허용합니다."""
    try:
        day = Date.fromisoformat(text)
    except ValueError:
        return None
    return day if day.isoformat() == text else None


def _connect():
    # 각 도구가 실행되는 스레드에서 연결을 열고, SQL 문마다 자동으로 저장합니다.
    return closing(sqlite3.connect(DB_PATH, autocommit=True))


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False})
def add_todo(date: str, task: str) -> str:
    """date(YYYY-MM-DD)에 할 일 task를 등록하고 할 일 번호를 알려 줍니다."""
    if _parse_date(date) is None:
        return DATE_ERROR
    if not task.strip():
        return "할 일 내용을 입력해 주세요."
    with _connect() as db:
        cursor = db.execute("INSERT INTO todos (date, task) VALUES (?, ?)", (date, task))
        return f"{cursor.lastrowid}번 할 일을 {date}에 등록했습니다. {task}"


@mcp.tool(annotations={"readOnlyHint": True})
def list_todos(date: str = "") -> str:
    """date(YYYY-MM-DD)를 주면 그날의 할 일을, 비우면 전체를 날짜와 번호순으로 보여 줍니다."""
    if date and _parse_date(date) is None:
        return DATE_ERROR
    with _connect() as db:
        if date:
            rows = db.execute("SELECT id, date, task FROM todos WHERE date = ? ORDER BY id", (date,)).fetchall()
        else:
            rows = db.execute("SELECT id, date, task FROM todos ORDER BY date, id").fetchall()
    if not rows:
        return "등록된 할 일이 없습니다."
    return "\n".join(f"{todo_id}번 {day} {task}" for todo_id, day, task in rows)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def update_todo(todo_id: int, date: str = "", task: str = "") -> str:
    """번호로 할 일의 날짜(YYYY-MM-DD)나 내용을 바꿉니다. 비운 항목은 유지합니다."""
    if date and _parse_date(date) is None:
        return DATE_ERROR
    if not date and not task:
        return "바꿀 날짜나 할 일 내용을 입력해 주세요."
    if task and not task.strip():
        return "할 일 내용을 입력해 주세요."
    with _connect() as db:
        # 한 번의 UPDATE로 입력하지 않은 항목은 유지하고 수정 결과를 받습니다.
        row = db.execute(
            """UPDATE todos SET date = COALESCE(?, date), task = COALESCE(?, task)
               WHERE id = ? RETURNING date, task""",
            (date or None, task or None, todo_id),
        ).fetchone()
    if row is None:
        return f"{todo_id}번 할 일이 없습니다."
    new_date, new_task = row
    return f"{todo_id}번 할 일을 수정했습니다. {new_date} {new_task}"


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
def delete_todo(todo_id: int) -> str:
    """todo_id에 해당하는 할 일 하나를 삭제합니다."""
    with _connect() as db:
        deleted = db.execute("DELETE FROM todos WHERE id = ?", (todo_id,)).rowcount
    if not deleted:
        return f"{todo_id}번 할 일이 없습니다."
    return f"{todo_id}번 할 일을 지웠습니다."


@mcp.tool(annotations={"readOnlyHint": True})
def find_public_holidays(year: int, month: int) -> str:
    """지정한 연도와 월의 대한민국 공휴일 날짜와 이름을 특일 정보 API에서 조회합니다."""
    if not 1 <= month <= 12:
        return "월은 1 이상 12 이하 정수입니다."
    key = os.getenv("DATA_GO_KR_KEY") or dotenv_values(HERE.parents[2] / ".env").get("DATA_GO_KR_KEY")
    if not key:
        return "공휴일 조회에 필요한 DATA_GO_KR_KEY가 없습니다."
    params = {
        "ServiceKey": key,
        "solYear": year,
        "solMonth": f"{month:02d}",
        "_type": "json",
        "numOfRows": 50,
    }
    try:
        response = requests.get(HOLIDAY_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()["response"]
        if data["header"]["resultCode"] != "00":
            return "특일 정보 API가 오류를 반환했습니다."
        items = data["body"]["items"]
        holidays = items["item"] if items else []
        if not holidays:
            return f"{year}년 {month}월에는 공휴일이 없습니다."
        if isinstance(holidays, dict):
            holidays = [holidays]
        return "\n".join(f"{Date.fromisoformat(str(item['locdate']))} {item['dateName']}" for item in holidays)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        # 요청 주소에 인증키가 포함되므로 예외 원문을 출력하지 않습니다.
        return "공휴일을 조회하지 못했습니다. 특일 정보 API 연결과 인증키를 확인해 주세요."


@mcp.tool(annotations={"readOnlyHint": True})
def days_until(target_date: str) -> str:
    """오늘부터 target_date(YYYY-MM-DD)까지 남은 날을 계산합니다."""
    day = _parse_date(target_date)
    if day is None:
        return DATE_ERROR
    left = (day - Date.today()).days
    if left < 0:
        return f"{target_date} 날짜는 이미 지났습니다."
    return f"오늘부터 {target_date}까지 {left}일 남았습니다."


if __name__ == "__main__":
    with _connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY, date TEXT, task TEXT)")
    mcp.run(transport="stdio", show_banner=False)
