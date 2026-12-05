"""Streamlit entry point for local use and Community Cloud."""

import json
import os

import streamlit as st

from modules.evidence import DATA, get_evidence
from modules.extract import create_client
from modules.ingest import IngestionError
from modules.pipeline import analyze
from modules.score import ScoringError

st.set_page_config(page_title="GreenCheck AI · Claim review", page_icon="🌿", layout="wide")
examples = json.loads((DATA / "examples.json").read_text(encoding="utf-8"))
st.sidebar.title("GreenCheck AI")
view = st.sidebar.radio("Workspace", ["Claim review", "Evidence library", "Scoring guide"])
company = st.sidebar.selectbox("Company", list(examples))
records = get_evidence(company)
st.sidebar.caption(f"{len(records)} evidence records · Corporate disclosures")
st.sidebar.divider()
st.sidebar.caption(
    "Analysis applies to the submitted passage. Source editions and reporting boundaries appear with each citation."
)


def library():
    st.title("Evidence library")
    st.write(f"Inspect the disclosures used to assess {company}.")
    kinds = st.multiselect(
        "Record type",
        ["inventory", "target", "disclosure"],
        default=["inventory", "target", "disclosure"],
    )
    rows = [r for r in records if r.kind in kinds]
    st.dataframe(
        [
            {
                "ID": r.id,
                "Year": r.year,
                "Type": r.kind,
                "Metric": r.metric,
                "Value": r.value,
                "Unit": r.unit,
                "Boundary": r.boundary,
                "Location": r.locator,
                "Source": r.source_url,
            }
            for r in rows
        ],
        hide_index=True,
        column_config={"Source": st.column_config.LinkColumn("Publication")},
    )
    st.caption(
        "Inventory values use metric tonnes of CO₂ equivalent. Targets retain their stated units."
    )
    for title, url in dict.fromkeys((r.source_title, r.source_url) for r in rows):
        st.markdown(f"[{title}]({url})")


def guide():
    st.title("Scoring guide")
    st.write("Each claim can earn 20 points in each of five dimensions.")
    st.table(
        {
            "Dimension": [
                "Evidence",
                "Specificity",
                "Consistency",
                "Completeness",
                "Verifiability",
            ],
            "What earns points": [
                "Relevant citations and comparable measurements",
                "Metric, unit, amount, dates and scope",
                "Agreement with comparable records",
                "Boundary, measurement basis, qualifications and period",
                "Traceable sources, reproducible checks and documented assurance",
            ],
        }
    )
    st.write(
        "The passage score averages capped claim scores, then deducts up to 15 points in proportion to the contradiction rate. Coverage counts Supported and Contradicted claims."
    )
    st.write(
        "Individual caps are 39 for Vague or Contradicted and 59 for Unverifiable. Any contradiction caps a passage at 79. Contradiction rates of 25% and 50% tighten that cap to 59 and 39. Coverage below 50% and 25% applies the same two caps."
    )
    st.write(
        "Grades start at 80 for Credible, 60 for Mixed and 40 for Weak. Below 40, the presence of a contradiction determines the risk label. Coverage below 25% always gives Insufficient Evidence."
    )
    st.caption(
        "This is a screening rubric. The score measures the submitted claims against a finite catalog of company disclosures. Corporate reporting alone does not establish independent assurance or intent."
    )


def display(document, extraction, result):
    st.divider()
    st.caption(f"PASSAGE REVIEW   /   {result.company.upper()}")
    st.header(result.grade)
    cards = st.columns(3)
    cards[0].metric("Credibility", f"{result.overall_score:g} / 100")
    cards[1].metric("Evidence coverage", f"{result.evidence_coverage:g}%")
    cards[2].metric("Contradicted claims", f"{result.contradicted_count} / {result.total_claims}")
    st.caption(
        f"{document.word_count} input words · {extraction.extraction_mode} extraction · {result.risk_level}"
    )
    for warning in result.warnings:
        st.warning(warning)
    details, scoring = st.tabs(["Claim findings", "Score calculation"])
    by_id = {r.id: r for r in result.evidence}
    with details:
        for item in result.claims:
            with st.expander(
                f"{item.claim.id}   ·   {item.status}   ·   {item.final_score:g}/100", expanded=True
            ):
                st.text(item.claim.original_quote)
                st.text(item.reason)
                location = f"Page {item.claim.source_page} · " if item.claim.source_page else ""
                st.caption(
                    f"{location}Chunk {item.claim.source_chunk} · {item.verification_method.replace('_', ' ')}"
                )
                for eid in item.evidence_ids:
                    row = by_id[eid]
                    st.markdown(f"[{row.source_title}]({row.source_url}) · {row.locator} · `{eid}`")
                st.caption(
                    "  ·  ".join(
                        f"{name.capitalize()} {points}/20"
                        for name, points in item.scores.model_dump().items()
                    )
                )
                with st.popover("Point breakdown"):
                    for key, reason in item.score_explanations.items():
                        st.write(f"**{key.capitalize()}** — {reason}")
    with scoring:
        for name, value in result.dimensions.items():
            st.progress(value / 20, text=f"{name.capitalize()}   ·   {value:g} / 20")
        st.write(
            f"Average capped claim score {result.average_claim_score:g}, less {result.contradiction_penalty:g} contradiction points, subject to a ceiling of {result.final_cap:g}."
        )
        for rule in result.applied_rules:
            st.write(rule)
    payload = {
        "source": {
            "type": document.source_type,
            "name": document.source_name,
            "url": document.source_url,
        },
        "extraction_mode": extraction.extraction_mode,
        **result.model_dump(),
    }
    st.download_button(
        "Download assessment JSON",
        data=json.dumps(payload, indent=2, ensure_ascii=False),
        file_name="greencheck-assessment.json",
        mime="application/json",
    )


def review():
    st.title("Environmental claim review")
    st.write(
        "Check a passage against published emissions inventories and climate targets. Open each finding to trace the figures behind it."
    )
    source = st.radio("Input", ["Example", "Text", "PDF", "Website"], horizontal=True)
    filename = "document.pdf"
    if source == "Example":
        st.caption("Illustrative wording written for this tool. Edit a number to compare outcomes.")
        content = st.text_area("Passage", examples[company], key=f"example-{company}", height=145)
    elif source == "Text":
        content = st.text_area(
            "Passage",
            placeholder="Paste the claim with its original dates and qualifications.",
            height=145,
        )
    elif source == "PDF":
        upload = st.file_uploader("Searchable PDF", type=["pdf"])
        content = upload.getvalue() if upload else b""
        filename = upload.name if upload else filename
    else:
        content = st.text_input("Public webpage URL", placeholder="https://…")
    key = os.getenv("OPENAI_API_KEY")
    live = st.checkbox(
        "Use GPT for extraction and contextual verification",
        disabled=not key,
        help="Sends the selected text and relevant evidence to OpenAI. Offline rules run by default.",
    )
    if not key:
        st.caption("Offline mode is available without an API key.")
    if st.button("Analyze passage", type="primary"):
        st.session_state.pop("review_result", None)
        try:
            with st.spinner("Checking claims against the evidence library…"):
                result = analyze(
                    company,
                    {"Example": "text", "Text": "text", "Website": "url", "PDF": "pdf"}[source],
                    content,
                    filename,
                    create_client(key) if live else None,
                )
            st.session_state.review_result = (company, source, filename, content, live, result)
        except (IngestionError, ScoringError) as error:
            st.error(str(error))
    saved = st.session_state.get("review_result")
    if saved and saved[:5] == (company, source, filename, content, live):
        display(*saved[5])


if view == "Claim review":
    review()
elif view == "Evidence library":
    library()
else:
    guide()
