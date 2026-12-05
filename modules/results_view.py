"""Presentation of the two inventory entries supporting an emissions-change finding."""

from html import escape

from modules.evidence import calculate_change

OUTCOME = {
    "Supported": "Agrees with the source",
    "Contradicted": "Conflicts with the source",
    "Vague": "Too vague to check",
    "Unverifiable": "Insufficient comparable evidence",
}


def comparison_figure(item, by_id):
    if item.comparison_unit != "percentage points" or len(item.evidence_ids) != 2:
        return ""
    first, last = (by_id[eid] for eid in item.evidence_ids)
    change = calculate_change(first, last)
    if change is None:
        return ""
    scale, unit = (
        (1_000_000, "million tonnes")
        if max(first.value, last.value) >= 1_000_000
        else (1, "tonnes")
    )
    maximum = max(first.value, last.value)
    bars = []
    for record in (first, last):
        value = (
            f"{record.value / scale:,.4f}".rstrip("0").rstrip(".")
            if scale > 1
            else f"{record.value:,.0f}"
        )
        bars.append(
            f'<div class="gc-row"><span>{record.year}</span><div class="gc-track"><div class="gc-bar" style="width:{100 * record.value / maximum:.4f}%"></div></div><strong>{value}</strong></div>'
        )
    trend = "decrease" if change < 0 else "increase" if change > 0 else "change"
    return f'''<figure class="gc-chart">
    <h3>{escape(first.scope)} emissions</h3>
    <p class="gc-unit">{unit.capitalize()} of CO₂ equivalent · {escape(first.boundary)}</p>
    <div class="gc-bars">{"".join(bars)}</div>
    <p class="gc-change"><strong>{abs(change):.1f}% {trend}</strong> from {first.year} to {last.year}</p>
    <figcaption><b>How to read this chart</b> Both bars start at zero. Compare the later year with the first. The percentage is the change relative to the first year.</figcaption>
    <a href="{escape(first.source_url, quote=True)}">{escape(first.source_title)}</a>
    </figure>'''
