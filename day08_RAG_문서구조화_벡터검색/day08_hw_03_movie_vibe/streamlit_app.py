"""2026년 영화의 줄거리와 조건으로 작품을 찾아 추천합니다."""

import streamlit as st

from step01_tmdb import GENRES, read_json
from step04_index import DB_PATH, open_store
from step06_recommend import make_chains, recommend

NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB."


@st.cache_resource
def load_resources():
    return open_store(), read_json(GENRES), make_chains()


def make_reply(messages):
    store, genres, chains = load_resources()
    return recommend(messages[-1]["content"], store, genres, *chains)


def render_reply(reply):
    st.markdown(reply.text)
    conditions = reply.conditions
    labels = [f"검색어 {conditions.query}"]
    if conditions.genres:
        joiner = " 또는 " if conditions.genre_match == "any" else " 및 "
        labels.append(f"장르 {joiner.join(conditions.genres)}")
    if conditions.months:
        labels.append("개봉 " + ", ".join(f"{month}월" for month in conditions.months))
    if conditions.min_rating is not None:
        labels.append(f"평점 {conditions.min_rating:g} 이상")
    if conditions.max_rating is not None:
        labels.append(f"평점 {conditions.max_rating:g} 이하")
    if conditions.year is not None:
        labels.append(f"{conditions.year}년")
    st.caption("검색 조건 · " + " · ".join(labels))
    for movie in reply.movies:
        with st.container(border=True):
            st.markdown(f"**{movie['title']}**")
            st.caption(f"{movie['release_date']} · {movie['genres']} · 평점 {movie['rating']:.1f}")
            overview = movie["overview"]
            st.write(overview[:220] + ("…" if len(overview) > 220 else ""))


st.set_page_config(page_title="2026 영화 찾기", page_icon=":material/movie:")
st.title("2026 개봉 영화 찾기")
st.caption("TMDB 영화의 줄거리와 장르, 개봉 월, 평점으로 검색합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.chat_message("assistant"):
    st.markdown("보고 싶은 영화의 이야기와 조건을 입력해 보세요.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            render_reply(message["content"])
        else:
            st.markdown(message["content"])

if not GENRES.is_file() or not (DB_PATH / "chroma.sqlite3").is_file():
    st.info("영화 검색을 시작하려면 이 과제 폴더에서 step01_tmdb.py부터 step04_index.py까지 실행하세요.")
else:
    question = st.chat_input("예: 봄에 개봉한 로맨스 영화 추천해 줘")
    if question and question.strip():
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("조건에 맞는 영화를 찾고 있습니다"):
                reply = make_reply(st.session_state.messages)
            render_reply(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})

st.divider()
st.caption(f"데이터 출처 · TMDB. {NOTICE}")
