"""한국 공휴일·기념일 조회와 남은 날 계산. 직접 실행하면 모델 없이 시험합니다."""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import unquote
from zoneinfo import ZoneInfo

import requests
from dotenv import dotenv_values
from langchain_core.tools import tool
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
KST = ZoneInfo("Asia/Seoul")
BASE_URL = "https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService"
DATE_ERROR = "올바른 날짜를 YYYY-MM-DD 형식으로 입력해 주세요."


class SpecialDaysInput(BaseModel):
    year: int = Field(ge=1000, le=9999, description="조회할 네 자리 연도")
    month: int = Field(ge=1, le=12, description="조회할 월")
    kind: Literal["공휴일", "기념일"]


def _service_key():
    # 10일차 폴더, 내작업, 저장소 루트 순으로 가까운 곳의 값을 우선합니다.
    for folder in HERE.parents[:3]:
        key = dotenv_values(folder / ".env").get("DATA_GO_KR_KEY")
        if key and key.strip():
            return unquote(key.strip())
    return None


@tool(args_schema=SpecialDaysInput)
def get_special_days(year: int, month: int, kind: str) -> str:
    """대한민국의 지정한 연월에 쉬는 날은 '공휴일', 기념하는 날은 '기념일'로 날짜와 이름을 조회합니다."""
    key = _service_key()
    if not key:
        return "공공데이터포털 API 키(DATA_GO_KR_KEY)가 설정되지 않았습니다."

    operation = "getRestDeInfo" if kind == "공휴일" else "getAnniversaryInfo"
    params = {
        "ServiceKey": key,
        "solYear": year,
        "solMonth": f"{month:02d}",
        "_type": "json",
        "numOfRows": 100,
        "pageNo": 1,
    }
    try:
        response = requests.get(
            f"{BASE_URL}/{operation}", params=params, timeout=10, allow_redirects=False
        )
    except requests.RequestException:
        return f"{kind} 정보 서비스에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요."

    if response.status_code != 200:
        return f"{kind} 조회에 실패했습니다. 인증키와 서비스 상태를 확인해 주세요."

    try:
        data = response.json()["response"]
        if data["header"]["resultCode"] != "00":
            return f"{kind} 조회에 실패했습니다. 인증키와 서비스 상태를 확인해 주세요."

        body = data["body"]
        # 응답이 0건이면 items가 빈 문자열이고, 1건이면 item이 딕셔너리입니다.
        if body["totalCount"] == 0:
            return f"{year}년 {month}월에는 {kind}이 없습니다."
        items = body["items"]["item"]
        if isinstance(items, dict):
            items = [items]

        lines = []
        for item in items:
            day = date.fromisoformat(str(item["locdate"]))
            label = kind
            if kind == "기념일":
                label += ", 공휴일" if item["isHoliday"] == "Y" else ", 공휴일 아님"
            lines.append(f"{day} {item['dateName']} ({label})")
        return "\n".join(lines)
    except (KeyError, TypeError, ValueError):
        return f"{kind} 조회 응답을 읽지 못했습니다. 잠시 후 다시 시도해 주세요."


def _input_error(error):
    field = error.errors()[0]["loc"][0]
    if field == "month":
        return "월은 1월부터 12월까지 입력해 주세요."
    if field == "year":
        return "연도는 네 자리 숫자로 입력해 주세요."
    return "조회 종류는 '공휴일' 또는 '기념일'로 입력해 주세요."


get_special_days.handle_validation_error = _input_error


@tool
def days_until(target_date: str) -> str:
    """한국 시간 기준 오늘부터 목표 날짜(YYYY-MM-DD)까지 남은 일수를 계산합니다. 오늘은 0일입니다."""
    try:
        target = date.fromisoformat(target_date)
    except ValueError:
        return DATE_ERROR
    if target.isoformat() != target_date:
        return DATE_ERROR

    remaining = (target - datetime.now(KST).date()).days
    if remaining < 0:
        return f"{target}은 이미 지난 날짜입니다."
    if remaining == 0:
        return f"{target}은 오늘입니다. 0일 남았습니다."
    return f"{target}까지 {remaining}일 남았습니다."


days_until.handle_validation_error = DATE_ERROR


def main():
    from unittest.mock import patch

    today = datetime.now(KST).date()
    results = []

    def check(case, calendar_tool, **args):
        result = calendar_tool.invoke(args)
        results.append({"case": case, "tool": calendar_tool.name, "args": args, "result": result})
        print(f"[{len(results)}] {case}\n{result}")

    check("이번 달 공휴일", get_special_days, year=today.year, month=today.month, kind="공휴일")
    check("내년 2월 공휴일", get_special_days, year=today.year + 1, month=2, kind="공휴일")
    check("공휴일이 없는 달", get_special_days, year=2026, month=11, kind="공휴일")
    check("기념일", get_special_days, year=2026, month=12, kind="기념일")
    check("13월", get_special_days, year=2026, month=13, kind="공휴일")
    check("기독탄신일까지 남은 날", days_until, target_date="2026-12-25")
    check("지난 날짜", days_until, target_date="2026-01-01")
    check("없는 날짜", days_until, target_date="2026-02-30")
    check("오늘", days_until, target_date=today.isoformat())

    # 두 실패 사례는 실제 .env나 네트워크 설정을 바꾸지 않고 재현합니다.
    with patch(f"{__name__}._service_key", return_value=None):
        check("키 누락 (모의)", get_special_days, year=2026, month=12, kind="공휴일")
    with patch.object(requests, "get", side_effect=requests.ConnectionError):
        check("연결 실패 (모의)", get_special_days, year=2026, month=12, kind="공휴일")

    output = HERE / "outputs" / "01_calendar_check.json"
    output.parent.mkdir(exist_ok=True)
    report = {"today": today.isoformat(), "tests": results}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
