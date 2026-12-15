"""동일한 조건을 통과한 후보 안에서 의미 검색과 Kiwi BM25 순위를 합칩니다."""

from functools import cache

from kiwipiepy import Kiwi
from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever

from movie_benchmark import read, write
from movie_filters import explicit_conditions, filtered_movies, movies, search_options
from movie_search import get_vector_store


@cache
def tokenizer():
    return Kiwi(num_workers=1)


@cache
def nouns(text):
    return [t.form for t in tokenizer().tokenize(text) if t.tag in ("NNG", "NNP")]


def keyword(docs, k, preprocess=nouns):
    return BM25Retriever.from_documents(docs, preprocess_func=preprocess, k=min(k, len(docs)))


def hybrid_search(question, filters, k=3):
    docs = filtered_movies(filters)
    vector = get_vector_store().as_retriever(search_kwargs=search_options(docs, 10))
    ensemble = EnsembleRetriever(retrievers=[vector, keyword(docs, 10)], weights=[0.5, 0.5],
                                 id_key="id", c=60)
    return ensemble.invoke(question)[:k]


def movie_ids(docs):
    return [d.metadata["id"] for d in docs]


def rank(ids, target):
    return ids.index(target) + 1 if target in ids else None


def compare():
    store = get_vector_store()
    checks = read("filters.json")
    space, kiwi = keyword(movies(), 3, str.split), keyword(movies(), 3)
    rankings = []
    for row, check in zip(read("goldens.json"), checks):
        q, target = row["input"], row["movie_id"]
        assert check["input"] == q
        conditions = explicit_conditions(q, check["filters"])
        docs = filtered_movies(conditions)
        full = store.similarity_search(q, k=10)
        semantic = full if len(docs) == len(movies()) else store.similarity_search(q, **search_options(docs, 10))
        hybrid = hybrid_search(q, conditions, 10)
        bm = keyword(docs, 10).invoke(q)
        allowed = set(movie_ids(docs))
        assert set(movie_ids(semantic + bm + hybrid)) <= allowed
        check.update(filters=conditions, count=len(docs), fallback=bool(conditions) and len(docs)==len(movies()),
                     source_missing=bool(target) and target not in allowed,
                     results=[d.metadata["title"] for d in semantic[:3]])
        source = next((d.page_content for d in movies() if d.metadata["id"] == target), "")
        rankings.append(dict(
            id=row["id"], input=q, expected_id=target, original=movie_ids(full),
            original_rank=rank(movie_ids(full), target),
            overlapping_nouns=[n for n in nouns(q) if n in source],
            split_rank=rank(movie_ids(space.invoke(q)), target),
            kiwi_rank=rank(movie_ids(kiwi.invoke(q)), target),
            semantic=movie_ids(semantic), keyword=movie_ids(bm), hybrid=movie_ids(hybrid),
            ranks={name:rank(movie_ids(items), target) for name, items in
                   [("semantic", semantic), ("keyword", bm), ("hybrid", hybrid)]},
        ))
    write("filters.json", checks)
    write("rankings.json", rankings)
    print("BM25 상위 3편 적중 수", {k:sum(r[k] is not None for r in rankings)
                                  for k in ("split_rank", "kiwi_rank")})
    print("필터 적용 후 근거 누락", sum(item["source_missing"] for item in checks))


if __name__ == "__main__":
    compare()
