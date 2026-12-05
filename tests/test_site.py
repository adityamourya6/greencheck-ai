import pytest
from bs4 import BeautifulSoup

from scripts.build_site import PAGES, build, render


@pytest.mark.parametrize("company", list(PAGES))
def test_result_visible_without_javascript(company):
    page = BeautifulSoup(render(company=company), "html.parser")
    assert page.select_one("a[aria-current=page]").text == company
    assert page.select_one("#report-title").text == company
    assert page.select_one("a[href='#claims']")
    claims = page.select("article.finding")
    assert len(claims) == (3 if company == "Shell plc" else 2)
    assert claims[0].select_one("blockquote")
    assert claims[0].select_one(".sources a")["href"].startswith("https://")
    assert all(not item.find_parent("details") for item in claims)
    assert len(page.select(".gc-row")) == 2
    assert "How to read this chart" in page.select_one("figcaption").text
    assert page.select_one("#guide ol") and "Analyze passage" in page.select_one("#guide").text
    assert page.select_one("details.rubric")


def test_build_navigation_and_assets(tmp_path):
    build(tmp_path)
    for path in PAGES.values():
        page = BeautifulSoup((tmp_path / path).read_text(encoding="utf-8"), "html.parser")
        for link in page.select("a[href],link[href]"):
            href = link["href"]
            if href.startswith("#"):
                assert page.find(id=href[1:])
            elif not href.startswith("https://"):
                assert (tmp_path / href).is_file()
    assert (tmp_path / "assets/Barlow-SemiBold.ttf").stat().st_size > 0
    assert "Open GreenCheck AI" in render("https://example.streamlit.app")


def test_invalid_app_link():
    with pytest.raises(ValueError):
        render("https://example.org/fake.streamlit.app")
