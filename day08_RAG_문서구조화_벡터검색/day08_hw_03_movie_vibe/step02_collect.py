"""TMDB의 2026년 개봉작을 모으고 뒤 단계에서 쓸 JSON으로 저장합니다."""

import re
from calendar import monthrange
from collections import Counter
from datetime import date

from step01_tmdb import LANGUAGE, OUTPUTS, open_tmdb, read_json, save_json, tmdb_get

MOVIES = OUTPUTS / "02_movies.json"
YEAR = 2026
MIN_MOVIES = 30
TARGET_MOVIES = 60
MAX_PAGES = 20
KOREAN = re.compile(r"[가-힣]")


def valid_movie(movie):
    try:
        release = date.fromisoformat(movie.get("release_date") or "")
    except (TypeError, ValueError):
        return False
    return (
        release.year == YEAR
        and release <= date.today()
        and bool(KOREAN.search(movie.get("title") or ""))
        and bool(KOREAN.search(movie.get("overview") or ""))
    )


def discover(session, page, **dates):
    _, data = tmdb_get(
        session, "discover/movie",
        language=LANGUAGE,
        primary_release_year=YEAR,
        include_adult="false",
        include_video="false",
        sort_by="popularity.desc",
        page=page,
        **dates,
    )
    return data


def collect_movies(session, *, target=TARGET_MOVIES, max_pages=MAX_PAGES):
    if target < MIN_MOVIES or max_pages < 1:
        raise ValueError("수집 목표는 30편 이상, 확인 페이지는 1쪽 이상이어야 합니다.")
    movies = {}
    for page in range(1, max_pages + 1):
        data = discover(session, page)
        for movie in data["results"]:
            if valid_movie(movie):
                movies.setdefault(movie["id"], movie)
            if len(movies) >= target:
                break
        if len(movies) >= target or page >= data["total_pages"]:
            break
    if len(movies) < MIN_MOVIES:
        raise RuntimeError(f"한국어 제목과 줄거리가 있는 2026년 영화가 {len(movies)}편입니다. 최소 30편이 필요합니다.")
    return list(movies.values())


def include_sparse_months(session, movies):
    """연간 인기순에서 10편 미만인 달은 월별 인기순 첫 페이지도 포함합니다."""
    catalog = {movie["id"]: movie for movie in movies if valid_movie(movie)}
    counts = Counter(date.fromisoformat(movie["release_date"]).month for movie in catalog.values())
    today = date.today()
    for month in range(1, 13):
        first = date(YEAR, month, 1)
        if first > today or counts[month] >= 10:
            continue
        last = min(today, date(YEAR, month, monthrange(YEAR, month)[1]))
        dates = {"primary_release_date.gte": first.isoformat(), "primary_release_date.lte": last.isoformat()}
        for movie in discover(session, 1, **dates)["results"]:
            if valid_movie(movie):
                catalog.setdefault(movie["id"], movie)
    return list(catalog.values())


if __name__ == "__main__":
    try:
        if MOVIES.exists():
            movies = read_json(MOVIES)
            if len({movie["id"] for movie in movies if valid_movie(movie)}) != len(movies) or len(movies) < MIN_MOVIES:
                raise RuntimeError("저장된 영화 목록이 수집 기준과 다릅니다.")
            print("이미 수집한 영화 목록을 사용합니다.")
        else:
            with open_tmdb() as client:
                movies = include_sparse_months(client, collect_movies(client))
            save_json(MOVIES, movies)
        print(f"2026년 영화 {len(movies)}편")
        print(movies[0])
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
