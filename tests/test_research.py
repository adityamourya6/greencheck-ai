from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest

from modules.pipeline import analyze
from modules.research import Observation, Reading, ResearchError, conclusion, research_claim

CLAIM = "Delta reduced Scope 1 emissions by about 4% in 2023 compared with 2019."
TEXT = "Consolidated Delta Scope 1 emissions in tonnes CO2e. 2019: 100 tonnes CO2e. 2023: 104 tonnes CO2e."
URL = "https://example.org/inventory"


def reading():
    return Reading(
        source_type="regulatory filing",
        source_edition="2024",
        relationship="unknown",
        same_company_metric_period_boundary=True,
        basis_quote="Consolidated Delta Scope 1 emissions",
        interpretation="supports",
        reason="Example data.",
        observations=[
            Observation(
                kind="inventory",
                metric="scope1",
                year=y,
                baseline_year=None,
                number=str(n),
                unit="tCO2e",
                scope="Scope 1",
                boundary="Consolidated Delta",
                value_quote=f"{y}: {n} tonnes CO2e",
                year_quote=f"{y}: {n}",
                unit_quote="tonnes CO2e",
            )
            for y, n in [(2019, 100), (2023, 104)]
        ],
    )


def mock_search(client):
    ref = NS(type="url_citation", url=URL, title="Test filing")
    client.responses.create.return_value = NS(
        status="completed",
        output=[
            NS(type="web_search_call", status="completed"),
            NS(type="message", content=[NS(annotations=[ref, ref])]),
        ],
    )


@pytest.mark.parametrize(
    "issue",
    [
        "none",
        "unsupported quote",
        "unmatched number",
        "wrong year",
        "wrong scope",
        "wrong unit",
        "different boundary",
        "no fetch",
        "mixed series",
    ],
)
def test_external_data_reconciliation(monkeypatch, issue):
    item = analyze("Delta", "text", CLAIM)[2].claims[0]
    assert item.status == "Supported"
    client = Mock()
    mock_search(client)

    def fetch(url, quote):
        if issue == "no fetch":
            raise ValueError()
        return url, {"Page 1": TEXT}

    monkeypatch.setattr("modules.research.excerpt", fetch)
    draft = reading()
    if issue == "unsupported quote":
        draft.basis_quote = "Forged excerpt"
    if issue == "unmatched number":
        draft.observations[0].number = "999"
    if issue == "wrong year":
        draft.observations[0].year = 2018
    if issue == "wrong scope":
        draft.observations[0].scope = "Scope 3"
    if issue == "wrong unit":
        draft.observations[0].unit = "MtCO2e"
    if issue == "different boundary":
        draft.same_company_metric_period_boundary = False
    if issue == "mixed series":
        draft.observations[0].boundary = "Domestic only"
    client.responses.parse.return_value = NS(status="completed", output_parsed=draft)
    report = research_claim(client, item)
    assert len(report["sources"]) == 1
    if issue == "none":
        assert report["finding"].startswith("Sources disagree")
        assert report["sources"][0]["status"] == "Contradicted"
        assert (
            "opposite" in report["sources"][0]["reason"]
            or "direction" in report["sources"][0]["reason"]
        )
    else:
        assert report["finding"] == "No comparable external finding established."
    assert client.responses.create.call_args.kwargs["store"] is False


def test_model_text_without_search_is_insufficient():
    item = analyze("Delta", "text", CLAIM)[2].claims[0]
    client = Mock()
    client.responses.create.return_value = NS(status="completed", output=[])
    with pytest.raises(ResearchError):
        research_claim(client, item)


def test_insufficient_consensus():
    assert conclusion(["Vague", "Unverifiable"]).startswith("Insufficient")


def test_editions_use_original_table(monkeypatch):
    from modules import research

    monkeypatch.setattr(research, "download_website", lambda url, research: (b"fixture", url))
    old = "Our absolute scope 3 GHG emissions (excluding use-phase emissions) decreased by 22 percent compared to our 2019 baseline."
    new = "2025 2024 2023 2019 Total Scope 3 emissions under our science based target (excluding use-phase emissions)1 (tCO2e) 4,865,000 5,628,000 5,438,000 7,442,000"
    monkeypatch.setattr(research, "page_text", lambda body, page: old if page == 42 else new)
    result = research.edition_comparison()
    assert result["earlier_pct"] == -22 and round(result["later_pct"], 2) == -26.93
    monkeypatch.setattr(research, "page_text", lambda body, page: "Page moved")
    with pytest.raises(ResearchError):
        research.edition_comparison()
