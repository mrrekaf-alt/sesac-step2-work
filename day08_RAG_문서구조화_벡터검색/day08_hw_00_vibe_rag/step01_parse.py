"""청년 복지 안내서를 원본 쪽과 사업 절이 붙은 요소로 파싱합니다."""

import json
import re
from pathlib import Path
from textwrap import dedent

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "data" / "youth_welfare_2026.pdf"
OUTPUTS = ROOT / "outputs"
ELEMENTS = OUTPUTS / "01_elements.json"

FOOTER = re.compile(
    r"(?:(?P<left>\d+)\s+2026\s+나에게\s+힘이\s+되는\s+복지서비스|청년층\s+(?P<right>\d+))"
)
CATEGORY = re.compile(r"\d+\s+([가-힣]+)")
SUBHEADING = re.compile(r"^\s*(?:Ⅰ|I)\s*(대상|내용|방법|문의)\s*")
FAQ = re.compile(r"^\s*자주\s+하는\s+질문\s*$")
COLUMNS = re.compile(r"\S {4,}\S")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_documents(path, documents):
    write_json(path, [document.model_dump() for document in documents])


def load_documents(path):
    return [Document.model_validate(item) for item in read_json(path)]


def parse_pdf(path=PDF):
    pages = PyPDFLoader(path, mode="page", extraction_mode="layout").load()
    elements = []
    section = category = subsection = ""
    for source in pages:
        lines = [line.rstrip() for line in source.page_content.split("\n") if line.strip()]
        footer = FOOTER.fullmatch(lines.pop().strip())
        if footer is None:
            raise ValueError(f"PDF {source.metadata['page_label']}쪽에서 원본 쪽 번호를 찾지 못했습니다.")
        page = int(footer.group("left") or footer.group("right"))
        heading = CATEGORY.fullmatch(lines[0].strip())
        page_elements = []
        if heading:
            category = heading.group(1)
            title_lines = []
            for line in lines[1:]:
                if SUBHEADING.match(line):
                    break
                title_lines.append(line)
            section = " ".join(" ".join(title_lines).split())
            lines = lines[1 + len(title_lines):]
            subsection = ""
            page_elements.append(("heading", subsection, section))
        if not section:
            raise ValueError(f"원본 {page}쪽에서 상위 사업 절을 찾지 못했습니다.")

        blocks = []
        block = []
        for line in lines:
            marker = SUBHEADING.match(line)
            faq = FAQ.fullmatch(line)
            if marker or faq:
                if block:
                    blocks.append((subsection, block))
                subsection = marker.group(1) if marker else "자주 하는 질문"
                block = []
                if marker and line[marker.end():].strip():
                    # 섹션 표지를 지우고 행의 열 위치는 보존합니다.
                    block.append(" " * marker.end() + line[marker.end():])
            else:
                block.append(line)
        if block:
            blocks.append((subsection, block))

        for topic, block in blocks:
            text = dedent("\n".join(block)).strip("\n")
            is_table = sum(bool(COLUMNS.search(line.strip())) for line in block) >= 2
            page_elements.append(("table" if is_table else "text", topic, text))

        for number, (kind, topic, content) in enumerate(page_elements, 1):
            elements.append(Document(
                id=f"p{page}-e{number}",
                page_content=content,
                metadata={
                    "source": path.name, "page": page, "pdf_page": source.metadata["page"] + 1,
                    "section": section, "category": category, "subsection": topic, "kind": kind,
                },
            ))
    return elements


if __name__ == "__main__":
    from collections import Counter

    documents = parse_pdf()
    save_documents(ELEMENTS, documents)
    print(f"원본 {len({doc.metadata['page'] for doc in documents})}쪽, 요소 {len(documents)}개")
    print(dict(Counter(doc.metadata["kind"] for doc in documents)))
    print(ELEMENTS)
