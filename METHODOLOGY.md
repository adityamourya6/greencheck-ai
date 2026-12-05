# How GreenCheck evaluates evidence

GreenCheck assesses one quoted claim at a time. Its primary output is an evidence finding with citations and an explanation. The five-dimensional checklist is experimental. Its point weights and thresholds have not been validated against independent expert judgments and have no probabilistic interpretation.

## Research behind the comparison rules

| Research or standard | Finding and implementation |
| --- | --- |
| [Busch, Johnson & Pioch, *Corporate carbon performance data: Quo vadis?*, Journal of Industrial Ecology](https://doi.org/10.1111/jiec.13008) | The authors compared carbon data providers and found poorer consistency for indirect emissions, especially Scope 3. GreenCheck distinguishes source type, scope, method, and whether another publisher appears to reuse the original disclosure. Several URLs can trace to the same inventory. |
| [Klaaßen & Stoll, *Harmonizing corporate carbon footprints*, Nature Communications (2021)](https://doi.org/10.1038/s41467-021-26349-x) | Their analysis of technology-sector footprints identifies the effect of omitted Scope 3 activities. A full value-chain estimate and a target-boundary series excluding product use need separate treatment. |
| [GHG Protocol Corporate Standard](https://ghgprotocol.org/corporate-standard) | Use organizational and operational boundaries and a consistent time series. The inventory calculator requires matching company, metric, scope, unit, boundary and publication edition for both endpoints. |
| [OECD/JRC, *Handbook on Constructing Composite Indicators*](https://doi.org/10.1787/9789264043466-en) | A defensible composite rating needs a rationale for weights and sensitivity analysis. GreenCheck keeps the rubric secondary. A benchmark of independently adjudicated, held-out claims is still needed to measure false support, false contradiction and extraction recall. |

## How an investigation works

1. **Anchor the claim.** Keep the original wording. Identify who made it, whether it describes a target or outcome, and its years, metric, geography, scope and measurement basis.
2. **Check the catalog.** Compare historical changes using 100 × (later − baseline) / baseline. Historic figures must come from the same series and edition. The engine uses the display increment to distinguish agreement, impossible values and extra digits the source cannot establish. The numerical tolerances are product choices. Display rounding does not measure inventory uncertainty.
3. **Search beyond the catalog.** In **External evidence**, select a claim and request a search. The backend uses OpenAI's Responses API web-search tool to seek primary publications, competing estimates and revised editions. It fetches up to three cited URLs, follows validated public redirects, reads HTML, PDF, CSV, JSON or text, and ranks bounded sections for review. Search snippets alone cannot change the finding.
4. **Inspect the source records.** GPT assesses comparability and proposes quotes and structured observations. The app checks the returned wording against the fetched source and requires the number, year and unit to be grounded in a common section. Python converts units and reruns the verifier on each publication separately. Numeric wording outside the supported patterns remains unresolved. Qualitative findings are model interpretations. Reading and table-column assignment can fail, especially with scanned PDFs, complex tables, or unnamed boundaries.
5. **Reconcile the results.** The external review compares each source result with the catalog verdict, displays disagreement, and retains unavailable/inconclusive sources. It does not count websites as independent votes. A restatement, differing market boundary or a facility-only inventory can explain apparent disagreement. External findings and source URLs are included in the assessment download. Model judgments about data lineage still need human review.

## Worked example with a real edition difference

H&M's original 2023 disclosure reports a 22% reduction in absolute Scope 3 emissions excluding use-phase emissions from 2019. The 2025 edition places the 2019 and 2023 figures at 7,442,000 and 5,438,000 tonnes. Calculating the same comparison from the newer table gives a 26.93% reduction. Both publications originate with H&M. This is evidence of an edition discrepancy, and neither number on its own establishes deception. The Streamlit scoring guide can retrieve both PDFs and reproduce the comparison without OpenAI. [Original 2023 report, PDF p. 42](https://hmgroup.com/wp-content/uploads/2024/03/HM-Group-annual-and-sustainability-report-2023.pdf#page=42) · [2025 report, PDF p. 41](https://hmgroup.com/wp-content/uploads/2026/03/HM-Group-Annual-and-Sustainability-Report-2025.pdf#page=41)

For 2025 itself the PDF chart and the inventory table both show 4,865,000 tonnes. The catalog uses this value. Reproducing the figures from the primary publication resolved a transcription error in the initial catalog.
