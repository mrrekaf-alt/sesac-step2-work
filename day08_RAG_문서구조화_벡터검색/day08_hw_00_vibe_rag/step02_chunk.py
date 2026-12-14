"""표 요소는 통째로 유지하고 긴 본문만 재귀적으로 나눕니다."""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from step01_parse import ELEMENTS, OUTPUTS, load_documents, save_documents

CHUNKS = OUTPUTS / "02_chunks.json"
CHUNK_SIZE = 650
CHUNK_OVERLAP = 80


def make_chunks(elements):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = []
    for element in elements:
        if element.metadata["kind"] == "heading":
            continue  # 사업 제목은 모든 청크의 metadata에 이미 있습니다.
        parts = [element.page_content]
        if element.metadata["kind"] == "text":
            parts = splitter.split_text(element.page_content)
        for number, text in enumerate(parts, 1):
            chunks.append(Document(
                id=f"{element.id}-c{number}",
                page_content=text,
                metadata={**element.metadata, "element_id": element.id, "part": number},
            ))
    return chunks


if __name__ == "__main__":
    chunks = make_chunks(load_documents(ELEMENTS))
    save_documents(CHUNKS, chunks)
    longest = max(chunks, key=lambda item: len(item.page_content))
    print(f"청크 {len(chunks)}개, 가장 긴 청크 {longest.id} {len(longest.page_content)}자")
    print(CHUNKS)
