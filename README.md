# GreenCheck AI

[![Test and publish](https://github.com/adityamourya6/greencheck-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/adityamourya6/greencheck-ai/actions/workflows/ci.yml)

GreenCheck AI reviews an environmental claim against a small, inspectable evidence catalog. Paste a passage, upload a searchable PDF, or import a public webpage. The Streamlit dashboard shows the original quotation, verification method, source records, arithmetic and scoring breakdown. Download the result as JSON.

[Explore the example reviews on GitHub Pages](https://adityamourya6.github.io/greencheck-ai/)

## Run locally

Use Python 3.11 or 3.12. From the cloned repository, create and activate a virtual environment.

```sh
python -m venv .venv
```

On Windows PowerShell run ` .\.venv\Scripts\Activate.ps1`. On macOS or Linux run `source .venv/bin/activate`. Then run the following commands.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local address printed by Streamlit. **Example** shows the selected company’s results immediately. In the Shell review, the chart compares 72 million tonnes in 2016 with 50 million in 2023. Open **View or edit the example passage**, change 31% to 80%, and select **Analyze passage** to see how the finding changes. To review your own material, choose **Text**, **PDF** or **Website**.

## What ships

**Investigate conflicting evidence.** Open a finding and select the **External evidence** tab. With a server-side OpenAI API project configured, GreenCheck searches for competing disclosures and datasets, reads cited publications, checks quotations and recalculates comparable figures. The assessment download includes the external evidence. **Scoring guide → Retrieve both H&M reports** reproduces a real difference between two published editions without an API key. See the [methods, peer-reviewed research and worked example](METHODOLOGY.md).

For live search, set `OPENAI_API_KEY` on the Streamlit server and optionally `OPENAI_RESEARCH_MODEL` (default `gpt-4.1`). The research model must support web search and structured outputs. One explicit search sends the selected quote, requests web search, and reads up to three sources in separate model calls. API usage is billed to the configured project. A visitor can also copy a claim brief into their personal ChatGPT chat. That manual path does not import the resulting conversation. [OpenAI web-search API](https://developers.openai.com/api/docs/guides/tools-web-search) · [ChatGPT and API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)

| Part | Implementation |
| --- | --- |
| 1 · Foundation | Configuration, validated claim, evidence and result models |
| 2 · Evidence | 44 records from eight primary publications for Delta, Shell and H&M Group. Each record links to its publication and source location. See the [data notes](data/README.md). |
| 3 · Ingestion | Text cleaning, page-aware PDF parsing and HTML extraction with response limits and public-network checks at every redirect |
| 4 · Extraction | Structured GPT output or offline sentence rules, overlapping chunks, exact source quotation checks, page and chunk references, deduplication and bounded processing |
| 5 · Verification | Comparable-year inventory changes, absolute levels, target checks, published citations and optional contextual GPT review |
| 6 · Scoring | Five dimensions, per-claim scores, overall caps, contradiction penalty, coverage and grades |

The local app starts in offline mode. Pasted text, searchable PDFs, examples, scoring and the evidence library work without internet after installation. Website import requires connectivity. Image-only PDFs need OCR before upload. Offline extraction works best on a complete sentence with one assertion, explicit years and the company’s reported scope. Website extraction may omit charts and content loaded by JavaScript.

### Optional GPT mode

Set `OPENAI_API_KEY` in the process environment or as a top-level Streamlit secret. Streamlit makes top-level secrets available as environment variables. Use `OPENAI_MODEL` to select a model with Responses API structured-output support. The default is `gpt-4o-mini`. In the dashboard, enable GPT explicitly. It sends document chunks and the relevant evidence to OpenAI with response storage disabled. Local and cloud credentials belong outside Git. The app does not read a dotenv file.

GPT extracts claims from at most eight chunks with up to 40 claims per analysis. Numerical claims stay on the deterministic path. For qualitative claims, the verifier supplies matching company methodology records with matching year and scope, accepts only supplied evidence IDs, and limits contextual checks to eight per analysis. Incomplete or failed model calls fall back to rules or an inconclusive verdict. Unrecognized wording, boundaries, metrics or periods can yield **Unverifiable** even when a human could verify the claim.

### Reading the score

Evidence, specificity, consistency, completeness and verifiability each contribute up to 20 points. Higher scores indicate stronger credibility for the assessed passage. Coverage is the fraction of extracted claims that have a Supported or Contradicted outcome backed by comparable evidence.

1. Cap each Contradicted or Vague claim at 39 and each Unverifiable claim at 59.
2. Average capped claim scores, then subtract 15 times the fraction of contradicted claims.
3. Apply the tightest ceiling. Any contradiction caps the result at 79. A contradiction rate of at least 25% caps it at 59, and at least 50% caps it at 39. Coverage below 50% caps it at 59, and below 25% caps it at 39.
4. Grade the result as Credible (80+), Mixed (60+), or Weak (40+). Below 40, a contradiction gives High Greenwashing Risk. Otherwise the grade is Low Credibility – Not Established. Coverage below 25% always produces Insufficient Evidence. Empty extractions receive no score.

A low score can reflect missing information. The rubric is an uncalibrated screening tool for the supplied text. Review the cited records before drawing conclusions about a company. Historical changes use a 0.5 percentage-point tolerance, or 1 point for approximate language. A claim in the opposite direction is contradicted when the source resolves the direction. If display rounding leaves the direction unresolved, or only makes the claimed amount possible, the verdict is Unverifiable. A matching reported absolute amount is supported at the precision shown in the source. Explicit target percentages are checked against the published commitment, with a 1-point allowance for approximate wording. A target match documents the commitment only.

## Tests and continuous integration

```sh
python -m pip install -r requirements-dev.txt
python -m pip check
python -m ruff check .
python -m pytest -q
```

GitHub Actions runs these checks and builds the static example reviews on pushes and pull requests under Python 3.11 and 3.12. Tests include PDF ingestion, URL validation, extraction and fallback, scope and period comparisons, rubric thresholds, mocked GPT responses, and a Streamlit dashboard interaction. The test suite requires no API keys or network services.

## Deployment

**GitHub Pages** serves a static site containing example reviews generated by the actual analysis pipeline. Pages cannot run the Python Streamlit server. The workflow deploys the site after both Python test jobs pass on `main`. In a fork, select **Settings → Pages → Source → GitHub Actions** and update the repository links.

**Streamlit Community Cloud** can host the full app. Select this repository, branch `main`, entry point `app.py`, and Python 3.11 in the deployment form. The offline app works with an empty secrets configuration. Set a top-level `OPENAI_API_KEY` secret only if visitors should have access to provider-funded GPT calls. After deployment, set the GitHub Actions repository variable `STREAMLIT_APP_URL` to the real HTTPS app address and rerun the workflow. The landing page then links directly to the live app. [Community Cloud deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [GitHub Pages hosting](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)

To preview the static output locally, run `python -m scripts.build_site _site` and open `_site/index.html`.

### Upload a new company report

Choose **Other company**, enter the reporting entity, and upload a searchable PDF. Use **Review selected PDF pages** to investigate later sections of long reports. Narrative extraction has chunk and claim limits. The app also checks recognized performance tables throughout the selected pages. It requires two explicit year columns, a metric label, and one reported relative change in a status field. The report download includes both the displayed inputs and recalculation. A table match establishes internal arithmetic agreement only. With zero catalog evidence coverage the overall score is withheld and exported as null.

To review a PDF inside your own ChatGPT account or configure a read-only catalog action in a compatible GPT editor, use the [ChatGPT setup page](https://adityamourya6.github.io/greencheck-ai/chatgpt.html). The action retrieves public records and requires no API key. Report uploads to ChatGPT happen in the user's chat.
