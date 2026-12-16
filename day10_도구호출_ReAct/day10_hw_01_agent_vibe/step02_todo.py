"""기본 실행은 할 일 조회만 합니다. --add-samples를 붙이면 예시 두 건을 등록하고 시험합니다."""

import argparse
import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from langchain_core.tools import tool

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "todos.db"
DATE_FORMAT_ERROR = "날짜를 YYYY-MM-DD 형식으로 입력해 주세요."


def init_db(db: sqlite3.Connection) -> None:
    db.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY,
            content TEXT NOT NULL,
            todo_date TEXT NOT NULL
        )
    """)


def date_error(value: str) -> str | None:
    """형식이 맞아도 2월 30일처럼 존재하지 않는 날짜일 수 있습니다."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return DATE_FORMAT_ERROR
    try:
        date.fromisoformat(value)
    except ValueError:
        return "올바른 날짜를 입력해 주세요."
    return None


@tool
def add_todo(content: str, todo_date: str) -> str:
    """사용자가 등록을 요청한 할 일 내용(content)을 지정한 날짜(todo_date, YYYY-MM-DD)에 저장합니다."""
    content = content.strip()
    if not content:
        return "할 일 내용을 입력해 주세요."
    error = date_error(todo_date)
    if error:
        return error

    try:
        with closing(sqlite3.connect(DB_PATH)) as db:
            init_db(db)
            db.execute("INSERT INTO todos (content, todo_date) VALUES (?, ?)", (content, todo_date))
            db.commit()
    except sqlite3.Error:
        return "할 일을 저장하지 못했습니다."
    return f"{todo_date}에 '{content}' 할 일을 등록했습니다."


@tool
def list_todos(todo_date: str | None = None) -> str:
    """저장된 할 일을 조회합니다. todo_date(YYYY-MM-DD)를 주면 그날만, 생략하면 전체를 날짜순으로 보여 줍니다."""
    sql = "SELECT id, todo_date, content FROM todos"
    params = ()
    if todo_date is not None:
        error = date_error(todo_date)
        if error:
            return error
        sql += " WHERE todo_date = ?"
        params = (todo_date,)

    try:
        with closing(sqlite3.connect(DB_PATH)) as db:
            init_db(db)
            rows = db.execute(sql + " ORDER BY todo_date, id", params).fetchall()
    except sqlite3.Error:
        return "할 일을 조회하지 못했습니다."

    if not rows:
        if todo_date is not None:
            return f"{todo_date}에 등록된 할 일이 없습니다."
        return "등록된 할 일이 없습니다."
    return "\n".join(f"[{todo_id}] {day} {content}" for todo_id, day, content in rows)


add_todo.handle_validation_error = "할 일 내용과 날짜(YYYY-MM-DD)를 입력해 주세요."
list_todos.handle_validation_error = DATE_FORMAT_ERROR


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--add-samples", action="store_true", help="실행할 때마다 예시 두 건을 추가합니다.")
    if not parser.parse_args().add_samples:
        print(list_todos.invoke({}))
        return

    results = []

    def check(case, todo_tool, **args):
        result = todo_tool.invoke(args)
        results.append({"case": case, "tool": todo_tool.name, "args": args, "result": result})
        print(f"[{len(results)}] {case}\n{result}")

    check("첫 번째 등록", add_todo, content="자기소개서 수정", todo_date="2026-12-26")
    check("두 번째 등록", add_todo, content="면접 준비 영상 보기", todo_date="2026-12-25")
    check("없는 날짜", add_todo, content="이력서 점검", todo_date="2026-02-30")
    check("잘못된 날짜 형식", add_todo, content="이력서 점검", todo_date="2026/12/25")
    check("빈 내용", add_todo, content="   ", todo_date="2026-12-25")
    check("전체 조회", list_todos)
    check("특정 날짜 조회", list_todos, todo_date="2026-12-25")
    check("할 일이 없는 날짜", list_todos, todo_date="2026-12-27")
    check("잘못된 날짜 조회", list_todos, todo_date="2026-13-01")

    output = HERE / "outputs" / "02_todo_check.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps({"tests": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
