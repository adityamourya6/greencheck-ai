import pytest

from scripts.build_site import render


def test_static_reports_and_links():
    page = render()
    assert page.count("<details>") == 3
    assert "shell_2016_scope1" in page and "Run the Streamlit app" in page
    assert "Open GreenCheck AI" in render("https://example.streamlit.app")


def test_invalid_app_link():
    with pytest.raises(ValueError):
        render("https://example.org/fake.streamlit.app")
