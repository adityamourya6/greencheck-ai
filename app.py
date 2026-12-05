"""Streamlit entry point for local use and Community Cloud."""

import json
import os

import streamlit as st

from modules.evidence import DATA, get_evidence
from modules.extract import create_client
from modules.ingest import IngestionError
from modules.pipeline import analyze
from modules.results_view import OUTCOME, comparison_figure
from modules.score import ScoringError

st.set_page_config(page_title="GreenCheck AI · Claim review", page_icon="🌿", layout="wide")
chart_css = (DATA.parent / "site/assets/chart.css").read_text(encoding="utf-8")
st.html("""<style>
    [data-testid="stMainBlockContainer"] {max-width: 70rem; padding-top: 2.7rem}
    [data-testid="stSidebar"] {border-right: 1px solid #c5d2d4}
    [data-testid="stMetric"] {border-bottom: 3px solid #75a89f; padding-bottom: .4rem}
    </style>""")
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
                "Display increment": r.precision,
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
    st.header(f"Results for {result.company}", anchor="results")
    st.caption(
        "Worked example using illustrative wording."
        if st.session_state.input_source == "Example"
        else f"Review of {document.source_name}"
    )
    cards = st.columns(3)
    cards[0].metric("Supported claims", f"{result.supported_count} / {result.total_claims}")
    cards[1].metric("Evidence coverage", f"{result.evidence_coverage:g}%")
    cards[2].metric("Contradicted claims", f"{result.contradicted_count} / {result.total_claims}")
    st.caption(
        f"{document.word_count} input words · {extraction.extraction_mode} extraction. "
        "Coverage counts claims that could be checked against comparable evidence."
    )
    for warning in result.warnings:
        st.warning(warning)
    details, scoring = st.tabs(["Claim findings", "Scoring breakdown"])
    by_id = {r.id: r for r in result.evidence}
    with details:
        for item in result.claims:
            with st.expander(f"{item.claim.id}   ·   {OUTCOME[item.status]}", expanded=True):
                st.text(item.claim.original_quote)
                st.text(item.reason)
                figure = comparison_figure(item, by_id)
                if figure:
                    st.html(f"<style>{chart_css}</style>{figure}")
                location = f"Page {item.claim.source_page} · " if item.claim.source_page else ""
                st.caption(
                    f"{location}Chunk {item.claim.source_chunk} · {item.verification_method.replace('_', ' ')}"
                )
                for eid in item.evidence_ids:
                    row = by_id[eid]
                    st.markdown(f"[{row.source_title}]({row.source_url}) · {row.locator} · `{eid}`")
                with st.popover("Claim rubric details"):
                    st.write(f"Experimental rubric: {item.final_score:g}/100")
                    for key, reason in item.score_explanations.items():
                        st.write(f"**{key.capitalize()}** — {reason}")
    with scoring:
        st.subheader(f"Experimental rubric · {result.overall_score:g}/100")
        st.write(
            "Read each bar as average points awarded out of 20. The rubric has no validated interpretation as a probability of greenwashing."
        )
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
    st.title("Review a claim")
    st.write("Explore the example results below, or choose an input to check your own passage.")
    with st.expander("How to use GreenCheck"):
        st.markdown(
            "1. Select the company in the sidebar.\n2. Choose **Text**, **PDF** or **Website**, provide your passage, then select **Analyze passage**.\n3. Read **Results** below. Open a finding for its calculation, chart when available, and original source."
        )
    source = st.radio(
        "Input", ["Example", "Text", "PDF", "Website"], horizontal=True, key="input_source"
    )
    filename = "document.pdf"
    if source == "Example":
        with st.expander("View or edit the example passage"):
            content = st.text_area(
                "Passage", examples[company], key=f"example-{company}", height=145
            )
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
    submitted = st.button("Analyze passage", type="primary")
    if submitted:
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
    elif not submitted and source == "Example" and content == examples[company] and not live:
        display(*offline_example(company))
    elif not submitted:
        st.caption("Select Analyze passage to see results for this input.")


@st.cache_data(show_spinner=False)
def offline_example(selected_company):
    return analyze(selected_company, "text", examples[selected_company])


if view == "Claim review":
    review()
elif view == "Evidence library":
    library()
else:
    guide()
