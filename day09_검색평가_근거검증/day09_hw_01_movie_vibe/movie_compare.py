"""같은 골든셋과 6개 지표로 검색 설정을 선택하고 판사 모델로 최종 비교합니다."""

from concurrent.futures import ThreadPoolExecutor
from statistics import mean
import sys

from movie_benchmark import OUT, read, write, result
from movie_documents import load_movie_documents
from movie_eval import evaluate_setting, METRIC_NAMES
from movie_rag import answer_with_evidence, valid_citations

LABELS = {"semantic": "필터 + 의미 검색", "hybrid": "필터 + 하이브리드",
          "rerank": "필터 + 리랭킹", "both": "필터 + 하이브리드 + 리랭킹"}


def run_setting(label):
    # 미리 계산한 질의별 순위를 그대로 사용해 반복적인 모델 로딩을 줄입니다.
    gold = read("goldens.json")
    if label in ("rerank", "both"):
        ranks = read("reranking.json")["rows"]
        key = "semantic" if label == "rerank" else "hybrid"
    else:
        ranks = read("rankings.json")
        key = label
    docs = {d.metadata["id"]: d for d in load_movie_documents()}
    previous = {}
    for name in ["baseline", *LABELS]:
        if (OUT / f"{name}.json").exists():
            for row in read(f"{name}.json"):
                if valid_citations(row["answer"], len(row["retrieved_ids"])):
                    previous[row["input"], tuple(row["retrieved_ids"])] = row["answer"]

    def ask(pair):
        row, ranking = pair
        assert row["input"] == ranking["input"]
        ids = ranking[key][:3]
        selected = [docs[i] for i in ids]
        answer = previous.get((row["input"], tuple(ids)))
        if answer is None:
            answer = answer_with_evidence(row["input"], selected)
        return result(row, answer, selected)

    with ThreadPoolExecutor(max_workers=4) as pool:
        write(f"{label}.json", list(pool.map(ask, zip(gold, ranks, strict=True))))
    evaluate_setting(label, "jev")


def summary(name, mode):
    data = read(f"{name}_{mode}.json")
    if data["missing"]:
        raise ValueError(f"{name} {mode}의 누락 점수를 먼저 확인하세요.")
    rows = [r for r in data["rows"] if r["in_doc"]]
    return dict(name=name, metrics=data["mean"], average=round(mean(data["mean"].values()), 5),
                top1=sum(r["movie_id"] == r["retrieved_ids"][0] for r in rows),
                top3=sum(r["movie_id"] in r["retrieved_ids"] for r in rows),
                refusal=data["refusal"])


def finish():
    jev = [summary(name, "jev") for name in ["baseline", *LABELS]]
    # 확인 불가 문항을 우선 통과하고 여섯 지표의 동일 가중 평균이 가장 높은 설정을 채택합니다.
    winner = max(jev[1:], key=lambda x: (x["refusal"]["correct"], x["average"]))["name"]
    write("selected.json", {"setting": winner, "label": LABELS[winner]})
    print("선택", winner, flush=True)
    evaluate_setting(winner, "judge")
    judge = [summary(name, "judge") for name in ["baseline", winner]]
    write("comparison.json", {"jev": jev, "judge": judge, "selected": winner})
    baseline = read("baseline_judge.json")["rows"]
    def row_score(r):
        return mean(r["metrics"][n]["score"] for n in METRIC_NAMES)

    lowest = sorted([r for r in baseline if r["in_doc"]], key=row_score)[:3]
    write("lowest_three.json", lowest)
    tables = [read(f"{s['name']}_jev.json")["rows"] for s in jev]
    changes = []
    for group in zip(*tables, strict=True):
        if group[0]["in_doc"]:
            values = [row_score(r) for r in group]
            changes.append({"range": round(max(values)-min(values), 5), "input": group[0]["input"],
                            "results": {s["name"]: dict(score=round(value, 5), answer=r["answer"],
                                                         titles=r["titles"])
                                        for s, r, value in zip(jev, group, values)}})
    write("differences.json", sorted(changes, key=lambda item: -item["range"]))


if __name__ == "__main__":
    requested = sys.argv[1:] or list(LABELS)
    for name in requested:
        run_setting(name)
    if "both" in requested:
        finish()
