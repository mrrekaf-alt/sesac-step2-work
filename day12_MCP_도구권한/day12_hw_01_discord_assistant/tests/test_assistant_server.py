"""과제 폴더에서 uv run python tests/test_assistant_server.py 로 실행합니다."""

import asyncio
import sys
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

HERE = Path(__file__).resolve().parents[1]
OUTPUT = HERE / "outputs" / "test_assistant_server.txt"
READ_ONLY = {
    "add_todo": False,
    "list_todos": True,
    "update_todo": False,
    "delete_todo": False,
    "find_public_holidays": True,
    "days_until": True,
}


async def check_server(db_path: Path, report):
    transport = PythonStdioTransport(
        HERE / "assistant_server.py",
        env={"ASSISTANT_TODO_DB": str(db_path)},
        keep_alive=False,
    )
    async with Client(transport) as client:
        tools = await client.list_tools()
        report("[도구 목록]")
        hints = {tool.name: tool.annotations.read_only_hint for tool in tools}
        for name, hint in sorted(hints.items()):
            report(f"{name} readOnlyHint={hint}")
        assert len(tools) == 6 and hints == READ_ONLY
        if not db_path.is_file():
            raise RuntimeError("서버가 임시 DB를 만들지 않아 쓰기 테스트를 중단합니다.")

        async def call(name, **args):
            result = await client.call_tool(name, args)
            text = result.content[0].text
            report(f"{name} {args} → {text}")
            return text

        report("\n[임시 DB에서 할 일 등록·조회·수정·삭제]")
        empty = "등록된 할 일이 없습니다."
        assert await call("list_todos") == empty
        task = "RAG 평가 노트 정리"
        added = await call("add_todo", date="2027-01-04", task=task)
        assert "1번" in added and "등록했습니다" in added
        assert await call("list_todos") == f"1번 2027-01-04 {task}"
        await call("update_todo", todo_id=1, date="2027-01-05")
        assert await call("list_todos", date="2027-01-04") == empty
        assert await call("list_todos", date="2027-01-05") == f"1번 2027-01-05 {task}"
        await call("update_todo", todo_id=1, task="평가 결과 공유")
        assert await call("list_todos") == "1번 2027-01-05 평가 결과 공유"

        invalid = "2027-02-30"
        assert "YYYY-MM-DD" in await call("add_todo", date=invalid, task="날짜 검사")
        assert "YYYY-MM-DD" in await call("update_todo", todo_id=1, date=invalid)
        assert await call("list_todos") == "1번 2027-01-05 평가 결과 공유"
        assert "지웠습니다" in await call("delete_todo", todo_id=1)
        assert await call("list_todos") == empty
        assert "없습니다" in await call("delete_todo", todo_id=1)
        assert "없습니다" in await call("update_todo", todo_id=1, task="없는 번호")

        report("\n[남은 날과 공휴일]")
        assert "YYYY-MM-DD" in await call("days_until", target_date=invalid)
        today = date.today()
        assert "0일 남았습니다" in await call("days_until", target_date=today.isoformat())
        assert "7일 남았습니다" in await call("days_until", target_date=(today + timedelta(days=7)).isoformat())
        assert "지났습니다" in await call("days_until", target_date=(today - timedelta(days=1)).isoformat())
        assert "12 이하" in await call("find_public_holidays", year=2026, month=13)
        holidays = await call("find_public_holidays", year=2026, month=12)
        assert "2026-12-25 기독탄신일" in holidays, "공휴일 API 결과를 확인해 주세요."


async def main():
    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8") as out:
        def report(line):
            print(line)
            print(line, file=out)

        with TemporaryDirectory() as temp:
            await check_server(Path(temp) / "check_todos.db", report)
        report("\n1단계 테스트 통과. 임시 DB를 정리했습니다.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
