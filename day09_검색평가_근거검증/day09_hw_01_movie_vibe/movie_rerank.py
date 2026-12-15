"""KURE CrossEncoder로 상위 10편을 다시 정렬합니다."""

from functools import cache
from time import perf_counter

from movie_benchmark import read, write
from movie_documents import load_movie_documents
from movie_hybrid import rank

MODEL = "nlpai-lab/KURE-Reranker-nano"


@cache
def get_reranker():
    from sentence_transformers import CrossEncoder
    return CrossEncoder(MODEL, max_length=512)


def rerank(question, docs, k=3):
    if not docs:
        return []
    scores = get_reranker().predict([(question, doc.page_content) for doc in docs],
                                    batch_size=8, show_progress_bar=False)
    return sorted(zip(docs, map(float, scores)), key=lambda pair: -pair[1])[:k]


def compare():
    data = read("rankings.json")
    docs = {d.metadata["id"]: d for d in load_movie_documents()}
    get_reranker()
    results = []
    start = perf_counter()
    for row in data:
        # 같은 질문과 영화 쌍은 한 번만 채점하고 각 후보 집합 안에서 순위를 매깁니다.
        keys = ["semantic", "hybrid"]
        if row["expected_id"]:
            keys.append("original")
        candidates = list(dict.fromkeys(i for key in keys for i in row[key]))
        pairs = rerank(row["input"], [docs[i] for i in candidates], len(candidates))
        scores = {d.metadata["id"]: score for d, score in pairs}
        result = dict(id=row["id"], input=row["input"], scores=scores)
        for key in keys:
            result[key] = sorted(row[key], key=scores.get, reverse=True)
            result[key+"_rank"] = rank(result[key], row["expected_id"])
        results.append(result)
        print(row["id"], result.get("original_rank"), flush=True)
    seconds = round(perf_counter()-start, 2)
    write("reranking.json", dict(model=MODEL, seconds=seconds, rows=results))
    print(MODEL, seconds)


if __name__ == "__main__":
    compare()
