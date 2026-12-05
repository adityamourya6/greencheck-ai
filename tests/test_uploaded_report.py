import json

import pymupdf
import pytest

from modules.pipeline import analyze
from modules.report_tables import compare_rows
from scripts.build_site import build

HEADER = ["Relevant metrics", "2024", "2023", "Status"]


@pytest.mark.parametrize(
    "values,agrees",
    [
        (["Direct emissions", "56.1", "54.4", "Emissions increased by 3.1%"], True),
        (["Direct emissions", "56.1", "54.4", "Emissions decreased by 3.1%"], False),
        (["Direct emissions", "56.1", "54.4 Emissions increased by 3.1%", None], True),
    ],
)
def test_table_change(values, agrees):
    (result,) = compare_rows([HEADER, values], 13)
    assert result["page"] == 13 and result["baseline_year"] == 2023
    assert result["agrees_at_displayed_precision"] is agrees


@pytest.mark.parametrize(
    "row",
    [
        ["Methane", "10", "0", "Methane increased by 5%"],
        ["Methane", "10", "n/a", "Methane increased by 5%"],
        ["Methane", "10", "8", "Methane increased by 25% and fell by 5%"],
        ["Methane", "10", "8", "Methane increased by 2 percentage points"],
    ],
)
def test_ambiguous_or_incomparable_row(row):
    assert not compare_rows([HEADER, row], 1)


def test_uploaded_company_pdf():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((45, 80), "Our carbon emissions decreased by 10% in 2024.")
    _, _, result = analyze("New report company", "pdf", doc.tobytes())
    assert result.evidence_coverage == 0 and result.overall_score is None


def test_action_contract(tmp_path):
    build(tmp_path)
    schema = json.loads((tmp_path / "assets/chatgpt-action.json").read_text())
    ((path, operations),) = schema["paths"].items()
    assert set(operations) == {"get"}
    for name in operations["get"]["parameters"][0]["schema"]["enum"]:
        response = json.loads((tmp_path / path.lstrip("/").format(company=name)).read_text())
        assert response["records"] and all(
            r["company"] == response["company"] for r in response["records"]
        )


def test_select_pdf_pages_preserves_original_number():
    from modules.ingest import IngestionError, ingest_pdf

    doc = pymupdf.open()
    for text in ("Flaring emissions increased last year.", "Direct emissions decreased this year."):
        doc.new_page().insert_text((45, 80), text)
    data = doc.tobytes()
    result = ingest_pdf("Aramco", data, page_range=(2, 2))
    assert "[Page 2]" in result.clean_text and "Flaring" not in result.clean_text
    with pytest.raises(IngestionError, match="between 1 and 2"):
        ingest_pdf("Aramco", data, page_range=(2, 3))
