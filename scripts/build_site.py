"""Publish a directly linkable, fully rendered example review for each company."""

import argparse
import json
import os
from html import escape
from pathlib import Path
from shutil import copyfile, copytree
from string import Template
from urllib.parse import urlsplit

from modules.evidence import COMPANIES, DATA, catalog, get_evidence
from modules.pipeline import analyze
from modules.research import HM_2023, HM_2025
from modules.results_view import OUTCOME, comparison_figure

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/adityamourya6/greencheck-ai"
PAGES = {"Shell plc": "index.html", "Delta Air Lines": "delta.html", "H&M Group": "hm.html"}


def application_link(url):
    if not url:
        return f'<a class="primary" href="{REPO}#run-locally">Run the Streamlit app</a>'
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not (parsed.hostname or "").endswith(".streamlit.app")
        or parsed.username
        or parsed.password
    ):
        raise ValueError("STREAMLIT_APP_URL must be an HTTPS Streamlit Community Cloud app URL.")
    return f'<a class="primary" href="{escape(url, quote=True)}">Open GreenCheck AI</a>'


def finding(item, records):
    sources = []
    for eid in item.evidence_ids:
        row = records[eid]
        sources.append(
            f'<li><a href="{escape(row.source_url)}">{escape(row.source_title)}</a> — {escape(row.locator)} ({row.year})</li>'
        )
    citations = (
        '<div class="sources">Source records<ul>' + "".join(sources) + "</ul></div>"
        if sources
        else ""
    )
    brief = escape(
        f"Investigate this claim about {item.claim.company}: {item.claim.original_quote}\n"
        "Search primary datasets for supporting and conflicting figures. Check the company, scopes, "
        "boundaries, years, units and report editions. Show calculations, source URLs and unresolved differences.\n"
        + "\n".join(item.source_urls)
    )
    return f"""<article class="finding" id="claim-{escape(item.claim.id)}">
    <span class="outcome {item.status}">{OUTCOME[item.status]}</span>
    <blockquote>{escape(item.claim.original_quote)}</blockquote>
    <p>{escape(item.reason)}</p>{citations}
    <details class="chat-brief"><summary>Check this claim in my ChatGPT</summary>
    <p>Copy this research brief and paste it into your own chat.</p>
    <textarea readonly rows="5" aria-label="ChatGPT research brief">{brief}</textarea>
    <a href="https://chatgpt.com/" target="_blank" rel="noopener noreferrer">Open ChatGPT</a></details></article>"""


def render(app_url="", company="Shell plc"):
    sample = json.loads((DATA / "examples.json").read_text(encoding="utf-8"))[company]
    result = analyze(company, "text", sample)[2]
    records = {row.id: row for row in result.evidence}
    navigation = []
    for name, page in PAGES.items():
        current = ' aria-current="page"' if name == company else ""
        navigation.append(f'<a href="{page}"{current}>{escape(name)}</a>')
    counts = {
        "Supported": result.supported_count,
        "Contradicted": result.contradicted_count,
        "Vague": result.vague_count,
        "Unverifiable": result.unverifiable_count,
    }
    totals = "".join(
        f'<span class="outcome {status}">{count} {status.lower()}</span>'
        for status, count in counts.items()
        if count
    )
    figures = (comparison_figure(item, records) for item in result.claims)
    figure = next((html for html in figures if html), "")
    dimensions = "".join(
        f"<span>{label.capitalize()} <b>{v:g}/20</b></span>"
        for label, v in result.dimensions.items()
    )
    return Template((ROOT / "site/index.html").read_text(encoding="utf-8")).substitute(
        repo=REPO,
        company=escape(company),
        company_links="".join(navigation),
        figure=figure,
        app_link=application_link(app_url),
        count=len(catalog()),
        research_url=f"{REPO}/blob/main/METHODOLOGY.md",
        edition_note=(
            f'<aside class="edition-note"><h3>When two report editions disagree</h3>'
            f"<p>For 2023 versus 2019, H&amp;M originally reported a 22% Scope 3 reduction excluding use-phase emissions. "
            f"The 2025 edition lists 5,438,000 and 7,442,000 tonnes for those years, implying a 26.9% decrease. "
            f"Both figures originate with H&amp;M. Check which edition a claim uses.</p>"
            f'<a href="{HM_2023}#page=42">Original report</a> · <a href="{HM_2025}#page=41">Later inventory</a></aside>'
            if company == "H&M Group"
            else ""
        ),
        totals=totals,
        coverage=f"{result.evidence_coverage:g}%",
        covered=result.supported_count + result.contradicted_count,
        total=result.total_claims,
        score=f"{result.overall_score:g}",
        penalty=f"{result.contradiction_penalty:g}",
        cap=f"{result.final_cap:g}",
        dimensions=f'<div class="dimensions">{dimensions}</div>',
        claims="".join(finding(item, records) for item in result.claims),
    )


def build(directory, app_url=""):
    directory.mkdir(parents=True, exist_ok=True)
    copytree(ROOT / "site/assets", directory / "assets", dirs_exist_ok=True)
    copyfile(ROOT / "site/chatgpt.html", directory / "chatgpt.html")
    folder = directory / "catalog"
    folder.mkdir(exist_ok=True)
    for slug, aliases in COMPANIES.items():
        rows = [record.model_dump() for record in get_evidence(slug)]
        (folder / f"{slug}.json").write_text(
            json.dumps({"company": aliases[0], "records": rows}), encoding="utf8"
        )
    for company, filename in PAGES.items():
        (directory / filename).write_text(render(app_url, company), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    build(args.directory, os.getenv("STREAMLIT_APP_URL", ""))
