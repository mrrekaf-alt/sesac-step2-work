"""2026년 영화 데이터를 한 편당 하나의 LangChain Document로 변환합니다."""

import json
import re
from pathlib import Path

from langchain_core.documents import Document

MOVIES_PATH = Path(__file__).resolve().parent / "data" / "movies_2026.jsonl"


def format_names(names: list[str], originals: list[str]) -> str:
    """같은 사람의 두 이름이 다를 때만 원어 표기를 괄호에 덧붙입니다."""
    return ", ".join(
        name if name == original else f"{name}({original})"
        for name, original in zip(names, originals, strict=True)
    )


def movie_to_document(movie: dict) -> Document:
    """영화 한 편의 검색용 글과 필터 및 화면에 쓸 정보를 만듭니다."""
    directors = format_names(movie["directors"], movie["directors_original"])
    cast = format_names(movie["cast"], movie["cast_original"])
    page_content = (
        f"제목: {movie['title']}\n"
        f"원제: {movie['original_title']}\n"
        f"개봉일: {movie['release_date']}\n"
        f"장르: {', '.join(movie['genres'])}\n"
        f"감독: {directors}\n"
        f"출연: {cast}\n"
        f"상영시간: {movie['runtime']}분\n"
        f"평점: {movie['vote_average']}점\n"
        f"평가 인원: {movie['vote_count']}명\n"
        f"원어: {movie['original_language']}\n"
        f"줄거리: {movie['overview']}"
    )
    metadata = {key: value for key, value in movie.items() if key != "overview"}
    return Document(page_content=page_content, metadata=metadata)


def load_movie_documents() -> list[Document]:
    """원본 파일의 순서대로 영화 Document를 반환합니다."""
    with MOVIES_PATH.open(encoding="utf-8") as file:
        return [movie_to_document(json.loads(line)) for line in file]


if __name__ == "__main__":
    documents = load_movie_documents()
    with MOVIES_PATH.open(encoding="utf-8") as file:
        movie_count = sum(1 for line in file)

    print(f"원본 영화 수: {movie_count}편")
    print(f"Document 수: {len(documents)}개")
    print(f"고유 영화 ID 수: {len({doc.metadata['id'] for doc in documents})}개")
    print(f"빈 page_content 수: {sum(not doc.page_content.strip() for doc in documents)}개")
    print(f"metadata 필드 수가 14개인 문서: {sum(len(doc.metadata) == 14 for doc in documents)}개")

    # 원어 목록을 제외한 기본 표기에서 영문 이름이 있는 첫 영화를 찾습니다.
    for doc in documents:
        names = doc.metadata["directors"] + doc.metadata["cast"]
        if any(re.fullmatch(r"[A-Za-z]+(?: [A-Za-z]+)*", name) for name in names):
            print("\n[page_content]")
            print(doc.page_content)
            print("\n[metadata]")
            print(json.dumps(doc.metadata, ensure_ascii=False, indent=2))
            break
