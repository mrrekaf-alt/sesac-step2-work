"""의미 검색으로 찾은 영화 문서에 근거 번호를 붙여 답변합니다."""

import os
import re
from functools import cache
from pathlib import Path

from dotenv import dotenv_values
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_upstage import ChatUpstage

from movie_search import semantic_search

NO_ANSWER = "검색된 영화 정보만으로는 답변할 수 없습니다."
SYSTEM_PROMPT = f"""[역할]
당신은 2026년 개봉 영화의 줄거리와 정보를 안내하는 영화 도우미입니다.
사용자의 질문에 대해 제공된 영화 문서만 근거로 정확하게 답변합니다.

[규칙]
1. 제공된 영화 문서에 명시된 정보만 사용합니다.
2. 외부 지식, 사전 지식, 추측을 사용하지 않습니다.
3. 검색된 문서 중 질문과 직접 관련된 문서만 선택합니다.
4. 서로 다른 영화의 줄거리, 등장인물, 감독, 출연진 등의 정보를 하나의 영화 정보로 섞지 않습니다.
5. 사용자의 질문에 포함된 정보도 문서에서 확인되지 않으면 사실로 간주하지 않습니다.
6. 검색 순위가 높더라도 질문에 대한 근거가 없으면 사용하지 않습니다.
7. 답변의 모든 사실 문장 끝에 해당 근거 문서의 번호를 붙입니다.
8. 제공되지 않은 근거 번호를 만들지 않습니다.
9. 질문에 답할 근거가 없거나 핵심 정보가 부족하면 지정된 확인 불가 문장만 출력합니다.

[출력 형식]
- 한국어로 간결하고 자연스럽게 답변합니다.
- 질문에 필요한 정보만 제공합니다. 영화 제목만 물으면 한 문장으로 답합니다.
- 첫 문장부터 한 줄에 한 문장씩 쓰고, 마침표 바로 뒤에 근거 번호를 붙입니다.
- 같은 문서를 연이어 인용할 때도 매 문장마다 번호를 반복합니다.
  형식 예시: 첫 번째 사실입니다.[1]
  두 번째 사실입니다.[1]
- 하나의 문장에 여러 근거가 필요하면 [1][2] 형식으로 붙입니다.
- 근거가 부족하면 아래 문장만 출력합니다.

{NO_ANSWER}"""


@cache
def get_model():
    """가까운 상위 폴더의 키를 우선 사용하고 답변과 필터용 모델을 공유합니다."""
    for folder in Path(__file__).resolve().parent.parents[:3]:
        key = dotenv_values(folder / ".env").get("UPSTAGE_API_KEY")
        if key:
            os.environ["UPSTAGE_API_KEY"] = key
            break

    return ChatUpstage(
        model="solar-mini-4-5", base_url="https://api.upstage.ai/v1", temperature=0
    )


@cache
def _get_answer_chain():
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "[영화 문서]\n{context}\n\n[질문]\n{question}"),
    ])
    return prompt | get_model()


def valid_citations(answer: str, count: int) -> bool:
    """확인 불가 문장 또는 문장마다 유효한 근거 번호가 붙은 답인지 확인합니다."""
    if answer == NO_ANSWER:
        return True
    numbers = re.findall(r"\[(\d+)\]", answer)
    if not numbers or any(not 1 <= int(n) <= count for n in numbers):
        return False
    # 평점의 소수점은 문장 경계로 처리하지 않습니다.
    return all(re.search(r"\[\d+\]$", line.strip()) and not re.search(r"[.!?]\s+(?!\s*\[)", line)
               for line in answer.splitlines() if line.strip())


def answer_with_evidence(question: str, documents: list[Document]) -> str:
    """입력 순서대로 문서에 번호를 붙여 모델의 답변을 반환합니다."""
    if not documents:
        return NO_ANSWER

    context = "\n\n".join(
        f"[{number}]\n{doc.page_content}"
        for number, doc in enumerate(documents, start=1)
    )
    for reminder in ("", "\n\n[형식 재확인] 한 문장만 쓰고 끝에 반드시 해당 영화 번호를 붙이세요. 근거가 없으면 지정 문장만 쓰세요."):
        response = _get_answer_chain().invoke({"question": question + reminder, "context": context})
        answer = response.content.strip()
        if valid_citations(answer, len(documents)):
            return answer
    return NO_ANSWER


def rag_answer(question: str) -> tuple[str, list[Document]]:
    """답변과 근거 번호에 대응하는 검색 상위 3편을 함께 반환합니다."""
    documents = [doc for doc, _ in semantic_search(question, k=3)]
    return answer_with_evidence(question, documents), documents


if __name__ == "__main__":
    def show_result(question: str) -> list[Document]:
        print(f"질문: {question}")
        answer, documents = rag_answer(question)
        for number, doc in enumerate(documents, start=1):
            print(f"[{number}] {doc.metadata['title']}")
        print("반환값:")
        print(answer)
        return documents

    movies = show_result("딸과의 약속을 지키기 위해 노력하는 싱글맘이 나오는 영화는?")
    if movies:
        show_result(f"{movies[0].metadata['title']}의 제작비와 전 세계 흥행 수익은 얼마야?")
