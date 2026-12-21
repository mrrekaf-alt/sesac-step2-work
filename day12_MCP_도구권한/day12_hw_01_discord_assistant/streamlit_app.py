"""Streamlit 대화 화면 기본 예시: Solar 가 미니 비서로 대화합니다. 5단계에서 답을 만드는 자리에 4단계 그래프를 연결하고, 승인과 거절 버튼을 둡니다.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import os
from pathlib import Path

import streamlit as st
from dotenv import dotenv_values
from langchain_upstage import ChatUpstage

HERE = Path(__file__).resolve().parent  # 이 과제 폴더. 실행한 위치가 아니라 이 파일 위치를 기준으로 삼습니다


def load_env():
    """이 폴더에서 위로 올라가며 .env 와 pyproject.toml 이 함께 있는 저장소 맨 위 폴더를 찾아 그 .env 를 환경 변수로 둡니다. 없으면 가장 가까운 위쪽 .env 를 읽습니다."""
    folders = [HERE, *HERE.parents]  # 이 폴더부터 맨 위 폴더까지
    tops = [folder for folder in folders if (folder / ".env").is_file() and (folder / "pyproject.toml").is_file()]  # 저장소 맨 위
    nearest = [folder for folder in folders if (folder / ".env").is_file()]  # 맨 위를 못 찾으면 가장 가까운 위쪽 .env
    for folder in (tops or nearest)[:1]:  # 찾은 폴더 하나의 .env 만 읽습니다
        for key, value in dotenv_values(folder / ".env").items():  # 키 이름과 값(UPSTAGE_API_KEY 등)
            if value:  # 빈 값은 쓰지 않습니다
                os.environ[key] = value


load_env()

SYSTEM_PROMPT = "너는 스터디 디스코드 서버와 내 할 일을 돕는 미니 비서다. 한국어 두세 문장으로 답한다."


@st.cache_resource  # 앱이 켜져 있는 동안 한 번만 실행해 모델을 다시 만들지 않습니다
def load_llm():
    """대화에 쓸 Solar 모델을 만듭니다."""
    return ChatUpstage(model="solar-mini-4-5",                # 답을 만들 채팅 모델 이름
                       base_url="https://api.upstage.ai/v1")  # 수업에서 쓰는 주소


def make_reply(messages):
    """대화 기록을 받아 비서의 답을 돌려줍니다."""
    # TODO 5단계: 아래 두 줄 대신 4단계 그래프를 부릅니다
    # 시스템 지시 뒤에 지난 대화를 잇습니다
    return run_turn(question=messages[-1]["content"])  # Solar 의 답 글


st.set_page_config(page_title="디스코드 미니 비서",          # 브라우저 탭에 보이는 제목
                   page_icon=":material/forum:")          # 브라우저 탭에 보이는 아이콘
st.title("디스코드 미니 비서")  # 화면 맨 위 제목
st.caption("지금은 Solar 가 그래프와 MCP 도구 없이 답합니다. 내 할 일과 디스코드 채널을 모르고, 알림을 보내지 못합니다.")

if not os.getenv("UPSTAGE_API_KEY"):  # 값을 화면에 보이지 않고 있는지만 확인합니다
    st.warning("저장소 맨 위 .env 에 UPSTAGE_API_KEY 를 적고 앱을 다시 켭니다.")
    st.stop()
later = [name for name in ("TIMELY_API_KEY", "DATA_GO_KR_KEY", "YOUTUBE_API_KEY", "DISCORD_TOKEN", "DISCORD_ALERT_CHANNEL_ID") if not os.getenv(name)]  # 그래프와 MCP 서버를 연결하면 쓰는 키
if later:
    st.info(f"저장소 맨 위 .env 에 아직 {', '.join(later)} 가 없습니다. 준비 절과 2단계를 마치면 적습니다.")

# TODO 5단계: 사이드바(st.sidebar)에 "새 대화" 버튼을 둡니다
from uuid import uuid4

from chat_session import ChatSession


@st.cache_resource(scope="session", on_release=lambda session: session.close())
def connect():
    return ChatSession(load_llm())


def run_turn(**kwargs):
    try:
        return connect().ask(st.session_state.thread_id, **kwargs)
    except Exception as error:
        # 예외 원문에 외부 API의 요청 정보가 들어갈 수 있습니다.
        connect.clear()
        st.session_state.pop("in_progress", None)
        st.error(f"요청을 마치지 못했습니다 ({type(error).__name__}). 연결과 설정을 확인해 주세요.")
        st.stop()


busy = "in_progress" in st.session_state
if st.sidebar.button("새 대화", icon=":material/add_comment:", width="stretch", disabled=busy) or "thread_id" not in st.session_state:
    st.session_state.thread_id = uuid4().hex
    st.session_state.messages = []
    st.session_state.pending = []

st.sidebar.markdown("#### 실행 권한")
st.sidebar.write("할 일 변경과 일반 채널 전송은 먼저 승인을 받습니다.")
st.sidebar.write("공부 채널을 요약하면 읽은 글에 👀를 남깁니다.")
st.sidebar.caption("대화 번호 " + st.session_state.thread_id[:8])
st.html("""
<style>
/* 기존 예시 안내 대신 연결된 비서의 기능을 표시합니다. */
.stMainBlockContainer .stElementContainer:has([data-testid="stCaptionContainer"]) {display: none}
.stMainBlockContainer {padding-top: 4rem; max-width: 50rem}
.stMainBlockContainer h1 {font-size: 2rem; letter-spacing: -.04em}
.stMainBlockContainer h3 {font-size: 1.2rem}
.stMainBlockContainer [data-testid="stChatMessage"] {border-radius: 14px}
</style>
""")
st.markdown("**할 일과 일정**　·　**채널 요약**　·　**영상 검색**　·　**이미지 만들기**")
st.sidebar.write("이미지는 생성 전에 확인합니다. 공부 채널에 올릴 때 전송도 확인합니다.")

if "messages" not in st.session_state:  # 처음 열 때만 빈 대화 기록을 만듭니다
    st.session_state.messages = []  # 대화 기록. role 은 user 또는 assistant 입니다

with st.chat_message("assistant"):  # 말풍선을 쓰는 쪽. assistant 는 비서, user 는 나입니다
    st.markdown("할 일과 일정, 디스코드 채널에 대해 말로 부탁합니다.")

for message in st.session_state.messages:  # 화면이 다시 그려질 때 지난 대화를 다시 보입니다
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# TODO 5단계: 그래프가 승인 후 실행 도구 앞에서 멈추면 도구 이름과 인자, 승인과 거절 버튼을 보이고 누른 결정으로 이어 갑니다
import re
for entry in reversed(st.session_state.messages):
    match = re.search(r"outputs/(study-banner(?:-\d+)?\.png)", entry["content"])
    if entry["role"] == "assistant" and match:
        path = HERE / "outputs" / match[1]
        if path.is_file():
            st.image(str(path))
        break
if st.session_state.pending and not busy:
    with st.container(border=True):
        st.subheader("실행 전 확인")
        for action in st.session_state.pending:
            st.code(action["name"], language=None)
            st.json(action["args"])
        count = len(st.session_state.pending)
        if count > 1:
            st.write(f"아래 결정은 위 요청 {count}개에 모두 적용됩니다.")
        left, right = st.columns(2)
        approve = left.button("승인", type="primary", width="stretch")
        reject = right.button("거절", width="stretch")
    if approve or reject:
        st.session_state.in_progress = [approve] * count
        st.rerun()
    st.stop()

question = st.chat_input("예: 오늘 할 일 추천해 줘", disabled=busy)  # 입력 칸에 흐리게 보이는 안내 글
if question and not busy:
    st.session_state.messages.append({"role": "user", "content": question})  # 내 말을 대화 기록에 더합니다
    st.session_state.in_progress = None
    st.rerun()  # 내 말 말풍선

if busy:
    with st.chat_message("assistant"):
        with st.spinner("답을 만들고 있습니다"):  # 답을 기다리는 동안 도는 표시
            decisions = st.session_state.in_progress
            if decisions is None:
                result = make_reply(st.session_state.messages)
            else:
                result = run_turn(decisions=decisions)
    del st.session_state.in_progress
    st.session_state.pending = result.get("pending", [])
    if "reply" in result:
        reply = result["reply"]  # 답 말풍선
        st.session_state.messages.append({"role": "assistant", "content": reply})  # 답도 기록에 더해 다음 화면에 다시 보입니다
    st.rerun()
