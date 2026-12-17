"""SQLite 면접 세션. uv run python step04_sessions.py로 격리된 저장·복원 시험을 실행한다."""

import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver

import step01_router as router
import step02_interview as interview
import step03_report as report

DB_PATH = Path(__file__).resolve().with_name("checkpoint.db")


def config(thread_id):
    return {"configurable": {"thread_id": thread_id}}


class Sessions:
    """목록에는 식별 정보만 저장한다. 대화와 평가 기록은 체크포인트에서 읽는다."""

    def __init__(self, path=DB_PATH):
        self.llm = interview.create_llm()
        classifier = router.create_classifier()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = RLock()
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                thread_id TEXT PRIMARY KEY, company TEXT NOT NULL, job TEXT NOT NULL,
                interviewer TEXT, created_at TEXT NOT NULL
            )
        """)
        self.conn.commit()
        saver = SqliteSaver(self.conn)
        self.graph = report.build_graph(classifier, self.llm, checkpointer=saver)

    def close(self):
        self.conn.close()

    def create(self, company, job):
        company, job = company.strip(), job.strip()
        if not company or not job:
            raise ValueError("회사와 직무를 모두 입력해 주세요.")
        tid = uuid4().hex
        created = datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")
        with self.lock:
            self.graph.update_state(config(tid), report.new_interview_state(company, job), as_node="진행 안내")
            with self.conn:
                self.conn.execute("INSERT INTO sessions VALUES (?, ?, ?, NULL, ?)", (tid, company, job, created))
        return tid

    def read(self, tid):
        with self.lock:
            state = self.graph.get_state(config(tid)).values
            if not state:
                raise KeyError("저장된 면접을 찾을 수 없습니다.")
            return state

    def list_sessions(self):
        with self.lock:
            rows = self.conn.execute(
                "SELECT thread_id, created_at FROM sessions ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
            items = []
            for tid, created in rows:
                state = self.read(tid)
                items.append({
                    "thread_id": tid, "created_at": created, "company": state["company"],
                    "job": state["job"], "interviewer": state["interviewer"],
                    "completed_rounds": state["completed_rounds"], "scores": state["scores"],
                })
            return items

    def send(self, tid, text):
        """기존 대화는 SqliteSaver가 복원하므로 이번 발화 하나만 전달한다."""
        if not text.strip():
            raise ValueError("메시지를 입력해 주세요.")
        with self.lock:
            before = self.read(tid)
            try:
                return self.graph.invoke({"messages": [("user", text.strip())]}, config(tid))
            finally:
                # 첫 질문 생성이 실패해도 이미 선택한 면접관은 유지한다.
                if before["interviewer"] is None:
                    kind = self.read(tid)["interviewer"]
                    if kind:
                        with self.conn:
                            self.conn.execute(
                                "UPDATE sessions SET interviewer=? WHERE thread_id=? AND interviewer IS NULL",
                                (kind, tid),
                            )

    def retry_question(self, tid):
        """질문만 보류된 경우에는 앞선 답변을 재채점하지 않는다."""
        with self.lock:
            state = self.read(tid)
            if state["interviewer"] and not state["current_question"] and state["completed_rounds"] < report.ROUNDS:
                update = interview.generate_question(state, llm=self.llm)
                self.graph.update_state(config(tid), update, as_node=router.QUESTION_NODES[state["interviewer"]])
            return self.read(tid)


def run_tests():
    with TemporaryDirectory() as folder:
        path = Path(folder) / DB_PATH.name
        with closing(Sessions(path)) as db:
            ids = []
            for company, job, kind in [("네이버", "AI 엔지니어", "기술"), ("쿠팡", "물류 데이터 분석가", "인성")]:
                tid = db.create(company, job)
                ids.append(tid)
                state = db.send(tid, f"{kind} 면접으로 할래")
                assert state["interviewer"] == kind
                for n in (1, 2):
                    state = db.send(tid, interview.sample_answer(state, db.llm, "구체적"))
                    assert state["completed_rounds"] == n and state["current_question"]
                print(company, state["scores"], flush=True)
            initial = [db.read(tid) for tid in ids]
            tables = [r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        with closing(Sessions(path)) as db:
            reopened = db.list_sessions()
            assert ids[0] != ids[1] and [db.read(tid) for tid in ids] == initial
            assert len(reopened) == 2 and all(i["completed_rounds"] == 2 for i in reopened)
            first = db.send(ids[0], interview.sample_answer(initial[0], db.llm, "구체적"))
            assert first["completed_rounds"] == 3 and db.read(ids[1]) == initial[1]
            assert len(first["messages"]) == len(initial[0]["messages"]) + 3
            assert first["round_history"][-1]["question"] == initial[0]["current_question"]
            assert db.read(ids[0]) == first
            assert dict(db.conn.execute("SELECT thread_id, interviewer FROM sessions")) == dict(zip(ids, ("기술", "인성")))
            report.save_json("04_test_results.json", {
                "database": "격리된 시험용 checkpoint.db", "tables": tables, "reopened": reopened,
                "resumed": db.list_sessions(), "selected": ids[0], "same_after_reopen": True,
                "other_session_unchanged": True, "no_duplicate_messages": True,
            })
            print("저장·재연결·세션 분리 통과", first["scores"], initial[1]["scores"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run_tests()
