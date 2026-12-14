"""청크 ID를 유지하며 로컬 Chroma 코사인 컬렉션에 적재합니다."""

from langchain_chroma import Chroma
from langchain_core.documents import Document

from step01_parse import OUTPUTS, ROOT, load_documents, write_json
from step02_chunk import CHUNKS
from step03_embed import make_embeddings, searchable_text

DB_PATH = ROOT / "chroma_db"
COLLECTION = "youth_welfare_2026"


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


def index_chunks(store, chunks):
    if not chunks:
        raise ValueError("적재할 청크가 없습니다. 1~2단계를 실행하세요.")
    documents = [
        Document(id=chunk.id, page_content=searchable_text(chunk), metadata=chunk.metadata)
        for chunk in chunks
    ]
    ids = [document.id for document in documents]
    store.add_documents(documents, ids=ids)
    stale = set(store.get(include=[])["ids"]) - set(ids)
    if stale:
        store.delete(ids=sorted(stale))
    return len(store.get(include=[])["ids"])


if __name__ == "__main__":
    from collections import Counter

    chunks = load_documents(CHUNKS)
    store = open_store(create=True)
    before = len(store.get(include=[])["ids"])
    count = index_chunks(store, chunks)
    metadata = store.get(include=["metadatas"])["metadatas"]
    report = {
        "expected_chunks": len(chunks), "count_before": before, "count_after": count,
        "by_category": dict(Counter(item["category"] for item in metadata)),
        "by_section": dict(Counter(item["section"] for item in metadata)),
    }
    write_json(OUTPUTS / "04_index_check.json", report)
    print(f"청크 {len(chunks)}개, 적재 전 {before}개, 적재 후 {count}개")
    print(report["by_section"])
