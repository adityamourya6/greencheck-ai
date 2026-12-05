import pytest

from modules.evidence import calculate_change, catalog, find_company, get_evidence


def test_catalog_integrity():
    records = catalog()
    assert len(records) == len({r.id for r in records}) == 44
    for r in records:
        assert r.source_url.startswith("https://") and r.locator and r.publisher and r.accessed
        if r.kind == "inventory":
            assert r.value > 0 and r.unit == "tCO2e"


def test_company_aliases():
    assert find_company(" H&m ")["name"] == "H&M Group"
    assert get_evidence("Unknown") == []
    assert get_evidence("Shell") == get_evidence("Shell plc")


def test_change_and_edition():
    shell = {r.id: r for r in get_evidence("Shell")}
    start, end = shell["shell_2016_scope1"], shell["shell_2023_scope1"]
    assert calculate_change(start, end) == pytest.approx(-30.55556, abs=0.00001)
    for change in (
        {"unit": "kg"},
        {"boundary": "Worldwide"},
        {"source_url": "https://example.org"},
        {"company": "Delta"},
        {"scope": "Scope 2"},
    ):
        assert calculate_change(start, end.model_copy(update=change)) is None
    assert calculate_change(start.model_copy(update={"value": 0}), end) is None
