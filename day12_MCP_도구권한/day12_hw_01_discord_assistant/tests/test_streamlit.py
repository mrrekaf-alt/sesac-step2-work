"""임시 DB에서 실제 Streamlit 버튼과 그래프의 승인·거절을 확인합니다."""

import sqlite3
import sys
from contextlib import closing
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from chat_session import ChatSession, open_graph
from tool_policy import SEND


def check(folder):
    db = folder / "todos.db"
    graph = partial(open_graph, db_path=db, checkpoint=folder / "checkpoint.db")
    app = AppTest.from_file(str(HERE / "streamlit_app.py"), default_timeout=150)
    results = []
    sessions = []

    def start(model):
        session = ChatSession(model)
        sessions.append(session)
        return session

    def verify():
        assert not app.exception and not app.error
        assert "in_progress" not in app.session_state

    def ask(question, name):
        app.chat_input[0].set_value(question).run()
        verify()
        actions = app.session_state["pending"]
        assert [action["name"] for action in actions] == [name]
        assert {"승인", "거절"} <= {button.label for button in app.button}
        assert not app.chat_input
        return actions[0]["args"]

    def click(label):
        next(button for button in app.button if button.label == label).click().run()
        verify()
        assert not app.session_state["pending"] and len(app.chat_input) == 1

    def rows():
        with closing(sqlite3.connect(db)) as conn:
            return conn.execute("SELECT id, task FROM todos").fetchall()

    try:
        with patch("chat_session.open_graph", graph), patch("chat_session.ChatSession", start):
            app.run()
            verify()
            thread = app.session_state["thread_id"]
            ask("내일 'RAG 평가 노트 정리' 할 일 추가해 줘", "assistant_add_todo")
            assert rows() == []
            click("승인")
            assert rows() == [(1, "RAG 평가 노트 정리")]
            results.append("승인 대기 중 0건, 승인 후 임시 DB에 1건 등록")
            args = ask("방금 추가한 할 일 지워 줘", "assistant_delete_todo")
            assert int(args["todo_id"]) == 1
            click("거절")
            assert rows() == [(1, "RAG 평가 노트 정리")]
            results.append("앞서 등록한 할 일 1번의 삭제 거절 후 1건 유지")
            args = ask("공부 채널에 '스터디 시작'이라고 보내 줘", SEND)
            assert args["channel_id"] == "1584475150475075584"
            click("거절")
            assert app.session_state["thread_id"] == thread
            results.append("공부 채널 전송 요청을 거절하고 같은 대화로 복귀")
            click("새 대화")
            assert app.session_state["thread_id"] != thread and not app.session_state["messages"]
            results.append("새 대화에서 대화 번호 변경과 빈 기록 확인")
    finally:
        for session in sessions:
            session.close()
            session.thread.join(timeout=15)

    output = "\n".join(results + ["5단계 테스트 통과"]) + "\n"
    (HERE / "outputs/test_streamlit.txt").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with TemporaryDirectory() as folder:
        check(Path(folder))
