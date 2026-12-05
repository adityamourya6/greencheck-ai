from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_dashboard_review_change_and_navigation(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    assert app.metric[0].value == "2 / 3"
    assert any(title.value == "Results for Shell plc" for title in app.header)
    app.button[0].click().run()
    assert not app.exception and app.metric[2].value == "0 / 3"
    app.text_area[0].set_value(
        "Shell reduced Scope 1 emissions by 80% in 2023 compared with 2016."
    ).run()
    assert not app.metric
    app.button[0].click().run()
    assert app.metric[2].value == "1 / 1"
    app.sidebar.radio[0].set_value("Evidence library").run()
    assert not app.exception and app.dataframe
    app.sidebar.radio[0].set_value("Scoring guide").run()
    assert not app.exception and app.table
