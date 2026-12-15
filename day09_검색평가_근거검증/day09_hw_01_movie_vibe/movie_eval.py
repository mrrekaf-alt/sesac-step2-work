"""5·9단계의 실제 답변을 수업의 DeepEval 판사 또는 Jev 6지표로 평가합니다."""

import asyncio
import math
import os
import re
import sys
from pathlib import Path
from statistics import mean

from movie_benchmark import OUT, read, write
from movie_documents import load_movie_documents

os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eval_tools import METRIC_NAMES, SolarJudge, six_metrics, to_test_case
from jev_tools import jev_metrics
from deepeval import evaluate
from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig, ErrorConfig


limit = asyncio.Semaphore(5)


class LimitedJudge(SolarJudge):
    async def _acall(self, runnable, prompt):
        async with limit:
            return await super()._acall(runnable, prompt)


def averages(rows):
    def summary(items):
        result = {}
        for name in METRIC_NAMES:
            values = [r["metrics"][name]["score"] for r in items
                      if name in r["metrics"] and r["metrics"][name]["score"] is not None]
            result[name] = round(mean(values), 5) if values else None
        return result

    inside = [r for r in rows if r["in_doc"]]
    outside = [r for r in rows if not r["in_doc"]]
    return {
        "mean": summary(inside),
        "by_type": {t: summary([r for r in inside if r["type"] == t])
                    for t in sorted({r["type"] for r in inside})},
        "refusal": {"correct": sum(r["refusal_ok"] for r in outside), "total": len(outside)},
        "missing": sum(r["metrics"].get(n, {}).get("score") is None for r in inside for n in METRIC_NAMES),
    }


def evaluate_setting(label, mode):
    global limit
    limit = asyncio.Semaphore(5)
    rows = read(f"{label}.json")
    assert len(rows) == len(read("goldens.json"))
    filename = f"{label}_{mode}.json"
    # 완전히 같은 질문, 답, 검색 순서만 동일 평가 방식 안에서 재사용합니다.
    cache = {}
    for path in OUT.glob(f"*_{mode}.json"):
        for row in read(path.name)["rows"]:
            key = (row["input"], row["expected_output"], row["answer"], tuple(row["retrieved_ids"]))
            cache.setdefault(key, {}).update({n: v for n, v in row["metrics"].items() if v["score"] is not None})
    for row in rows:
        key = (row["input"], row["expected_output"], row["answer"], tuple(row["retrieved_ids"]))
        row["metrics"] = cache.get(key, {})
    docs = {d.metadata["id"]: d for d in load_movie_documents()}
    metrics = jev_metrics() if mode == "jev" else six_metrics(LimitedJudge())

    def save():
        info = averages(rows)
        write(filename, dict(mode=mode, setting=label, **info, rows=rows))
        print(label, mode, "남은 판정", info["missing"], flush=True)

    save()
    for _ in range(2):
        groups = {}
        for r in rows:
            if not r["in_doc"]:
                continue
            missing = tuple(n for n in METRIC_NAMES if r["metrics"].get(n, {}).get("score") is None)
            if missing:
                groups.setdefault(missing, []).append(r)
        for missing, group in groups.items():
            for start in range(0, len(group), 5):
                batch = group[start:start+5]
                cases = [to_test_case(r, re.sub(r"\[\d+\]", "", r["answer"]),
                                      [docs[i] for i in r["retrieved_ids"]]) for r in batch]
                results = evaluate(test_cases=cases, metrics=[metrics[n] for n in missing],
                                   cache_config=CacheConfig(write_cache=False, use_cache=False),
                                   async_config=AsyncConfig(max_concurrent=5),
                                   display_config=DisplayConfig(print_results=False, show_indicator=False),
                                   error_config=ErrorConfig(ignore_errors=True))
                scores = [(int(test.name), metric) for test in results.test_results
                          for metric in test.metrics_data or []]
                for key, metric in scores:
                    name = metric.name.split(" [")[0].replace("Contextual", "Context")
                    value, reason = metric.score, metric.reason
                    valid = value is not None and math.isfinite(value)
                    rows[key-1]["metrics"][name] = dict(
                        score=float(value) if valid else None,
                        reason=(reason or "Jev 확률 점수, 별도 서술 없음") if valid else "판정 실패",
                    )
                save()
                if not any(m.score is not None for _, m in scores):
                    raise RuntimeError("평가 호출에 실패했습니다. 연결 상태와 사용 한도를 확인하세요.")


if __name__ == "__main__":
    for mode in ("jev", "judge"):
        evaluate_setting("baseline", mode)
