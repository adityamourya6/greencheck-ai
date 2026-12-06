"""Streamlit entry point for local use and Community Cloud."""

import json
import os
from hashlib import sha256

import streamlit as st

from modules.ai import PROVIDERS, create_client
from modules.evidence import DATA, get_evidence
from modules.ingest import IngestionError
from modules.pipeline import analyze
from modules.research import HM_2023, HM_2025, ResearchError, edition_comparison, research_claim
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
company = st.sidebar.selectbox("Company", [*examples, "Other company"])
if company == "Other company":
    company = st.sidebar.text_input("Company name", max_chars=160).strip()
    if not company:
        st.info("Enter the company named in your report to start.")
        st.stop()
records = get_evidence(company)
st.sidebar.caption(f"{len(records)} evidence records · Corporate disclosures")
st.sidebar.divider()
with st.sidebar.expander("AI mode · bring your own key"):
    providers = ["OpenAI", "NVIDIA (free API key)"]
    custom_endpoint = os.getenv("GREENCHECK_CUSTOM_BASE_URL")
    if custom_endpoint:
        providers.append("Other OpenAI-compatible")
    provider = st.selectbox("Provider", providers, key="ai_provider")
    preset = PROVIDERS[provider]
    env_name = {"OpenAI": "OPENAI_API_KEY", "NVIDIA (free API key)": "NVIDIA_API_KEY"}.get(provider)
    env_key = os.getenv(env_name) if env_name else None
    typed_key = st.text_input(
        "API key",
        type="password",
        key=f"credential-{provider}",
        placeholder=preset["key_hint"],
        help="Kept only in this browser session's memory. Never written to disk or sent anywhere except the provider.",
    )
    api_key = typed_key.strip() or env_key
    model_name = base_url = None
    if provider != "OpenAI":
        model_name = st.text_input("Model", value=preset["model"]).strip()
        base_url = preset["base_url"] or custom_endpoint
        st.caption(f"Provider endpoint: {base_url}")
    if provider.startswith("NVIDIA"):
        st.caption("Free keys: build.nvidia.com → Get API Key. Keys start with nvapi-.")


def ai_client():
    return create_client(api_key, provider=provider, model=model_name, base_url=base_url)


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
    st.subheader("What makes two figures comparable?")
    st.write(
        "Check the legal entity, scope, measurement method, unit, dates and exclusions. Identify company-reported figures, independent estimates and restatements before interpreting a discrepancy."
    )
    st.markdown(
        "[Busch, Johnson & Pioch · Comparing carbon data providers](https://doi.org/10.1111/jiec.13008) · "
        "[Klaaßen & Stoll · Harmonizing corporate carbon footprints](https://doi.org/10.1038/s41467-021-26349-x) · "
        "[GHG Protocol · Corporate Standard](https://ghgprotocol.org/corporate-standard)"
    )
    st.subheader("Compare two H&M report editions")
    st.write(
        "Retrieve the 2023 and 2025 reports and check what each says about 2023 Scope 3 emissions relative to 2019, excluding use-phase emissions. This comparison works without an API key."
    )
    if st.button("Retrieve both H&M reports"):
        try:
            with st.spinner("Reading both original PDFs…"):
                st.session_state.edition_review = edition_comparison()
        except ResearchError as error:
            st.session_state.pop("edition_review", None)
            st.error(str(error))
    if report := st.session_state.get("edition_review"):
        st.metric("2023 edition · reported change", f"{report['earlier_pct']:.1f}%")
        st.metric("2025 edition · recomputed change", f"{report['later_pct']:.1f}%")
        st.write(
            f"Later edition: ({report['reporting_tonnes']:,} ÷ {report['baseline_tonnes']:,} − 1) × 100. Both editions come from H&M. The difference calls for reviewing the edition and methodology before drawing a conclusion."
        )
        st.markdown(
            f"[2023 report, PDF page 42]({HM_2023}#page=42) · [2025 report, PDF page 41]({HM_2025}#page=41)"
        )
    st.subheader("Experimental checklist")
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


def external_review(result):
    st.subheader("Check other sources")
    st.link_button(
        "Connect my ChatGPT to the evidence library",
        "https://adityamourya6.github.io/greencheck-ai/chatgpt.html",
    )
    options = {item.claim.id: item for item in result.claims}
    selection = st.selectbox(
        "Claim to investigate",
        list(options),
        format_func=lambda key: f"{key} · {options[key].claim.original_quote}",
    )
    item = options[selection]
    signature = sha256(result.model_dump_json().encode()).hexdigest()
    if st.session_state.get("external_signature") != signature:
        st.session_state.external_signature = signature
        st.session_state.external_reports = {}
    reports = st.session_state.external_reports
    key = api_key if provider == "OpenAI" else None
    st.caption(
        "Search sends the selected quote and company to OpenAI. GreenCheck reads up to three cited sources, checks excerpts, and recalculates supported numerical comparisons."
    )
    if st.button("Search for supporting and conflicting data", disabled=not key):
        reports.pop(selection, None)
        try:
            with st.spinner("Searching publications and checking their original figures…"):
                reports[selection] = research_claim(ai_client(), item)
        except ResearchError as error:
            st.error(str(error))
    if not key:
        st.info(
            "Web search needs an OpenAI key in AI mode (other providers have no built-in web search). You can also take the claim into your own ChatGPT chat below."
        )
    if report := reports.get(selection):
        st.subheader(report["finding"])
        st.caption(
            f"Catalog finding: {report['catalog_status']}. Checked {report['checked'][:10]}. {report['source_note']}"
        )
        if not report["sources"]:
            st.write("The search returned no eligible cited publications.")
        for source in report["sources"]:
            st.link_button(source["title"] or "Open retrieved source", source["url"])
            st.write(OUTCOME.get(source["status"], source["status"]))
            st.text(source["reason"])
            if source.get("quote"):
                st.text(source["quote"])
                st.caption(
                    f"{source['locator']} · {source['edition']} · {source['type']} · {source['relationship']}"
                )
            if source.get("rows"):
                st.dataframe(source["rows"], hide_index=True)
    with st.expander("Use my own ChatGPT chat"):
        st.write(
            "Copy the brief, open your chat, and paste it there. This manual review stays in your ChatGPT account."
        )
        st.code(
            "Investigate this environmental claim using original publications and seek competing datasets. "
            "Compare company, scope, boundaries, method, period and units. Trace shared data origins and restatements. "
            "Show the calculation and cite direct source URLs. Mark missing evidence explicitly.\n"
            + json.dumps(
                {
                    "company": result.company,
                    "claim": item.claim.original_quote,
                    "catalog_sources": item.source_urls,
                },
                ensure_ascii=False,
            ),
            language=None,
        )
        st.link_button("Open ChatGPT", "https://chatgpt.com/")
    return reports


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
    ai_count = sum(claim.extraction_method == "gpt" for claim in extraction.claims)
    st.caption(
        f"Retained claims: {ai_count} from AI and {len(extraction.claims) - ai_count} from offline rules. "
        f"Processed {extraction.chunks_processed} of {extraction.total_chunks} text sections."
    )
    if document.table_checks:
        st.subheader("Arithmetic in the uploaded report")
        st.caption(
            "These comparisons use the report's own year columns and displayed figures. They measure internal agreement only. Page numbers refer to PDF pages."
        )
        st.dataframe(document.table_checks, hide_index=True)
    for warning in result.warnings:
        st.warning(warning)
    details, research, scoring = st.tabs(
        ["Claim findings", "External evidence", "Scoring breakdown"]
    )
    by_id = {r.id: r for r in result.evidence}
    with details:
        for item in result.claims:
            with st.expander(f"{item.claim.id}   ·   {OUTCOME[item.status]}", expanded=True):
                st.text(item.claim.original_quote)
                if (
                    item.claim.extraction_method == "gpt"
                    and item.claim.text != item.claim.original_quote
                ):
                    st.caption(f"AI restatement: {item.claim.text}")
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
                if result.evidence_coverage:
                    with st.popover("Claim rubric details"):
                        st.write(f"Experimental rubric: {item.final_score:g}/100")
                        for key, reason in item.score_explanations.items():
                            st.write(f"**{key.capitalize()}** — {reason}")
    with research:
        external_reports = external_review(result)
    with scoring:
        if result.overall_score is None:
            st.info("Score withheld because no claim has comparable catalog evidence.")
        else:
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
        "retained_ai_claims": ai_count,
        "retained_rule_claims": len(extraction.claims) - ai_count,
        "chunks_processed": extraction.chunks_processed,
        "total_chunks": extraction.total_chunks,
        "external_reviews": external_reports,
        "report_table_checks": document.table_checks,
        **result.model_dump(),
    }
    st.download_button(
        "Download assessment JSON",
        data=json.dumps(payload, indent=2, ensure_ascii=False),
        file_name="greencheck-assessment.json",
        mime="application/json",
    )


def review(company):
    st.title("Review a claim")
    st.write("Explore the example results below, or choose an input to check your own passage.")
    with st.expander("How to use GreenCheck"):
        st.markdown(
            "1. Select the company in the sidebar.\n2. Choose **Text**, **PDF** or **Website**, provide your passage, then select **Analyze passage**.\n3. Read **Results** below. Open a finding for its calculation, chart when available, and original source."
        )
    source = st.radio(
        "Input",
        (
            ["Example", "Text", "PDF", "Website"]
            if company in examples
            else ["PDF", "Text", "Website"]
        ),
        horizontal=True,
        key="input_source",
    )
    page_range = None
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
        if upload and company in examples:
            company = st.text_input(
                "Company named in this PDF",
                key=f"pdf-entity-{upload.file_id}",
                placeholder="Enter the reporting company, for example NIKE, Inc.",
                help="This name determines which company's evidence is used.",
            ).strip()
            if not company:
                st.info("Enter the company named on the report before analyzing it.")
                return
        if st.checkbox("Review selected PDF pages"):
            cols = st.columns(2)
            first = cols[0].number_input("First PDF page", min_value=1, value=1)
            last = cols[1].number_input("Last PDF page", min_value=1, value=first)
            page_range = (first, last)
    else:
        content = st.text_input("Public webpage URL", placeholder="https://…")
    live = st.checkbox(
        f"Use AI mode ({provider.split(' (')[0]}) for extraction and contextual verification",
        disabled=not api_key,
        help="Sends the selected text and relevant evidence to the chosen provider. Offline rules run by default.",
    )
    if not api_key:
        st.caption("Offline mode runs without a key. Add one under AI mode in the sidebar.")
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
                    ai_client() if live else None,
                    page_range,
                )
            st.session_state.review_result = (
                company,
                source,
                filename,
                content,
                live,
                page_range,
                result,
            )
        except (IngestionError, ScoringError, ValueError) as error:
            st.error(str(error))
    saved = st.session_state.get("review_result")
    if saved and saved[:6] == (company, source, filename, content, live, page_range):
        display(*saved[6])
    elif not submitted and source == "Example" and content == examples[company] and not live:
        display(*offline_example(company))
    elif not submitted:
        st.caption("Select Analyze passage to see results for this input.")


@st.cache_data(show_spinner=False)
def offline_example(selected_company):
    return analyze(selected_company, "text", examples[selected_company])


if view == "Claim review":
    review(company)
elif view == "Evidence library":
    library()
else:
    guide()
