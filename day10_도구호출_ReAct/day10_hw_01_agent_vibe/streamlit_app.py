"""실행 명령은 uv run python -m streamlit run streamlit_app.py 입니다."""

import json
import re

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from openai import APIError

from step04_agent import build_agent, run_agent

VIDEO_URL = re.compile(r"^영상 주소: (https://www\.youtube\.com/watch\?v=[\w-]{11})$", re.M)


@st.cache_resource
def load_agent():
    return build_agent()


def make_reply(question, history):
    """도구 요청과 관찰을 포함한 전체 대화를 다음 질문에 사용합니다."""
    return run_agent(load_agent(), question, history)["messages"]


def show_answer(answer, calls, results):
    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        st.markdown(answer)
        for call in calls:
            result = results.get(call["id"], "결과를 받지 못했습니다.")
            if call["name"] == "search_youtube":
                for url in VIDEO_URL.findall(result):
                    with st.container(width=420):
                        st.video(url)
            with st.expander(f"사용한 도구 · {call['name']}", icon=":material/build:"):
                st.caption("인자")
                st.code(json.dumps(call["args"], ensure_ascii=False, indent=2),
                        language="json", wrap_lines=True)
                st.caption("결과")
                st.text(result)


def show_history(messages):
    # 같은 응답에서 여러 도구를 요청해도 각 요청 ID로 올바른 결과를 찾습니다.
    calls, results = [], {}
    for message in messages:
        if isinstance(message, HumanMessage):
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(message.text)
            calls, results = [], {}
        elif isinstance(message, ToolMessage):
            results[message.tool_call_id] = message.text
        elif isinstance(message, AIMessage):
            if message.tool_calls:
                calls.extend(message.tool_calls)
            else:
                show_answer(message.text, calls, results)


def main():
    st.set_page_config(page_title="내 일정과 공부 도우미", page_icon=":material/event:")
    st.session_state.setdefault("messages", [])
    title, reset = st.columns([4, 1], vertical_alignment="center")
    title.title("내 일정과 공부 도우미")
    if reset.button("새 대화", icon=":material/refresh:", help="저장한 할 일은 유지됩니다."):
        st.session_state.messages = []

    if not st.session_state.messages:
        st.caption("공휴일을 확인하고, 공부할 영상을 찾아 할 일로 등록해 보세요.")
        with st.chat_message("assistant", avatar=":material/auto_awesome:"):
            st.markdown("오늘은 어떤 준비를 할까요?")
            st.markdown(
                "- 이번 달 공휴일까지 며칠 남았어?\n"
                "- 면접 꿀팁 영상 하나만 찾아 줘.\n"
                "- 내일 할 일을 보여 줘."
            )

    show_history(st.session_state.messages)
    question = st.chat_input("일정이나 공부할 내용을 물어보세요")
    if question:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(question)
        try:
            with st.spinner("답을 준비하고 있어요."):
                messages = make_reply(question, st.session_state.messages)
        except APIError:
            st.error("Solar에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.")
        except ValueError:
            st.error("에이전트 설정을 확인해 주세요. 상위 폴더의 API 키가 필요합니다.")
        else:
            st.session_state.messages = messages
            st.rerun()


if __name__ == "__main__":
    main()
