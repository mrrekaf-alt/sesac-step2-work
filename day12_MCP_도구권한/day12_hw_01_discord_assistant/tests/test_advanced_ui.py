"""Streamlit에서 새 도구의 승인 대기를 확인한다. 중복 게시와 생성을 막기 위해 거절한다."""
import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

if __name__ == "__main__":
    app = AppTest.from_file(str(HERE/"streamlit_app.py"), default_timeout=145).run()
    results = []
    for question, tool in [
        ("RAG 평가 영상 3개 찾아서 공부 채널에 올려 줘", "discord_discord_send_message"),
        ("스터디 공지 배너 이미지를 만들어 줘", "media_generate_image"),
    ]:
        app.chat_input[0].set_value(question).run()
        assert not app.exception and not app.error
        action = app.session_state["pending"][0]
        assert action["name"] == tool
        assert {"승인", "거절"} <= {b.label for b in app.button}
        next(b for b in app.button if b.label=="거절").click().run()
        assert not app.session_state["pending"]
        assert "거절" in app.session_state["messages"][-1]["content"]
        results.append(f"{question} → {tool} 승인 대기와 거절 확인")
        print(tool,"OK",flush=True)
    (HERE/"outputs/test_advanced_ui.txt").write_text("\n".join(results)+"\n",encoding="utf8")
