"""영화 질문에 명시된 조건을 추출한 뒤 원본 metadata와 비교합니다."""

from concurrent.futures import ThreadPoolExecutor
from functools import cache
import re

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from movie_benchmark import read, write
from movie_documents import load_movie_documents
from movie_rag import get_model
from movie_search import get_vector_store


class Conditions(BaseModel):
    """목록은 조건이 없으면 빈 배열, 숫자는 조건이 없으면 null입니다."""
    directors: list[str]
    cast: list[str]
    genres: list[str]
    months: list[int] = Field(description="개봉 월 1~12. 계절은 해당 월 목록")
    language: str = Field(description="원어 두 글자 코드. 조건이 없으면 빈 문자열")
    minimum: float | None
    maximum: float | None


@cache
def movies():
    return load_movie_documents()


@cache
def filter_chain():
    data = [doc.metadata for doc in movies()]
    def values(field):
        return ", ".join(sorted({v for row in data for v in row[field]}))

    system = """영화 검색 질문에서 사용자가 명시한 조건만 뽑는다. 제목이나 줄거리에서 추측하지 않는다.
감독·배우는 한글로 물어도 아래 목록에서 같은 사람의 저장 표기를 골라 그대로 쓴다.
감독이나 날짜, 평점을 물어보기만 하면 조건이 아니다. 촬영 감독은 영화 감독과 다르다.
한국 영화는 ko, 영어 영화는 en 등 언어 코드를 쓴다. 여름은 6~8월, 가을은 9~11월이다.
평점 하한은 minimum, 상한은 maximum이다. 다른 숫자를 평점으로 해석하지 않는다.
감독 목록: {directors}
출연 목록: {cast}
장르 목록: {genres}"""
    prompt = ChatPromptTemplate.from_messages([("system", system), ("human", "{question}")])
    return prompt.partial(directors=values("directors"), cast=values("cast"),
                          genres=values("genres")) | get_model().with_structured_output(Conditions)


def matches(meta, filters):
    for field in ("genres", "directors", "cast"):
        if not set(filters.get(field, [])) <= set(meta[field]):
            return False
    if filters.get("months") and int(meta["release_date"][5:7]) not in filters["months"]:
        return False
    if filters.get("language") and filters["language"] != meta["original_language"]:
        return False
    return filters.get("minimum", 0) <= meta["vote_average"] <= filters.get("maximum", 10)


def filtered_movies(filters):
    found = [doc for doc in movies() if matches(doc.metadata, filters)]
    return found or movies()


@cache
def make_filter(question):
    parsed = filter_chain().invoke({"question": question})
    return explicit_conditions(question, parsed.model_dump(exclude_none=True))


def explicit_conditions(question, fields):
    """줄거리에서 모델이 추측한 장르나 인물은 조건으로 쓰지 않습니다."""
    fields = dict(fields)
    # 줄거리 속 '전쟁이 끝나고'처럼 사건을 설명하는 낱말을 장르로 오인하지 않습니다.
    fields["genres"] = [g for g in fields.get("genres", [])
                        if re.search(re.escape(g) + r"(?=$|\s|[·,/]|물|장르|영화|로|인)", question, re.I)]
    for key, clues in (("directors", "감독|연출"), ("cast", "출연|배우|주연|연기|나오")):
        fields[key] = [name for name in fields.get(key, [])
                       if (name in question or re.search(clues, question))
                       and any(name in d.metadata[key] for d in movies())]
    if not re.search(r"어\s*(영화|작품|로|인|권)|영어|원어|한국|일본|미국|프랑스|중국|스페인|인도|타밀어|태국어", question):
        fields.pop("language", None)
    if not re.search(r"월|봄|여름|가을|겨울|분기", question):
        fields.pop("months", None)
    if not re.search(r"점|평점", question):
        fields.pop("minimum", None)
        fields.pop("maximum", None)
    return {k: v for k, v in fields.items() if v != [] and v != ""}


def search_options(docs, k):
    options = {"k": min(k, len(docs))}
    if len(docs) < len(movies()):
        options["filter"] = {"id": {"$in": [d.metadata["id"] for d in docs]}}
    return options


def filtered_search(question, k=3):
    docs = filtered_movies(make_filter(question))
    results = get_vector_store().similarity_search_with_score(question, **search_options(docs, k))
    return [(doc, 1 - distance) for doc, distance in results]


if __name__ == "__main__":
    rows = read("goldens.json")
    extras = ["여름에 개봉한 액션 영화를 알려줘.", "평점 7점 이상인 한국 영화를 찾아줘."]
    questions = [row["input"] for row in rows] + extras
    filter_chain()
    with ThreadPoolExecutor(max_workers=4) as pool:
        conditions = dict(zip(questions, pool.map(make_filter, questions)))
    checks = []
    for i, (q, filters) in enumerate(conditions.items()):
        docs = filtered_movies(filters)
        source = rows[i]["movie_id"] if i < len(rows) else None
        checks.append(dict(input=q, filters=filters, count=len(docs),
                           fallback=bool(filters) and not matches(docs[0].metadata, filters),
                           source_missing=bool(source) and source not in {d.metadata["id"] for d in docs}))
    write("filters.json", checks)
    print("필터에서 빠진 문항", [i for i, c in enumerate(checks, 1) if c["source_missing"]])
    for item in checks[-2:]:
        item["results"] = [d.metadata["title"] for d, _ in filtered_search(item["input"])]
    write("filters.json", checks)
