"""Build a static companion with real offline reviews and an optional hosted app link."""

import argparse
import json
import os
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

from modules.evidence import DATA, catalog
from modules.pipeline import analyze

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/adityamourya6/greencheck-ai"


def render(app_url=""):
    if app_url:
        parsed = urlsplit(app_url)
        if (
            parsed.scheme != "https"
            or not (parsed.hostname or "").endswith(".streamlit.app")
            or parsed.username
            or parsed.password
        ):
            raise ValueError(
                "STREAMLIT_APP_URL must be an HTTPS Streamlit Community Cloud app URL."
            )
        link = f'<a class="btn" href="{escape(app_url, quote=True)}">Open GreenCheck AI ↗</a>'
    else:
        link = f'<a class="btn" href="{REPO}#run-locally">Run the Streamlit app ↗</a>'
    reports = []
    for company, sample in json.loads((DATA / "examples.json").read_text(encoding="utf-8")).items():
        result = analyze(company, "text", sample)[2]
        by_id = {r.id: r for r in result.evidence}
        body = []
        for item in result.claims:
            sources = " · ".join(
                f'<a href="{escape(by_id[eid].source_url)}">{escape(eid)}</a>'
                for eid in item.evidence_ids
            )
            body.append(
                f'<div class="claim"><span class="status">{item.status} · {item.final_score:g}/100</span>'
                f"<blockquote>{escape(item.claim.original_quote)}</blockquote><p>{escape(item.reason)}</p><small>{sources}</small></div>"
            )
        reports.append(
            f"<details><summary>{escape(company)} · {result.total_claims} claims</summary>"
            f'<p class="meta">Credibility {result.overall_score:g}/100 · Coverage {result.evidence_coverage:g}% · {result.grade}</p>{"".join(body)}</details>'
        )
    source = next(r.source_url for r in catalog() if r.id == "shell_2016_scope1")
    return Template((ROOT / "site/index.html").read_text(encoding="utf-8")).substitute(
        repo=REPO,
        shell_source=source,
        app_link=link,
        reports="\n".join(reports),
        count=len(catalog()),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    (args.directory / "index.html").write_text(
        render(os.getenv("STREAMLIT_APP_URL", "")), encoding="utf-8"
    )
