"""영화 문서를 bekko로 임베딩해 Chroma에 저장하고 의미 검색합니다."""

from functools import cache
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from movie_documents import load_movie_documents

DB_PATH = Path(__file__).resolve().parent / "chroma_db"


@cache
def get_vector_store() -> Chroma:
    """한 번 불러온 임베딩 모델과 영화 DB를 계속 사용합니다."""
    embeddings = HuggingFaceEmbeddings(
        model_name="hotchpotch/bekko-embedding-v1-a25m",
        encode_kwargs={"normalize_embeddings": True},
    )
    return Chroma(
        collection_name="movies_2026",
        persist_directory=str(DB_PATH),
        embedding_function=embeddings,
        collection_configuration={"hnsw": {"space": "cosine"}},
    )


def index_movies(documents: list[Document]) -> int:
    """같은 영화 ID는 기존 문서를 갱신하고, 적재 후 전체 영화 수를 반환합니다."""
    store = get_vector_store()
    ids = [str(doc.metadata["id"]) for doc in documents]
    store.add_documents(documents=documents, ids=ids)
    return len(store.get(include=[])["ids"])


def semantic_search(query: str, k: int = 3) -> list[tuple[Document, float]]:
    """질문과 가까운 영화 k편과 코사인 유사도를 높은 순서로 반환합니다."""
    results = get_vector_store().similarity_search_with_score(query, k=k)
    # Chroma의 코사인 거리는 작을수록 가까우므로 유사도로 변환합니다.
    return [(doc, 1.0 - distance) for doc, distance in results]


if __name__ == "__main__":
    documents = load_movie_documents()
    expected_ids = {str(doc.metadata["id"]) for doc in documents}
    print(f"원본 Document 수: {len(documents)}개")

    for run in (1, 2):
        count = index_movies(documents)
        stored_ids = set(get_vector_store().get(include=[])["ids"])
        print(f"{run}차 적재 후 영화 수: {count}편, 고유 ID 수: {len(stored_ids)}개")
        if count != len(documents) or stored_ids != expected_ids:
            raise ValueError("저장된 영화 수 또는 ID가 원본과 다릅니다.")

    query = "딸과의 약속을 지키기 위해 노력하는 싱글맘이 나오는 영화는?"
    print(f"\n질문: {query}")
    for rank, (doc, similarity) in enumerate(semantic_search(query), start=1):
        print(f"{rank}위 {doc.metadata['title']} (코사인 유사도 {similarity:.4f})")
