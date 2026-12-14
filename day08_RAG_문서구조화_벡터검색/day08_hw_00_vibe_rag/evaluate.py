"""README 평가 문항의 검색·답변 결과를 outputs에 저장합니다."""

from dataclasses import asdict

from step01_parse import OUTPUTS, write_json
from step04_index import open_store
from step05_search import format_hits, search
from step06_answer import answer, make_answer_chain

CASES = (
    ("국민취업지원제도 Ⅰ유형에서 부양가족이 없는 참여자가 받는 구직촉진수당은 한 달에 얼마입니까?", "국민취업지원제도"),
    ("국민내일배움카드로 훈련을 받을 때 근로장려금 수급자는 훈련비를 최대 몇 퍼센트까지 지원받습니까?", "국민내일배움카드제"),
    ("창업기숙사 서울센터의 정원은 몇 명입니까?", "창업기숙사 사업"),
    ("해외일경험지원사업(WELL)으로 호주에 가면 국가별 지원금은 얼마입니까?", "해외취업 지원"),
    ("청년월세 지원으로 받을 수 있는 임대료 지원 한도는 모두 얼마입니까?", "청년월세 지원"),
)
OUT_OF_SCOPE = "수성의 공전 주기는 며칠인가요?"


if __name__ == "__main__":
    store = open_store()
    chain = make_answer_chain()
    search_report = []
    answer_report = []
    for question, section in CASES:
        search_report.append({
            "question": question,
            "section": section,
            "unfiltered": format_hits(search(store, question)),
            "filtered": format_hits(search(store, question, section=section)),
        })
        answer_report.append({"question": question, **asdict(answer(question, store, chain))})
    answer_report.append({"question": OUT_OF_SCOPE, **asdict(answer(OUT_OF_SCOPE, store, chain))})
    write_json(OUTPUTS / "05_search_evaluation.json", search_report)
    write_json(OUTPUTS / "06_answer_evaluation.json", answer_report)
    for item in answer_report:
        print(item["question"], item["text"], item["pages"], sep="\n")
