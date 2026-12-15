"""9단계에서 선택한 검색 설정으로 답변을 만듭니다."""

from movie_benchmark import read
from movie_filters import make_filter, filtered_search
from movie_hybrid import hybrid_search
from movie_rag import answer_with_evidence
from movie_rerank import rerank


def retrieve(question, setting, k=3):
    use_rerank = setting in ("rerank", "both")
    count = 10 if use_rerank else k
    if setting in ("hybrid", "both"):
        docs = hybrid_search(question, make_filter(question), count)
    elif setting in ("semantic", "rerank"):
        docs = [doc for doc, _ in filtered_search(question, count)]
    else:
        raise ValueError(f"알 수 없는 검색 설정: {setting}")
    if use_rerank:
        docs = [doc for doc, _ in rerank(question, docs, k)]
    return docs


def final_answer(question):
    docs = retrieve(question, read("selected.json")["setting"])
    return answer_with_evidence(question, docs), docs
