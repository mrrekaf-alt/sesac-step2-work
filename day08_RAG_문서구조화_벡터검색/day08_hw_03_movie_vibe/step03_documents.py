"""영화 한 편을 의미 검색용 Document 하나로 변환합니다."""

from datetime import date
from math import sqrt

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_upstage import UpstageEmbeddings

from step01_tmdb import GENRES, OUTPUTS, read_json, save_json
from step02_collect import MOVIES

DOCUMENTS = OUTPUTS / "03_documents.json"
MODEL = "hotchpotch/bekko-embedding-v1-a25m"


def make_embeddings():
    return HuggingFaceEmbeddings(
        model_name=MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True, "batch_size": 8},
        show_progress=False,
    )


def make_documents(movies, genres):
    genre_names = {item["id"]: item["name"] for item in genres}
    documents = []
    for movie in movies:
        release = date.fromisoformat(movie["release_date"])
        codes = [code for code in movie["genre_ids"] if code in genre_names]
        genre_text = ", ".join(genre_names[code] for code in codes)
        title = movie["title"].strip()
        overview = movie["overview"].strip()
        metadata = {
            "movie_id": movie["id"], "title": title, "release_date": release.isoformat(),
            "month": release.month, "rating": float(movie["vote_average"]),
            "genres": genre_text, "overview": overview,
            **{f"genre_{code}": True for code in codes},
        }
        documents.append(Document(
            id=f"tmdb-{movie['id']}",
            page_content=f"제목: {title}\n장르: {genre_text}\n줄거리: {overview}",
            metadata=metadata,
        ))
    return documents


def load_documents():
    return [Document.model_validate(item) for item in read_json(DOCUMENTS)]


def cosine(first, second):
    dot = sum(a * b for a, b in zip(first, second, strict=True))
    first_norm = sqrt(sum(value * value for value in first))
    second_norm = sqrt(sum(value * value for value in second))
    return dot / (first_norm * second_norm)


def compare_texts(documents, questions, embeddings):
    sample = documents[:10]
    variants = {
        "overview_only": embeddings.embed_documents([item.metadata["overview"] for item in sample]),
        "title_genres_overview": embeddings.embed_documents([item.page_content for item in sample]),
    }
    comparisons = []
    for question in questions:
        vector = embeddings.embed_query(question)
        result = {"question": question}
        for variant, vectors in variants.items():
            ranks = sorted(
                ((item.metadata["title"], cosine(vector, other))
                 for item, other in zip(sample, vectors, strict=True)),
                key=lambda item: item[1], reverse=True,
            )
            result[variant] = [{"title": title, "similarity": score} for title, score in ranks[:3]]
        comparisons.append(result)
    return comparisons


if __name__ == "__main__":
    from argparse import ArgumentParser
    from os import getenv

    from dotenv import load_dotenv

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="영화 10편의 임베딩 방식 두 가지를 비교합니다.")
    args = parser.parse_args()
    docs = make_documents(read_json(MOVIES), read_json(GENRES))
    save_json(DOCUMENTS, [item.model_dump() for item in docs])
    print(f"영화 Document {len(docs)}개")
    if docs:
        print(docs[0])
    if args.compare:
        load_dotenv()
        has_solar = bool(getenv("UPSTAGE_API_KEY"))
        model_name = "solar-embedding-2" if has_solar else MODEL
        model = UpstageEmbeddings(model=model_name) if has_solar else make_embeddings()
        questions = ("우주를 배경으로 한 영화", "가족이 함께 볼 영화")
        save_json(OUTPUTS / "03_embedding_comparison.json", {
            "model": model_name,
            "comparisons": compare_texts(docs, questions, model),
        })
        print(f"비교 임베딩 모델 {model_name}")
