"""청년 복지 안내서에서 질문과 비슷한 청크를 검색합니다."""

from step04_index import open_store

TOP_K = 4


def search(store, question, *, section=None, k=TOP_K):
    question = question.strip()
    if not question or k < 1:
        raise ValueError("질문과 1 이상의 검색 결과 수가 필요합니다.")
    metadata_filter = {"section": section} if section else None
    matches = store.similarity_search_with_score(question, k=k, filter=metadata_filter)
    return [(document, 1.0 - distance) for document, distance in matches]


def format_hits(hits):
    return [{"similarity": score, **document.model_dump()} for document, score in hits]


if __name__ == "__main__":
    from argparse import ArgumentParser
    import json

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--section")
    args = parser.parse_args()
    print(json.dumps(format_hits(search(open_store(), args.question, section=args.section)),
                     ensure_ascii=False, indent=2))
