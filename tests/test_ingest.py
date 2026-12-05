import pymupdf
import pytest

from modules.ingest import IngestionError, extract_html_text, ingest, validate_url


def pdf_bytes():
    with pymupdf.open() as doc:
        doc.new_page().insert_text(
            (50, 75), "Shell reduced Scope 1 emissions by about 31% in 2023 compared with 2016."
        )
        return doc.tobytes()


def test_pdf_to_page():
    d = ingest("Shell", "pdf", pdf_bytes(), "report.pdf")
    assert d.page_count == 1 and "[Page 1]" in d.clean_text and d.source_name == "report.pdf"


@pytest.mark.parametrize(
    "source,value", [("text", ""), ("text", "2" * 90), ("pdf", b"broken"), ("file", "anything")]
)
def test_bad_inputs(source, value):
    with pytest.raises(IngestionError):
        ingest("Shell", source, value)


@pytest.mark.parametrize(
    "url",
    [
        "file:///private",
        "https://user:pass@example.com",
        "http://127.0.0.1",
        "http://[::1]",
        "http://127.0.0.1:9000",
    ],
)
def test_url_policy(url):
    with pytest.raises(IngestionError):
        validate_url(url)


def test_webpage_to_document(monkeypatch):
    html = b"<title>Inventory</title><main><p>Our absolute emissions declined last year.</p></main><footer>noise</footer>"
    monkeypatch.setattr("modules.ingest.download_website", lambda url: (html, url))
    d = ingest("Shell", "url", "example.com")
    assert d.source_url == "https://example.com" and d.source_name == "Inventory"
    assert "noise" not in d.clean_text
    assert extract_html_text(html)[0] == "Inventory"
