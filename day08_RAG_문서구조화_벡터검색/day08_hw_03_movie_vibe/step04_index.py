"""TMDB ID별로 영화 벡터를 로컬 Chroma에 저장합니다."""

from langchain_chroma import Chroma

from step01_tmdb import OUTPUTS
from step03_documents import load_documents, make_embeddings

DB_PATH = OUTPUTS.parent / "chroma_db"
COLLECTION = "movies_2026"


def open_store(embeddings=None, *, create=False):
    if embeddings is None:
        embeddings = make_embeddings()
    return Chroma(
        collection_name=COLLECTION,
        embedding_function=embeddings,
        persist_directory=str(DB_PATH),
        collection_configuration={"hnsw": {"space": "cosine"}},
        create_collection_if_not_exists=create,
    )


def index_movies(store, documents):
    if not documents:
        raise ValueError("적재할 영화가 없습니다. 1~3단계를 실행하세요.")
    ids = [item.id for item in documents]
    store.add_documents(documents, ids=ids)
    stale = set(store.get(include=[])["ids"]) - set(ids)
    if stale:
        store.delete(ids=sorted(stale))
    return len(store.get(include=[])["ids"])


if __name__ == "__main__":
    docs = load_documents()
    count = index_movies(open_store(create=True), docs)
    print(f"Document {len(docs)}개, 적재된 영화 {count}편")
