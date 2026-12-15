"""영화 문서 한 편씩 DeepEval에 전달하여 유형별 검수 후보를 만듭니다."""

import os
import sys
from pathlib import Path

from movie_documents import load_movie_documents

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "outputs"
sys.path.insert(0, str(HERE.parent))
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"

from eval_tools import SolarJudge, save_golden
from deepeval.synthesizer import Synthesizer
from deepeval.synthesizer.config import EvolutionConfig, FiltrationConfig, StylingConfig

# 검수용 표본은 검색 결과와 무관하게 영화 ID로 미리 고정합니다.
SAMPLES = {
    "줄거리": ("영화 제목이나 배우를 밝히지 말고 줄거리의 구체적인 단서 두 가지로 영화 제목을 묻습니다.",
              [1515392, 1400837, 791523, 687163, 1255833, 1368337, 858035, 1058424]),
    "인물": ("감독 또는 출연 배우의 이름과 극중 사건을 제시해 이 영화의 제목을 묻습니다. 정답 영화 제목을 질문에 넣지 않습니다.",
           [1137888, 1400837, 1503762, 1515392, 1402181, 1301421, 1496696, 1765072]),
    "영화 정보": ("영화 제목을 명시하고 개봉일, 상영 시간, 장르, 평점 중 두 가지를 묻습니다.",
              [1003596, 1400940, 1170608, 1437511, 969681, 1300968, 1153576, 1623160]),
    "복합 조건": ("영화 제목을 숨기고 개봉 월, 장르 또는 원어 조건과 줄거리 단서를 조합해서 영화 제목을 묻습니다.",
              [1058424, 1368337, 1562642, 1402181, 1741617, 1263337, 1423191, 1339713]),
}


def generate_candidates():
    docs = {d.metadata["id"]: d for d in load_movie_documents()}
    model = SolarJudge(model="solar-mini-4-5", fallback=None)
    candidates = []
    for kind, (instruction, ids) in SAMPLES.items():
        generator = Synthesizer(
            model=model, max_concurrent=4, async_mode=True,
            evolution_config=EvolutionConfig(num_evolutions=0),
            filtration_config=FiltrationConfig(critic_model=model, max_quality_retries=0),
            styling_config=StylingConfig(
                task="2026년 개봉 영화 질의응답. " + instruction,
                input_format="문서나 자료를 언급하지 않는 자연스러운 한국어 질문 한 개. " + instruction,
                expected_output_format="문서에 있는 사실만으로 한국어 한 문장으로 답하세요. 근거 번호는 생략합니다.",
            ),
        )
        contexts = [[docs[i].page_content] for i in ids]
        goldens = generator.generate_goldens_from_contexts(
            contexts=contexts, max_goldens_per_context=1, include_expected_output=True,
            _send_data=False,
        )
        for g in goldens:
            movie_id = ids[contexts.index(g.context)]
            candidates.append(dict(type=kind, movie_id=movie_id, title=docs[movie_id].metadata["title"],
                                   input=g.input, expected_output=g.expected_output))
        candidates.sort(key=lambda row: (list(SAMPLES).index(row["type"]), row["movie_id"]))
        save_golden(candidates, OUTPUT / "candidates.json")
        print(kind, len(goldens))


if __name__ == "__main__":
    generate_candidates()
