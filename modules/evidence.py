"""Load the versioned, offline evidence catalog. Join facts to their original publication."""

import csv
import json
from functools import lru_cache
from pathlib import Path

from modules.schemas import Evidence

DATA = Path(__file__).resolve().parents[1] / "data"
COMPANIES = {
    "delta": ("Delta Air Lines", "Delta", "Delta Airlines"),
    "shell": ("Shell plc", "Shell"),
    "hm": ("H&M Group", "H&M", "Hennes & Mauritz"),
}


def find_company(name):
    for key, names in COMPANIES.items():
        if name.strip().casefold() in {item.casefold() for item in (key, *names)}:
            return {"id": key, "name": names[0]}
    return None


@lru_cache(maxsize=1)
def catalog():
    sources = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
    records = []
    with (DATA / "evidence.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source = sources[row.pop("source")]
            row["company"] = COMPANIES[row["company"]][0]
            records.append(
                Evidence(
                    **{
                        k: v or None if k in ("value", "precision", "baseline_year") else v
                        for k, v in row.items()
                    },
                    publisher=source["publisher"],
                    source_title=source["title"],
                    source_url=source["url"],
                    accessed=source["accessed"],
                )
            )
    if len(records) != len({row.id for row in records}):
        raise ValueError("Duplicate evidence IDs in catalog.")
    return tuple(records)


def get_evidence(company):
    match = find_company(company)
    return [r for r in catalog() if match and r.company == match["name"]]


def value_range(record):
    """Display-rounding envelope; it does not quantify measurement uncertainty."""
    half = (record.precision or 0) / 2
    return max(0, record.value - half), record.value + half


def calculate_change(start, end):
    if start.kind != "inventory" or end.kind != "inventory" or start.year >= end.year:
        return None
    fields = ("company", "metric", "unit", "scope", "boundary", "source_url")
    if any(getattr(start, f) != getattr(end, f) for f in fields):
        return None
    if not start.value or end.value is None:
        return None
    return 100 * (end.value - start.value) / start.value


def change_range(start, end):
    """Smallest and largest percentage change the rounded endpoints allow."""
    s_lo, s_hi = value_range(start)
    e_lo, e_hi = value_range(end)
    if s_lo <= 0:
        return None
    return 100 * (e_lo - s_hi) / s_hi, 100 * (e_hi - s_lo) / s_lo
