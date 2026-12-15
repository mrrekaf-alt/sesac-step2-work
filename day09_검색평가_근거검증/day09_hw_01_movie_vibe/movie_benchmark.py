"""고정된 골든셋과 원본 영화로 베이스라인 답변과 검색 순위를 기록합니다."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from movie_documents import load_movie_documents
from movie_rag import NO_ANSWER, answer_with_evidence, rag_answer
from movie_search import get_vector_store, semantic_search

OUT = Path(__file__).resolve().parent / "outputs"


def read(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def write(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verified_goldens():
    rows = read("goldens.json")
    db_ids = set(get_vector_store().get(include=[])["ids"])
    movies = {d.metadata["id"]: d.metadata["title"] for d in load_movie_documents()}
    sources = {r["movie_id"] for r in rows if r["in_doc"]}
    assert len(rows) >= 30 and len(sources) >= 5 and len(db_ids) == len(movies)
    assert set(map(str, sources)) <= db_ids
    assert all(movies[r["movie_id"]] == r["title"] for r in rows if r["in_doc"])
    assert sum(not r["in_doc"] for r in rows) == 2
    print(f"골든셋 {len(rows)}문항, 근거 {len(sources)}편 모두 DB에 존재")
    return rows


def result(row, answer, docs):
    return dict(**row, answer=answer, retrieved_ids=[d.metadata["id"] for d in docs],
                titles=[d.metadata["title"] for d in docs],
                refusal_ok=None if row["in_doc"] else answer.strip() == NO_ANSWER)


def baseline():
    rows = verified_goldens()
    completed = read("baseline.json") if (OUT / "baseline.json").exists() else []
    assert all(all(item[key] == value for key, value in row.items())
               for item, row in zip(completed, rows))

    def ask(row):
        answer, docs = rag_answer(row["input"])
        return result(row, answer, docs)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for item in pool.map(ask, rows[len(completed):]):
            completed.append(item)
            write("baseline.json", completed)
            print(item["id"], item["titles"][0], flush=True)


if __name__ == "__main__":
    baseline()
