"""실행 명령은 uv run python -m streamlit run streamlit_app.py"""

import os
from html import escape

import streamlit as st

from step02_interview import load_env
from step04_sessions import Sessions

st.set_page_config(page_title="면접 연습실", page_icon=":material/record_voice_over:", layout="wide")

st.html("""
<style>
.stMainBlockContainer { max-width: 1020px; padding-top: 5rem; padding-bottom: 3rem; }
[data-testid="stSidebar"] { background: #f3f6f8; }
[data-testid="stSidebar"] [data-testid="stForm"] { padding:0; border:0; }
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: 1.1rem; }
[data-testid="stAppDeployButton"] { display:none; }
[data-testid="stSidebar"] button[kind="secondary"],
[data-testid="stSidebar"] button[kind="primary"] { justify-content:flex-start; text-align:left; padding:.7rem; }
[data-testid="stSidebar"] button p { white-space:pre-line; }
button[kind="primary"],button[kind="primaryFormSubmit"] { background:#08695f; border-color:#08695f; }
button[kind="primary"]:hover,button[kind="primaryFormSubmit"]:hover { background:#04584f; border-color:#04584f; }
.brand {font-size:1.32rem;font-weight:800;letter-spacing:-.04em;color:#13354a;margin-bottom:1rem;}
.brand span {background:#08695f; color:white; padding:5px 9px; border-radius:9px; margin-right:9px;}
.eyebrow { font-size:.86rem; color:#087668; font-weight:700; margin-bottom:6px; }
.heading { font-size:clamp(1.5rem,3vw,2rem); font-weight:800; line-height:1.35;
           color:#142f43; letter-spacing:-.04em; overflow-wrap:anywhere; }
.panel { background:#153749; color:#fff; border-radius:16px; padding:20px 26px; margin-top:20px;
         display:flex; align-items:center; gap:24px; flex-wrap:wrap; }
.total {font-size:2.15rem; font-weight:800; line-height:1.3; white-space:nowrap;}
.total small {font-size:1rem; font-weight:400; color:#bcd1dc;}
.panel .sub {font-size:.84rem; color:#bee1e2; font-weight:500;}
.rounds {display:flex; flex:1; min-width:210px; gap:12px;}
.round {flex:1; text-align:center; font-weight:700; font-size:1.15rem;}
.track {height:5px; margin-top:8px; background:#355569; border-radius:5px;}
.track i {display:block; background:#60ddbf; height:100%; border-radius:5px;}
.review {background:white; border:1px solid #dae4e8; border-radius:16px; padding:4px 24px;}
.item {padding:16px 0;display:grid; grid-template-columns:110px 1fr; gap:14px; line-height:1.65;
       font-size:1rem; color:#263f51; word-break:keep-all;overflow-wrap:anywhere;}
.item + .item {border-top:1px solid #e3ebed;}
.item b {font-size:.96rem;color:#09695c;}
.item:nth-child(2) b {color:#a5551e;}
@media(max-width:650px){.item{grid-template-columns:1fr;gap:5px}.panel{gap:12px}.rounds{gap:6px}}
@media(prefers-color-scheme:dark){[data-testid="stSidebar"]{background:var(--secondary-background-color)}
.brand,.heading,.eyebrow{color:var(--text-color)}}
</style>
""")


@st.cache_resource
def connect():
    return Sessions()


def send(tid, message=None):
    with st.spinner("면접 기록을 확인하고 있어요."):
        try:
            if message is None:
                db.retry_question(tid)
            else:
                db.send(tid, message)
        except Exception:
            # 서비스 오류 원문에는 인증 정보나 요청 내용이 포함될 수 있다.
            st.session_state.notice = "응답을 받지 못했어요. 마지막으로 저장된 질문과 점수를 확인하고 다시 시도해 주세요."
    st.rerun()


def sidebar():
    st.html('<div class="brand"><span>✦</span>면접 연습실</div>')
    with st.form("create"):
        company = st.text_input("회사", placeholder="예) 네이버", max_chars=60)
        job = st.text_input("직무", placeholder="예) AI 엔지니어", max_chars=80)
        if st.form_submit_button("새 세션", icon=":material/add:", type="primary", width="stretch"):
            if company.strip() and job.strip():
                st.session_state.thread_id = db.create(company, job)
                st.rerun()
            else:
                st.warning("회사와 직무를 모두 입력해 주세요.")
    items = db.list_sessions()
    st.divider()
    st.markdown(f"**저장된 면접 · {len(items)}**")
    if not items:
        st.caption("면접을 시작하면 이곳에서 이어갈 수 있어요.")
        return None
    if st.session_state.get("thread_id") not in {item["thread_id"] for item in items}:
        st.session_state.thread_id = items[0]["thread_id"]
    for item in items:
        tid = item["thread_id"]
        label = (f"{item['company']} · {item['job']}\n\n"
                 f"{item['interviewer'] or '선택 전'} · {item['completed_rounds']}/5 · "
                 f"{item['created_at'][5:16].replace('T', ' ')}")
        if st.button(label, key=tid, width="stretch",
                     type="primary" if tid == st.session_state.thread_id else "secondary"):
            st.session_state.thread_id = tid
            st.rerun()
    return st.session_state.thread_id


def header(state):
    scores = state["scores"]
    n = len(scores)
    status = "면접 완료" if n == 5 else f"{n}/5라운드 완료"
    kind = state["interviewer"] or "면접관 선택 전"
    bars = []
    for i in range(5):
        value = scores[i] if i < n else None
        bars.append(f'<div class="round"><div class="sub">{i+1}회</div>{value or "–"}'
                    f'<div class="track"><i style="width:{(value or 0)*20}%"></i></div></div>')
    st.html(f"""
        <div class="eyebrow">{escape(kind)} · {status}</div>
        <div class="heading">{escape(state['company'])} · {escape(state['job'])}</div>
        <div class="panel"><div><div class="sub">{"최종 점수" if n == 5 else "누적 점수"}</div>
        <div class="total">{sum(scores)} <small>/ 25점</small></div></div>
        <div class="rounds">{''.join(bars)}</div></div>
    """)


def history(messages):
    for message in messages:
        with st.chat_message("user" if message.type == "human" else "assistant"):
            st.markdown(message.content.replace("\n고칠 점", "\n\n고칠 점").replace("\n잘한 점", "\n\n잘한 점"))


load_env()
if not all(os.getenv(name) for name in ("UPSTAGE_API_KEY", "TIMELY_API_KEY")):
    st.warning("저장소의 .env에서 Solar와 Jev 키를 설정한 뒤 다시 시작해 주세요.")
    st.stop()

db = connect()
with st.sidebar:
    tid = sidebar()
if not tid:
    st.html('<div class="eyebrow">면접 롤플레잉</div><div class="heading">어떤 면접을 연습할까요?</div>')
    st.write("사이드바에서 회사와 직무를 입력한 뒤 **새 세션**을 눌러 주세요.")
    st.info("면접관을 선택하면 다섯 번의 질문과 피드백을 거쳐 최종 리포트를 받아요. 진행 상황은 자동으로 저장돼요.")
    st.stop()

state = db.read(tid)
header(state)
if notice := st.session_state.pop("notice", None):
    st.warning(notice)
messages = state["messages"]
if report := state["final_report"]:
    st.subheader("최종 결과 리포트")
    fields = (("strength", "강점"), ("weakness", "보완할 점"), ("next_practice", "다음 연습 과제"))
    parts = [f'<div class="item"><b>{label}</b><div>{escape(report[k])}</div></div>' for k, label in fields]
    st.html('<div class="review">' + ''.join(parts) + '</div>')
    if messages and not messages[-1].content.startswith("###"):
        st.info(messages[-1].content)
    if st.toggle("전체 대화와 라운드별 피드백", key=tid + "_history"):
        history(messages)
else:
    if not state["interviewer"]:
        st.subheader("면접관을 선택해 주세요")
        for col, kind in zip(st.columns(3), ("기술", "인성", "압박")):
            if col.button(f"{kind} 면접", width="stretch"):
                send(tid, f"{kind} 면접으로 할래")
    if messages:
        with st.container(height=380, autoscroll=True):
            history(messages)
    if state["completed_rounds"] == 5:
        if st.button("결과 리포트 다시 받기"):
            send(tid, "결과 보여 줘")
    elif state["interviewer"] and not state["current_question"]:
        if st.button("다음 질문 다시 받기"):
            send(tid)

if text := st.chat_input("답변을 입력하거나 ‘결과 보여 줘’라고 요청하세요", key=tid + "_message"):
    if text.strip():
        send(tid, text)
