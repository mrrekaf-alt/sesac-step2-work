"""청년 복지 안내서 검색과 쪽 근거를 보여 주는 대화 화면입니다."""

import streamlit as st

from step04_index import DB_PATH, open_store
from step06_answer import answer, make_answer_chain

ROMAN_DIGITS = str.maketrans({"Ⅰ": "I", "Ⅱ": "II"})


@st.cache_resource
def load_resources():
    return open_store(), make_answer_chain()


def make_reply(messages):
    store, chain = load_resources()
    return answer(messages[-1]["content"], store, chain).formatted()


st.set_page_config(page_title="청년 복지 안내", page_icon=":material/chat:")
st.title("청년 복지서비스 안내")
st.caption("2026 청년층 복지서비스 안내서 · 답변에 안내서 원본 쪽 번호를 표시합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.chat_message("assistant"):
    st.markdown("청년 고용·주거 지원에서 궁금한 점을 물어보세요.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"].translate(ROMAN_DIGITS))

if not (DB_PATH / "chroma.sqlite3").is_file():
    st.info("먼저 이 과제 폴더에서 step01_parse.py, step02_chunk.py, step04_index.py를 실행하세요.")
else:
    question = st.chat_input("예: 청년월세 지원은 얼마까지 받을 수 있어?")
    if question and question.strip():
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question.translate(ROMAN_DIGITS))
        with st.chat_message("assistant"):
            with st.spinner("안내서에서 근거를 찾고 있습니다"):
                reply = make_reply(st.session_state.messages)
            st.markdown(reply.translate(ROMAN_DIGITS))
        st.session_state.messages.append({"role": "assistant", "content": reply})
