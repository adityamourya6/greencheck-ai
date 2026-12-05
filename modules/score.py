import math
import re

from config import CLAIM_SCORE_CAPS, DIMENSION_LABELS, MAX_CONTRADICTION_PENALTY, SCORING_VERSION
from modules.evidence import find_company
from modules.schemas import AnalysisResult, DimensionScores, Evidence, VerifiedClaim

# Custom exception


class ScoringError(Exception):
    pass


# Helpers


def clamp(value, minimum=0, maximum=20):
    return max(minimum, min(maximum, value))


def get_claim_text(item: VerifiedClaim) -> str:

    return (item.claim.original_quote or item.claim.text).lower()


def has_numeric_value(value) -> bool:

    return value is not None and math.isfinite(value)


def company_key(name: str) -> str:

    company = find_company(name)

    if company:
        return company["id"]

    return name.strip().casefold()


def get_cited_evidence(item: VerifiedClaim, evidence_map: dict[str, Evidence]) -> list[Evidence]:

    claim_company = company_key(item.claim.company)

    results = []

    for evidence_id in dict.fromkeys(item.evidence_ids):
        record = evidence_map.get(evidence_id)

        if record is None:
            continue

        if company_key(record.company) != claim_company:
            continue

        if not record.source_url.startswith("https://"):
            continue

        results.append(record)

    return results


# Evidence integrity check


def sanitize_verdict(item: VerifiedClaim, cited: list[Evidence]) -> VerifiedClaim:

    # Avoid mutating the Part 5 result.
    item = item.model_copy(deep=True)

    item.evidence_ids = [record.id for record in cited]

    item.source_urls = list(dict.fromkeys(record.source_url for record in cited))

    if item.status in ("Supported", "Contradicted") and not cited:
        item.status = "Unverifiable"

        item.reason = (
            "The original verification verdict lacked a valid company-matched source reference."
        )

        item.verification_method = "insufficient_evidence"

        item.independently_validated = None

    return item


# Dimension 1: evidence


def score_evidence(item: VerifiedClaim, cited: list[Evidence]) -> tuple[int, str]:

    if not cited:
        return (0, "No valid cited evidence records.")

    points = 0
    reasons = []

    if item.status in ("Supported", "Contradicted"):
        points += 10

        reasons.append("Verdict linked to evidence (+10)")

    else:
        points += 3

        reasons.append("Related but inconclusive evidence (+3)")

    if any(has_numeric_value(record.value) for record in cited):
        points += 5

        reasons.append("Quantitative evidence (+5)")

    if (
        item.verification_method == "deterministic"
        and has_numeric_value(item.observed_value)
        and item.status in ("Supported", "Contradicted")
    ):
        points += 5

        reasons.append("Comparable deterministic result (+5)")

    return (int(clamp(points)), "; ".join(reasons))


# Dimension 2: specificity


def score_specificity(item: VerifiedClaim) -> tuple[int, str]:

    claim = item.claim
    text = get_claim_text(item)

    points = 0
    reasons = []

    # Quantified value.
    if has_numeric_value(claim.numeric_value):
        points += 5

        reasons.append("Quantified value (+5)")

    elif re.search(r"\bnet[- ]zero\b", text):
        points += 3

        reasons.append("Defined net-zero objective (+3)")

    # Metric or unit.
    if (claim.metric and claim.metric != "emissions_unspecified") or claim.unit:
        points += 4

        reasons.append("Metric or unit specified (+4)")

    # Time boundary.
    relevant_year = (
        claim.target_year if claim.claim_type == "future_target" else claim.reporting_year
    )

    if relevant_year is not None and str(relevant_year) in text:
        points += 4

        reasons.append("Reporting year or deadline (+4)")

    # Baseline for comparative statements.
    if claim.baseline_year is not None and str(claim.baseline_year) in text:
        points += 3

        reasons.append("Explicit baseline year (+3)")

    # Scope or organizational boundary.
    if claim.scope or re.search(
        r"\bairline operations\b|"
        r"\benergy business\b|"
        r"\bvalue chain\b|"
        r"\ball facilities\b",
        text,
    ):
        points += 4

        reasons.append("Defined scope or boundary (+4)")

    return (int(clamp(points)), "; ".join(reasons) or "No measurable specificity identified.")


# Dimension 3: consistency


def score_consistency(item: VerifiedClaim) -> tuple[int, str]:

    if item.status == "Supported":
        if item.verification_method == "deterministic":
            return (20, "Supported by deterministic evidence matching.")

        return (16, "Supported by contextual evidence interpretation.")

    if item.status == "Contradicted":
        return (0, "Available evidence conflicts with the assertion.")

    if item.status == "Unverifiable":
        return (5, ("Consistency cannot be established from available evidence."))

    return (0, "The statement is too vague to assess consistency.")


# Dimension 4: completeness


def score_completeness(item: VerifiedClaim) -> tuple[int, str]:

    claim = item.claim
    text = get_claim_text(item)

    points = 0
    reasons = []

    # Assess completeness relative to the claim.
    # A Scope 1-only claim does not automatically
    # require Scope 3 data.

    has_boundary = bool(
        claim.scope
        or re.search(
            r"\bairline operations\b|"
            r"\benergy business\b|"
            r"\bvalue chain\b|"
            r"\ball facilities\b|"
            r"\bpurchased electricity\b",
            text,
        )
    )

    if has_boundary:
        points += 6

        reasons.append("Relevant boundary identified (+6)")

    # Measurement basis or methodology.
    if re.search(
        r"\babsolute\b|"
        r"\bgross\b|"
        r"\bnet emissions\b|"
        r"\bintensity\b|"
        r"\bmarket[- ]based\b|"
        r"\blocation[- ]based\b|"
        r"\bper revenue tonne\b|"
        r"\bper passenger\b|"
        r"\btarget boundary\b|"
        r"\btarget-boundary\b",
        text,
    ):
        points += 4

        reasons.append("Measurement basis disclosed (+4)")

    # Exclusions and conditions.
    if re.search(
        r"\bexcluding\b|"
        r"\bincluding\b|"
        r"\blimited to\b|"
        r"\bsubject to\b|"
        r"\bwithin the target boundary\b",
        text,
    ):
        points += 4

        reasons.append("Relevant qualifications stated (+4)")

    # Treatment of offsets or actual reductions.
    if re.search(
        r"\bwithout offsets\b|"
        r"\bexcluding offsets\b|"
        r"\bcarbon credits\b|"
        r"\boffset reliance\b|"
        r"\bcarbon offsets\b|"
        r"\bgross\b",
        text,
    ):
        points += 3

        reasons.append("Offset treatment or gross basis addressed (+3)")

    # Period completeness.
    if claim.baseline_year is not None and (
        claim.reporting_year is not None or claim.target_year is not None
    ):
        points += 3

        reasons.append("Comparison period supplied (+3)")

    # Broad net-zero or carbon-neutral claims
    # require additional scope disclosure.
    broad_climate_claim = bool(
        re.search(
            r"\bnet[- ]zero\b|"
            r"\bcarbon[- ]neutral\b",
            text,
        )
    )

    if broad_climate_claim:
        scope_text = (claim.scope or "") + " " + text

        scopes = set(re.findall(r"(?<!\d)[123](?!\d)", scope_text))

        if not {"1", "2", "3"}.issubset(scopes):
            points = min(points, 10)

            reasons.append("Broad climate claim does not explicitly cover all three scopes")

    return (int(clamp(points)), "; ".join(reasons) or "Relevant disclosure details are missing.")


# Dimension 5: verifiability


def score_verifiability(item: VerifiedClaim, cited: list[Evidence]) -> tuple[int, str]:

    if not cited:
        return (0, "No traceable evidence source.")

    points = 0
    reasons = []

    # Source traceability.
    points += 8

    reasons.append("Traceable original source (+8)")

    # Deterministic reproducibility.
    if item.verification_method == "deterministic" and item.status in ("Supported", "Contradicted"):
        points += 4

        reasons.append("Reproducible verification method (+4)")

    # Only confirmed independent validation
    # earns full independent-validation points.
    if item.independently_validated is True and item.status == "Supported":
        points += 8

        reasons.append("Independent validation recorded (+8)")

    else:
        company_reported_validation = any(
            "company_reports_sbti_validated" in record.description.lower() for record in cited
        )

        if company_reported_validation:
            points += 2

            reasons.append("Company reports third-party target validation (+2)")

        else:
            reasons.append("Independent validation not established")

    return (int(clamp(points)), "; ".join(reasons))


# Individual claim scoring


def score_single_claim(item: VerifiedClaim, evidence_map: dict[str, Evidence]) -> VerifiedClaim:

    cited = get_cited_evidence(item, evidence_map)

    item = sanitize_verdict(item, cited)

    results = {
        "evidence": score_evidence(item, cited),
        "specificity": score_specificity(item),
        "consistency": score_consistency(item),
        "completeness": score_completeness(item),
        "verifiability": score_verifiability(item, cited),
    }

    values = {key: value[0] for key, value in results.items()}

    explanations = {key: value[1] for key, value in results.items()}

    item.scores = DimensionScores(**values)

    raw_score = float(sum(values.values()))

    cap = CLAIM_SCORE_CAPS[item.status]

    final_score = min(raw_score, cap)

    item.raw_score = raw_score

    item.final_score = final_score

    item.score_penalty = round(raw_score - final_score, 2)

    if raw_score > cap:
        explanations["penalty"] = f"{item.status} claim score capped at {cap}/100."

    item.score_explanations = explanations

    return item


# Grade classification


def get_grade(score: float, contradiction_rate: float, evidence_coverage: float) -> str:

    if evidence_coverage < 25:
        return "Insufficient Evidence"

    if score >= 80:
        return "Credible"

    if score >= 60:
        return "Mixed"

    if score >= 40:
        return "Weak"

    if contradiction_rate > 0:
        return "High Greenwashing Risk"

    return "Low Credibility - Not Established"


# Risk assessment


def get_risk_level(contradiction_rate: float, evidence_coverage: float) -> str:

    if contradiction_rate >= 50:
        return "High"

    if contradiction_rate >= 25:
        return "Elevated"

    if contradiction_rate > 0:
        return "Moderate"

    if evidence_coverage < 50:
        return "Undetermined"

    return "Low observed contradiction risk"


# Aggregate score guardrails


def get_overall_cap(contradiction_rate, evidence_coverage):
    caps = []
    if contradiction_rate > 0:
        cap = 39 if contradiction_rate >= 50 else 59 if contradiction_rate >= 25 else 79
        caps.append((cap, f"Contradiction rate {contradiction_rate:.1f}% caps the score at {cap}."))
    if evidence_coverage < 50:
        cap = 39 if evidence_coverage < 25 else 59
        caps.append((cap, f"Evidence coverage {evidence_coverage:.1f}% caps the score at {cap}."))
    return min([100] + [value for value, _ in caps]), [reason for _, reason in caps]


def score_analysis(company, claims, evidence, warnings=()):
    if not claims:
        raise ScoringError("No environmental claims were extracted. Try another passage.")
    records = {
        item.id: item for item in evidence if company_key(item.company) == company_key(company)
    }
    if any(company_key(item.claim.company) != company_key(company) for item in claims):
        raise ScoringError("Claims must belong to the selected company.")
    scored = [score_single_claim(item, records) for item in claims]
    n = len(scored)
    counts = {status: sum(item.status == status for item in scored) for status in CLAIM_SCORE_CAPS}
    contradiction = 100 * counts["Contradicted"] / n
    coverage = 100 * (counts["Supported"] + counts["Contradicted"]) / n
    raw = sum(item.raw_score for item in scored) / n
    average = sum(item.final_score for item in scored) / n
    cap, rules = get_overall_cap(contradiction, coverage)
    penalty = MAX_CONTRADICTION_PENALTY * contradiction / 100
    final = round(max(0, min(cap, average - penalty)), 2)
    grade = get_grade(final, contradiction, coverage)
    return AnalysisResult(
        scoring_version=SCORING_VERSION,
        company=company,
        overall_score=final if coverage else None,
        grade=grade,
        verdict=f"{grade} for the assessed passage.",
        risk_level=get_risk_level(contradiction, coverage),
        raw_score=round(raw, 2),
        average_claim_score=round(average, 2),
        final_cap=cap,
        contradiction_penalty=round(penalty, 2),
        claims=scored,
        evidence=list(records.values()),
        total_claims=n,
        supported_count=counts["Supported"],
        contradicted_count=counts["Contradicted"],
        vague_count=counts["Vague"],
        unverifiable_count=counts["Unverifiable"],
        dimensions={
            key: round(sum(getattr(item.scores, key) for item in scored) / n, 2)
            for key in DIMENSION_LABELS
        },
        evidence_coverage=round(coverage, 2),
        supported_rate=round(100 * counts["Supported"] / n, 2),
        contradiction_rate=round(contradiction, 2),
        independent_validation_rate=round(
            100
            * sum(
                item.independently_validated is True and item.status == "Supported"
                for item in scored
            )
            / n,
            2,
        ),
        applied_rules=rules,
        warnings=list(warnings),
    )
