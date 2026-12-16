"""기본 실행은 저장된 응답으로 시험합니다. --live는 첫 실행에만 검색 1회와 상세 조회 2회를 합니다."""

import argparse
import html
import json
import re
from pathlib import Path

import requests
from dotenv import dotenv_values
from langchain_core.tools import tool
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
BASE_URL = "https://youtube.googleapis.com/youtube/v3"
READ_ERROR = "YouTube 응답을 읽지 못했습니다. 잠시 후 다시 시도해 주세요."
NOT_FOUND = "해당 영상을 찾을 수 없습니다."


class YouTubeSearchInput(BaseModel):
    query: str = Field(min_length=1, description="찾을 영상의 검색어")
    max_results: int = Field(default=3, ge=1, le=5, strict=True, description="가져올 영상 수")


def _api_key():
    for folder in HERE.parents[:3]:
        key = dotenv_values(folder / ".env").get("YOUTUBE_API_KEY")
        if key and key.strip():
            return key.strip()
    return None


def _youtube_get(endpoint: str, **params) -> list | str:
    """성공하면 영상 목록을, 실패하면 인증 정보가 포함되지 않은 안내 문장을 반환합니다."""
    key = _api_key()
    if not key:
        return "YouTube API 키가 설정되지 않았습니다."
    try:
        response = requests.get(
            f"{BASE_URL}/{endpoint}", params={**params, "key": key},
            timeout=10, allow_redirects=False,
        )
    except requests.RequestException:
        return "유튜브 정보를 가져오지 못했습니다. 연결 상태를 확인해 주세요."

    try:
        data = response.json()
        if response.status_code != 200 or "error" in data:
            error = data.get("error", {})
            reasons = {e.get("reason") for e in error.get("errors", []) + error.get("details", [])}
            if reasons & {"quotaExceeded", "dailyLimitExceeded", "QUOTA_EXCEEDED"}:
                return "YouTube API 할당량을 모두 사용했습니다."
            if reasons & {"keyInvalid", "API_KEY_INVALID"} or response.status_code == 401:
                return "YouTube API 인증에 실패했습니다. API 키를 확인해 주세요."
            if "videoNotFound" in reasons:
                return NOT_FOUND
            return "YouTube API 요청에 실패했습니다. 잠시 후 다시 시도해 주세요."
        return data["items"] if isinstance(data.get("items"), list) else READ_ERROR
    except (ValueError, AttributeError, TypeError):
        return READ_ERROR


def format_duration(duration: str) -> str:
    """YouTube가 보내는 ISO 8601 길이(예: PT15M43S)를 한글로 바꿉니다."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", duration)
    if not match or not any(match.groups()):
        return "확인 불가"
    units = ("일", "시간", "분", "초")
    parts = [f"{int(n)}{unit}" for n, unit in zip(match.groups(), units) if n and int(n)]
    return " ".join(parts) or "0초"


@tool(args_schema=YouTubeSearchInput)
def search_youtube(query: str, max_results: int = 3) -> str:
    """검색어로 유튜브 영상을 찾아 제목, 채널명, 영상 ID와 시청 주소를 반환합니다."""
    if not query.strip():
        return "검색어를 입력해 주세요."
    items = _youtube_get(
        "search", part="snippet", type="video", q=query.strip(),
        maxResults=max_results, regionCode="KR",
    )
    if isinstance(items, str):
        return items
    if not items:
        return "검색 결과가 없습니다."

    videos = []
    try:
        for index, item in enumerate(items, start=1):
            video_id = item["id"]["videoId"]
            title = html.unescape(item["snippet"]["title"])
            channel = html.unescape(item["snippet"]["channelTitle"])
            videos.append(
                f"[{index}] {title}\n채널명: {channel}\n영상 ID: {video_id}\n"
                f"영상 주소: https://www.youtube.com/watch?v={video_id}"
            )
    except (KeyError, TypeError):
        return READ_ERROR
    return "\n\n".join(videos)


def _search_input_error(error):
    if error.errors()[0]["loc"][0] == "max_results":
        return "검색 개수는 1개부터 5개까지 입력해 주세요."
    return "검색어를 입력해 주세요."


search_youtube.handle_validation_error = _search_input_error


@tool
def get_video_details(video_id: str) -> str:
    """알고 있는 유튜브 영상 ID 하나로 조회수, 좋아요 수, 영상 길이를 조회합니다."""
    video_id = video_id.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return NOT_FOUND
    items = _youtube_get("videos", part="statistics,contentDetails", id=video_id)
    if isinstance(items, str):
        return items
    if not items:
        return NOT_FOUND

    try:
        video = items[0]
        stats = video.get("statistics", {})
        views = f"{int(stats['viewCount']):,}회" if stats.get("viewCount") is not None else "확인 불가"
        likes = f"{int(stats['likeCount']):,}개" if stats.get("likeCount") is not None else "확인 불가"
        length = format_duration(video.get("contentDetails", {}).get("duration", ""))
        return f"영상 ID: {video['id']}\n조회수: {views}\n좋아요: {likes}\n영상 길이: {length}"
    except (KeyError, TypeError, ValueError, AttributeError):
        return READ_ERROR


get_video_details.handle_validation_error = "유튜브 영상 ID를 입력해 주세요."


def main():
    from unittest.mock import Mock, patch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="실제 API 시험 결과가 있으면 다시 호출하지 않고 표시합니다.")
    live = parser.parse_args().live
    output = OUTPUTS / "03_youtube_check.json"
    report = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {}
    results = []

    def check(case, result):
        results.append({"case": case, "result": result})
        print(f"[{len(results)}] {case}\n{result}")

    def check_videos(query):
        result = search_youtube.invoke({"query": query})
        check(f"영상 검색 ({query})", result)
        first = re.search(r"^영상 ID: ([A-Za-z0-9_-]+)$", result, re.MULTILINE)
        if first:
            check("첫 영상 상세 조회", get_video_details.invoke({"video_id": first[1]}))
            check("없는 영상 ID 조회", get_video_details.invoke({"video_id": "noVid00000A"}))

    def response(data, status=200):
        reply = Mock(status_code=status)
        reply.json.return_value = data
        return reply

    if live:
        if report.get("live"):
            print("이미 실행한 검색입니다. 추가 호출 없이 저장된 실제 결과를 표시합니다.")
            for row in report["live"]:
                check(row["case"], row["result"])
            return
        print("실제 YouTube API 호출")
        check_videos("신입 면접 자기소개")
        if len(results) < 3:
            return
        report["live"] = results
    else:
        print("저장된 응답과 모의 시험 (API 호출 없음)")
        search = json.loads((OUTPUTS / "03_youtube_search.json").read_text(encoding="utf-8"))
        video = json.loads((OUTPUTS / "03_youtube_video.json").read_text(encoding="utf-8"))
        query = {"query": "면접 준비"}
        # 실제 키와 네트워크를 모두 사용하지 않고 HTTP 응답만 바꿔 시험합니다.
        with patch(f"{__name__}._api_key"), patch.object(requests, "get") as get:
            get.side_effect = [response(search), response(video), response({"items": []})]
            check_videos(query["query"])
            check("빈 검색어", search_youtube.invoke({"query": "   "}))
            for count in (0, 6):
                check(f"검색 개수 {count}개", search_youtube.invoke({**query, "max_results": count}))

            get.side_effect = None
            get.return_value = response({"items": []})
            check("검색 결과 없음", search_youtube.invoke(query))
            with patch(f"{__name__}._api_key", return_value=None):
                check("키 누락", search_youtube.invoke(query))
            get.return_value = response({"error": {"errors": [{"reason": "quotaExceeded"}]}}, 403)
            check("할당량 초과", search_youtube.invoke(query))
            with patch.object(requests, "get", side_effect=requests.ConnectionError):
                check("연결 실패", search_youtube.invoke(query))
            item = video["items"][0]
            item["statistics"].pop("likeCount", None)
            get.return_value = response(video)
            check("좋아요 정보 누락", get_video_details.invoke({"video_id": item["id"]}))

        durations = ["PT45S", "PT15M43S", "PT1H20M30S", "PT2H"]
        check("길이 변환", "\n".join(f"{value} → {format_duration(value)}" for value in durations))
        report["offline"] = results

    OUTPUTS.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
