"""질문을 검색어와 조건으로 구조화하고 검색된 영화로 추천 답을 작성합니다."""

import os
import re
from dataclasses import dataclass
from typing import Annotated, Literal

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, Field

from step01_tmdb import GENRES, read_json
from step04_index import open_store
from step05_search import TOP_K, search

RECOMMENDATION_CANDIDATES = 10
SEASONS = {"봄": [3, 4, 5], "여름": [6, 7, 8], "가을": [9, 10, 11], "겨울": [12, 1, 2]}
ALIASES = {"SF": ("SF", "공상과학"), "로맨스": ("로맨스", "멜로"), "애니메이션": ("애니메이션", "애니"), "가족": ("가족 영화", "가족 장르")}
MONTH = re.compile(r"(?<!\d)(1[0-2]|[1-9])\s*월(?!드)(?:에|쯤)?")
MONTH_RANGE = re.compile(r"(?<!\d)(1[0-2]|[1-9])\s*월?\s*[~∼–-]\s*(1[0-2]|[1-9])\s*월(?:에)?")
YEAR = re.compile(r"\b(20\d{2})\s*년(?:에)?")
RATING = re.compile(r"(?:평점\s*)?(?<![\d.])(10(?:\.0+)?|[0-9](?:\.\d+)?)\s*점\s*(이상|이하)?")


class SearchConditions(BaseModel):
    query: str = Field(description="영화 주제나 줄거리를 검색할 한국어 검색어")
    genres: list[str] = Field(default_factory=list, description="질문의 장르 이름 목록")
    genre_match: Literal["all", "any"] = "all"
    months: list[Annotated[int, Field(ge=1, le=12)]] = Field(default_factory=list, description="개봉 월")
    year: int | None = Field(default=None, description="질문에 명시한 개봉 연도")
    min_rating: float | None = Field(default=None, ge=0, le=10)
    max_rating: float | None = Field(default=None, ge=0, le=10)


class MovieReason(BaseModel):
    movie_id: int = Field(description="검색 결과의 TMDB 영화 ID")
    evidence: str = Field(description="그 영화의 줄거리에서 그대로 인용한 짧은 한 구절")


class MovieReasons(BaseModel):
    entries: list[MovieReason]


@dataclass
class Recommendation:
    conditions: SearchConditions
    filters: dict | None
    movies: list[dict]
    text: str


CONDITIONS_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "2026년 영화 검색 질의를 구조화하세요. 개봉 조건이나 평점은 질문에 있는 것만 설정하세요. "
     "최소 평점만 묻는 질문은 max_rating을, 최대 평점만 묻는 질문은 min_rating을 비워 두세요. "
     "장르명은 다음 목록 중에서 명시적으로 요청된 장르만 고르세요: {genres}. "
     "또는 조건이면 genre_match=any, 모두 포함이면 all입니다. "
     "봄=3~5월, 여름=6~8월, 가을=9~11월, 겨울=12·1·2월입니다. "
     "조건만 들어 있는 질문이면 영화 유형을 설명하는 짧은 query를 만드세요."),
    ("human", "{question}"),
])

REASONS_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "후보에서 질문에 가장 잘 맞는 순서로 최대 {limit}편을 고르세요. "
     "장르·개봉 시기·평점 조건은 이미 적용됐습니다. 이 조건만 지정했다면 줄거리의 핵심을 보여 주는 구절을 고르세요. "
     "특정 배경이나 사건을 요청했다면 그 배경이나 사건이 줄거리에 명확히 나오는 작품만 고르세요. "
     "작품마다 추천 근거가 되는 연속된 짧은 구절을 줄거리에서 그대로 복사해 evidence에 넣으세요. "
     "근거가 부족하면 적게 고르거나 entries를 빈 목록으로 반환하세요."),
    ("human", "질문\n{question}\n\n검색된 영화\n{context}"),
])


def local_conditions(question, genre_names):
    genres = [
        genre for genre in genre_names
        if any(word.casefold() in question.casefold() for word in ALIASES.get(genre, (genre,)))
    ]
    months = {int(value) for value in MONTH.findall(question)}
    for first, last in MONTH_RANGE.findall(question):
        months.update(range(int(first), int(last) + 1))
    query = MONTH.sub(" ", MONTH_RANGE.sub(" ", question))
    for season, values in SEASONS.items():
        marker = rf"(?<![가-힣]){season}(?:에|쯤|철|\b)"
        if re.search(marker, question):
            months.update(values)
            query = re.sub(marker, " ", query)
    year = YEAR.search(question)
    rating = RATING.search(question)
    min_rating = max_rating = None
    if rating:
        if rating.group(2) == "이하":
            max_rating = float(rating.group(1))
        else:
            min_rating = float(rating.group(1))
    query = RATING.sub(" ", YEAR.sub(" ", query))
    query = re.sub(r"(?:개봉한|개봉작|추천해\s*줘|추천해\s*주세요|알려\s*줘|찾아\s*줘)", " ", query)
    query = " ".join(query.strip(" ?.!").split())
    return SearchConditions(
        query=query or "영화", genres=genres,
        genre_match="any" if re.search(r"또는|혹은|둘 중", question) else "all",
        months=sorted(months), year=int(year.group(1)) if year else None,
        min_rating=min_rating, max_rating=max_rating,
    )


def make_filter(conditions, genre_ids):
    clauses = []
    genre_clauses = [
        {f"genre_{genre_ids[name]}": True}
        for name in dict.fromkeys(conditions.genres) if name in genre_ids
    ]
    if len(genre_clauses) > 1 and conditions.genre_match == "any":
        clauses.append({"$or": genre_clauses})
    else:
        clauses.extend(genre_clauses)
    months = sorted({month for month in conditions.months if 1 <= month <= 12})
    if months:
        clauses.append({"month": months[0]} if len(months) == 1 else {"month": {"$in": months}})
    if conditions.min_rating is not None:
        clauses.append({"rating": {"$gte": conditions.min_rating}})
    if conditions.max_rating is not None:
        clauses.append({"rating": {"$lte": conditions.max_rating}})
    if len(clauses) > 1:
        return {"$and": clauses}
    return clauses[0] if clauses else None


def make_chains():
    load_dotenv()
    if not os.getenv("UPSTAGE_API_KEY"):
        return None, None
    model = ChatUpstage(model="solar-mini-4-5", base_url="https://api.upstage.ai/v1", temperature=0)
    return (
        CONDITIONS_PROMPT | model.with_structured_output(SearchConditions),
        REASONS_PROMPT | model.with_structured_output(MovieReasons),
    )


def select_movies(question, candidates, reasons_chain):
    """검색 결과에서 실제 줄거리 인용과 영화 ID가 일치하는 작품을 고릅니다."""
    by_id = {movie["movie_id"]: movie for movie in candidates}
    context = "\n\n".join(
        f"{movie['movie_id']} | {movie['title']} | {movie['genres']}\n{movie['overview']}"
        for movie in candidates
    )
    output = reasons_chain.invoke({"question": question, "context": context, "limit": TOP_K})
    selected = []
    for entry in output.entries:
        movie = by_id.get(entry.movie_id)
        quote = " ".join(entry.evidence.split())
        if movie and quote and quote in " ".join(movie["overview"].split()):
            selected.append((movie, quote))
            del by_id[entry.movie_id]
        if len(selected) == TOP_K:
            break
    return selected


def recommend(question, store, genres, conditions_chain=None, reasons_chain=None):
    genre_ids = {genre["name"]: genre["id"] for genre in genres}
    if conditions_chain is None:
        conditions = local_conditions(question, genre_ids)
    else:
        conditions = conditions_chain.invoke({"question": question, "genres": ", ".join(genre_ids)})
    conditions.genres = [name for name in conditions.genres if name in genre_ids]
    conditions.months = sorted({month for month in conditions.months if 1 <= month <= 12})
    # 모델이 평점 척도의 양 끝값을 조건으로 덧붙이는 경우를 걸러냅니다.
    if conditions.max_rating == 10 and not re.search(r"(?<!\d)10(?:\.0+)?\s*점", question):
        conditions.max_rating = None
    if conditions.min_rating == 0 and not re.search(r"(?<![\d.])0(?:\.0+)?\s*점", question):
        conditions.min_rating = None
    conditions.query = conditions.query.strip() or question
    filters = make_filter(conditions, genre_ids)
    if conditions.year not in (None, 2026):
        return Recommendation(conditions, filters, [], "현재 검색할 수 있는 범위는 2026년 개봉작입니다.")

    k = RECOMMENDATION_CANDIDATES if reasons_chain is not None else TOP_K
    movies = search(store, conditions.query, filters=filters, k=k)
    if not movies:
        return Recommendation(conditions, filters, [], "수집한 영화 가운데 조건에 맞는 작품을 찾지 못했습니다.")

    if reasons_chain is not None:
        selected = select_movies(question, movies, reasons_chain)
        if not selected:
            return Recommendation(conditions, filters, [], "찾은 줄거리에서 질문에 맞는 추천 근거를 확인하지 못했습니다.")
    else:
        selected = []
        for movie in movies:
            overview = movie["overview"]
            excerpt = overview[:140].rstrip() + ("…" if len(overview) > 140 else "")
            selected.append((movie, excerpt))
    lines = [f"- **{item['title']}** · {reason}" for item, reason in selected]
    return Recommendation(conditions, filters, [item for item, _ in selected], "\n".join(lines))


EVALUATION_QUESTIONS = (
    "우주를 배경으로 한 이야기를 추천해 줘",
    "봄에 개봉한 로맨스 영화 중 평점 7점 이상을 추천해 줘",
    "7월에 개봉한 액션 또는 모험 영화를 추천해 줘",
)


if __name__ == "__main__":
    import json
    from argparse import ArgumentParser
    from dataclasses import asdict

    from step01_tmdb import OUTPUTS, save_json

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    store = open_store()
    genres = read_json(GENRES)
    chains = make_chains()
    questions = [args.question] if args.question else EVALUATION_QUESTIONS
    results = [{"question": question, **asdict(recommend(question, store, genres, *chains))}
               for question in questions]
    report = [{**item, "conditions": item["conditions"].model_dump()} for item in results]
    if not args.question:
        save_json(OUTPUTS / "06_recommendation_evaluation.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
