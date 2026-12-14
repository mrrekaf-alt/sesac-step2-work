"""bekko로 문서와 질문을 같은 정규화 벡터 공간에 넣습니다."""

from math import sqrt

from langchain_huggingface import HuggingFaceEmbeddings
from transformers import AutoTokenizer

from step01_parse import OUTPUTS, load_documents, write_json
from step02_chunk import CHUNKS

MODEL_NAME = "hotchpotch/bekko-embedding-v1-a25m"


def make_embeddings():
    return HuggingFaceEmbeddings(
        model_name=MODEL_NAME,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True, "batch_size": 8},
        show_progress=False,
    )


def searchable_text(chunk):
    meta = chunk.metadata
    label = " · ".join(part for part in (meta["section"], meta["subsection"]) if part)
    return f"{label}\n{chunk.page_content}"


def inspect_embeddings(question):
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    chunks = load_documents(CHUNKS)
    token_counts = {
        chunk.id: len(tokenizer.encode(searchable_text(chunk))) for chunk in chunks
    }
    longest = max(token_counts, key=token_counts.get)
    vector = make_embeddings().embed_query(question)
    return {
        "model": MODEL_NAME,
        "longest_chunk_by_tokens": longest,
        "longest_tokens": token_counts[longest],
        "question": question,
        "dimensions": len(vector),
        "vector_prefix": vector[:8],
        "l2_norm": sqrt(sum(value * value for value in vector)),
    }


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question")
    report = inspect_embeddings(parser.parse_args().question)
    write_json(OUTPUTS / "03_embedding_check.json", report)
    print(report)
