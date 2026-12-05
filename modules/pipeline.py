from modules.extract import extract_claims
from modules.ingest import ingest
from modules.score import score_analysis
from modules.verify import verify_claims


def analyze(company, source_type, content, filename="document.pdf", client=None, page_range=None):
    document = ingest(company, source_type, content, filename, page_range)
    extraction = extract_claims(company, document.clean_text, client)
    verified, records, warnings = verify_claims(company, extraction.claims, client)
    result = score_analysis(
        company, verified, records, document.warnings + extraction.warnings + warnings
    )
    return document, extraction, result
