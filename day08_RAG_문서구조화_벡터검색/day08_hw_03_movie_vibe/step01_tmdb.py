"""TMDB 인증을 확인하고 한국어 영화 장르를 저장합니다."""

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

OUTPUTS = Path(__file__).resolve().parent / "outputs"
GENRES = OUTPUTS / "01_genres.json"
API_URL = "https://api.themoviedb.org/3"
LANGUAGE = "ko-KR"


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def open_tmdb():
    load_dotenv()
    token = os.getenv("TMDB_ACCESS_TOKEN", "").strip()
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not token and not api_key:
        raise RuntimeError("Day08 폴더의 .env에 TMDB_ACCESS_TOKEN 또는 TMDB_API_KEY를 등록하세요.")
    session = requests.Session()
    session.headers["Accept"] = "application/json"
    if token:
        session.headers["Authorization"] = f"Bearer {token}"
    else:
        session.params["api_key"] = api_key
    return session


def tmdb_get(session, endpoint, **params):
    try:
        response = session.get(f"{API_URL}/{endpoint}", params=params, timeout=20)
    except requests.RequestException:
        raise RuntimeError("TMDB에 접속하지 못했습니다. 연결 상태를 확인하세요.") from None
    if response.status_code != 200:
        suffix = " TMDB의 재시도 안내 시간을 확인하세요." if response.status_code == 429 else ""
        raise RuntimeError(f"TMDB 응답 상태 {response.status_code}.{suffix}")
    try:
        return response.status_code, response.json()
    except ValueError:
        raise RuntimeError("TMDB 응답을 JSON으로 읽지 못했습니다.") from None


def fetch_genres(session):
    status, data = tmdb_get(session, "genre/movie/list", language=LANGUAGE)
    return status, data["genres"]


if __name__ == "__main__":
    try:
        with open_tmdb() as client:
            print("TMDB 인증 정보 등록 확인")
            status, genres = fetch_genres(client)
        save_json(GENRES, genres)
        print(f"TMDB 응답 상태 {status}")
        print(", ".join(genre["name"] for genre in genres))
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
