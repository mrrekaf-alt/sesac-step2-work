"""2026 개봉 영화 대화 화면. 실행: uv run python -m streamlit run streamlit_app.py"""

from html import escape
import re

import streamlit as st

from movie_final import final_answer
from movie_rag import NO_ANSWER

NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB."


def make_reply(messages):
    return final_answer(messages[-1]["content"])


def render(message):
    text = escape(message["content"])
    if message["role"] == "user":
        st.markdown(f'<div class="ask notranslate" translate="no">{text}</div>', unsafe_allow_html=True)
        return
    sources = message["sources"]
    numbers = list(dict.fromkeys(int(i) for i in re.findall(r"\[(\d+)\]", text)))
    cards = ""
    if text.strip() == NO_ANSWER:
        cards = '<div class="hint">영화 제목과 함께 줄거리, 출연진, 개봉일 등을 물어보세요.</div>'
    else:
        for i in numbers:
            if 1 <= i <= len(sources):
                m = sources[i-1]
                detail = f'{m["release_date"]} 개봉  ·  {m["runtime"]}분  ·  {", ".join(m["genres"])}'
                cards += (f'<div class="ticket"><b>근거 [{i}]</b><div><strong>{escape(m["title"])}</strong>'
                          f'<small>{escape(detail)}</small></div></div>')
    st.markdown(f'<div class="reply notranslate" translate="no"><div>{text}</div>{cards}</div>', unsafe_allow_html=True)


st.set_page_config(page_title="영화 수첩 · 2026", page_icon="🎬")
st.markdown("""
<style>
.stApp, [data-testid="stBottom"]>div {background:#f6f5f0;color:#1c3232}
[data-testid="stHeader"] {background:transparent}
.stMainBlockContainer {max-width:830px;padding-top:3.4rem;padding-bottom:4rem}
.heading,.ask,.reply,.ticket,.hint {font-family:"Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
.heading {border-bottom:2px solid #144940;padding:0 0 18px;margin:0 0 6px}
.heading b {font-size:12px;font-weight:700;letter-spacing:2px;color:#a34623}
.mast-title {font-weight:800;font-size:34px;letter-spacing:-1.8px;padding:5px 0;color:#133c37}
.heading .intro {font-size:14px;color:#526460}
.ask,.reply {font-size:16px;line-height:1.65;width:fit-content;max-width:95%;padding:13px 19px;white-space:pre-line}
.ask {margin-left:auto;background:#154c43;color:white;border-radius:18px 18px 3px 18px}
.reply {background:white;border:1px solid #dfdfd9;color:#192c2b;border-radius:3px 18px 18px 18px}
.ticket {display:flex;align-items:center;gap:14px;background:#f1f6f3;border-radius:9px;
padding:10px 14px;margin-top:12px;font-size:15px;color:#18483e}
.ticket b {font-size:12px;border-right:1px dashed #90afa2;padding:7px 13px 7px 0;white-space:nowrap}
.ticket small {display:block;color:#526862;font-size:13px}
.hint {margin-top:7px;color:#884529;font-size:14px}
[data-testid="stCaptionContainer"] p {font-size:12px;color:#536663}
</style>
<div class="heading notranslate" translate="no"><b>CINEMA &nbsp; / &nbsp; 2026</b>
<div class="mast-title" role="heading" aria-level="1">영화 수첩</div>
<div class="intro">2026년 개봉작 87편을 검색합니다. 답변에 붙은 번호로 근거 영화를 확인하세요.</div></div>
""", unsafe_allow_html=True)

messages = st.session_state.setdefault("messages", [])
if not messages:
    st.markdown("**이렇게 물어보세요**")
    st.caption("줄거리로 영화 찾기　·　까마귀 떼에게 납치된 동생을 구하러 가는 영화는?")
    st.caption("인물로 영화 찾기　·　롭 새비지가 감독한 공포 영화 제목은?")
    st.caption("조건으로 영화 찾기　·　여름에 개봉한 한국어 SF 영화가 궁금해요.")
for message in messages:
    render(message)

question = st.chat_input("어떤 영화가 궁금하세요?")
if question:
    messages.append({"role": "user", "content": question})
    render(messages[-1])
    with st.spinner("영화와 근거를 찾고 있습니다."):
        answer, documents = make_reply(messages)
    messages.append({"role": "assistant", "content": answer,
                     "sources": [doc.metadata for doc in documents]})
    st.rerun()

st.markdown(f'<small class="notranslate" translate="no" style="color:#536663">{NOTICE}</small>',
            unsafe_allow_html=True)
