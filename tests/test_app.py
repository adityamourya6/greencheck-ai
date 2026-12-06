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


def test_website_with_openai_enabled(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock

    client = Mock()
    factory = Mock(return_value=client)
    monkeypatch.setattr("modules.ai.create_client", factory)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    quote = "Shell reduced Scope 1 emissions by about 31% in 2023 compared with 2016."
    monkeypatch.setattr(
        "modules.ingest.download_website", lambda url: (f"<p>{quote}</p>".encode(), url)
    )
    from modules.extract import extract_with_rules

    client.responses.parse.return_value = SimpleNamespace(
        status="completed", output_parsed=SimpleNamespace(claims=extract_with_rules(quote))
    )
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.radio(key="input_source").set_value("Website").run()
    next(w for w in app.text_input if w.label == "Public webpage URL").set_value(
        "https://example.org/report"
    ).run()
    next(w for w in app.checkbox if "Use AI mode" in w.label).check().run()
    next(w for w in app.button if w.label == "Analyze passage").click().run()
    assert not app.exception and app.metric[0].value == "1 / 1"
    factory.assert_called_once_with("test-only", provider="OpenAI", model=None, base_url=None)
    client.responses.parse.assert_called()


def test_pdf_under_default_shell_requires_report_company():
    import pymupdf

    with pymupdf.open() as doc:
        doc.new_page().insert_text((40, 80), "NIKE reduced its carbon emissions by 10% in 2025.")
        pdf = doc.tobytes()
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.radio(key="input_source").set_value("PDF").run()
    app.file_uploader[0].set_value(("NIKE.pdf", pdf, "application/pdf")).run()
    assert not app.exception
    assert not any(w.label == "Analyze passage" for w in app.button)
    next(w for w in app.text_input if w.label == "Company named in this PDF").set_value(
        "NIKE"
    ).run()
    next(w for w in app.button if w.label == "Analyze passage").click().run()
    assert not app.exception and any(w.value == "Results for NIKE" for w in app.header)
    assert any("0 from AI and 1 from offline rules" in w.value for w in app.caption)
