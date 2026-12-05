"""Check relative changes only in tables with two explicit year columns and a status column."""

import re

YEAR = re.compile(r"(?:19|20)\d{2}")
NUMBER = re.compile(r"^(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?=\s|$)")
CHANGE = re.compile(r"\b(increased|rose|decreased|fell|reduced) by (\d+(?:\.\d+)?)%", re.IGNORECASE)


def compare_rows(rows, page):
    checks = []
    columns = None
    for row in rows:
        cells = [" ".join((value or "").split()) for value in row]
        years = [(i, int(v)) for i, v in enumerate(cells) if YEAR.fullmatch(v)]
        if years:
            columns = None
            if len(years) == 2 and len({v for _, v in years}) == 2 and "Status" in cells:
                metric = next(
                    (i for i, v in enumerate(cells) if v.lower() in {"metric", "relevant metrics"}),
                    None,
                )
                if metric is not None:
                    columns = (sorted(years, key=lambda y: y[1]), metric, cells.index("Status"))
            continue
        if columns is None:
            continue
        years, metric, status = columns
        if max(metric, status, *(i for i, _ in years)) >= len(cells) or not cells[metric]:
            continue
        matches = [NUMBER.match(cells[i]) for i, _ in years]
        # Some PDF readers merge the status cell into its immediate left neighbor.
        narrative = cells[status] or (
            cells[status - 1] if status and status - 1 in {i for i, _ in years} else ""
        )
        changes = CHANGE.findall(narrative)
        if not all(matches) or len(changes) != 1:
            continue
        baseline, later = [float(m[1].replace(",", "")) for m in matches]
        if baseline <= 0:
            continue
        direction, magnitude = changes[0]
        reported = float(magnitude) * (1 if direction.lower() in {"increased", "rose"} else -1)
        computed = 100 * (later - baseline) / baseline
        digits = len(magnitude.partition(".")[2])
        checks.append(
            {
                "page": page,
                "metric": cells[metric],
                "baseline_year": years[0][1],
                "baseline": baseline,
                "reporting_year": years[1][1],
                "later": later,
                "reported_percent": reported,
                "calculated_percent": round(computed, 4),
                "agrees_at_displayed_precision": abs(reported - computed)
                <= 0.5 * 10**-digits + 1e-10,
            }
        )
    return checks
