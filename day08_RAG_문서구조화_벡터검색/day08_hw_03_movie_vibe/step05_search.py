"""줄거리 의미와 메타데이터 조건으로 2026년 영화를 검색합니다."""

from step01_tmdb import GENRES, OUTPUTS, read_json, save_json
from step04_index import open_store

TOP_K = 3


def search(store, query, *, filters=None, k=TOP_K):
    query = query.strip()
    if not query or k < 1:
        raise ValueError("검색어와 1 이상의 검색 결과 수가 필요합니다.")
    hits = store.similarity_search_with_score(query, k=k, filter=filters)
    return [{"similarity": 1.0 - distance, **item.metadata} for item, distance in hits]


def run_missions(store, genres):
    romance = next(item["id"] for item in genres if item["name"] == "로맨스")
    spring = {
        "$and": [
            {"$or": [{"month": month} for month in (3, 4, 5)]},
            {"rating": {"$gte": 7.0}},
        ]
    }
    query = "봄에 나온 평점 7점 이상 영화"
    catalog = store.get(include=["metadatas"])["metadatas"]
    ratings = [item["rating"] for item in catalog]
    return {
        "catalog": {
            "movies": len(catalog),
            "genres": sorted({genre for item in catalog for genre in item["genres"].split(", ") if genre}),
            "months": sorted({item["month"] for item in catalog}),
            "rating_range": [min(ratings), max(ratings)] if ratings else [],
        },
        "A": search(store, "우주를 배경으로 한 이야기"),
        "B": search(store, "설레는 사랑 이야기", filters={f"genre_{romance}": True}),
        "C": {
            "question": query, "filters": spring,
            "unfiltered": search(store, query), "filtered": search(store, query, filters=spring),
        },
    }


if __name__ == "__main__":
    from argparse import ArgumentParser
    import json

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?")
    parser.add_argument("--filter", type=json.loads, dest="filters")
    args = parser.parse_args()
    store = open_store()
    if args.query:
        print(json.dumps(search(store, args.query, filters=args.filters), ensure_ascii=False, indent=2))
    else:
        report = run_missions(store, read_json(GENRES))
        save_json(OUTPUTS / "05_search_missions.json", report)
        print(report["catalog"])
        print({label: len(report[label]) for label in ("A", "B")} | {"C": len(report["C"]["filtered"])})
