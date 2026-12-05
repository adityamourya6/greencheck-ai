from typing import Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    id: str
    company: str
    kind: Literal["inventory", "target", "disclosure"]
    metric: str
    year: int
    baseline_year: int | None = None
    value: float | None = Field(default=None, allow_inf_nan=False)
    # Smallest unit the publisher reported (e.g. 1,000,000 for a chart in whole million tonnes).
    precision: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    unit: str
    scope: str
    boundary: str
    description: str
    publisher: str
    source_title: str
    source_url: str = Field(pattern=r"^https://")
    locator: str
    accessed: str


class DimensionScores(BaseModel):
    evidence: int = Field(ge=0, le=20)
    specificity: int = Field(ge=0, le=20)
    consistency: int = Field(ge=0, le=20)
    completeness: int = Field(ge=0, le=20)
    verifiability: int = Field(ge=0, le=20)


class IngestionResult(BaseModel):
    company: str

    source_type: Literal["text", "pdf", "url"]

    source_name: str
    source_url: str | None = None

    table_checks: list[dict] = Field(default_factory=list)
    raw_text: str
    clean_text: str

    word_count: int = Field(ge=0)
    character_count: int = Field(ge=0)

    page_count: int | None = None

    warnings: list[str] = Field(default_factory=list)


class Claim(BaseModel):
    id: str
    company: str
    text: str

    category: Literal["emissions", "target", "offsets", "renewable_energy", "general"]

    baseline_year: int | None = None
    target_year: int | None = None
    reporting_year: int | None = None

    scope: str | None = None
    metric: str | None = None

    numeric_value: float | None = None
    unit: str | None = None

    claim_type: Literal["historical", "future_target", "current_state", "aspirational"] = (
        "current_state"
    )

    original_quote: str | None = None
    source_page: int | None = None
    source_chunk: int | None = None

    extraction_method: Literal["gpt", "rule_based"] = "gpt"

    vague_terms: list[str] = Field(default_factory=list)


class ExtractedClaimDraft(BaseModel):
    text: str

    category: Literal["emissions", "target", "offsets", "renewable_energy", "general"]

    claim_type: Literal["historical", "future_target", "current_state", "aspirational"]

    baseline_year: int | None
    target_year: int | None
    reporting_year: int | None

    scope: str | None
    metric: str | None

    numeric_value: float | None
    unit: str | None

    original_quote: str


class ClaimExtractionOutput(BaseModel):
    claims: list[ExtractedClaimDraft]


class ExtractionResult(BaseModel):
    company: str

    claims: list[Claim]

    extraction_mode: Literal["live", "offline", "mixed"]

    chunks_processed: int

    total_chunks: int

    vague_word_count: int = 0

    warnings: list[str] = Field(default_factory=list)


class VerifiedClaim(BaseModel):
    claim: Claim

    status: Literal["Supported", "Contradicted", "Vague", "Unverifiable"]

    reason: str

    evidence_ids: list[str] = Field(default_factory=list)

    source_urls: list[str] = Field(default_factory=list)

    verification_method: Literal["deterministic", "gpt", "rule_based", "insufficient_evidence"] = (
        "insufficient_evidence"
    )

    claimed_value: float | None = None
    observed_value: float | None = None
    difference: float | None = None
    comparison_unit: str | None = None

    independently_validated: bool | None = None

    scores: DimensionScores | None = None
    raw_score: float | None = Field(default=None, ge=0, le=100)

    final_score: float | None = Field(default=None, ge=0, le=100)

    score_penalty: float = Field(default=0, ge=0)

    score_explanations: dict[str, str] = Field(default_factory=dict)


class VerificationDraft(BaseModel):
    status: Literal["Supported", "Contradicted", "Vague", "Unverifiable"]

    reason: str

    evidence_ids: list[str]


class VerificationResult(BaseModel):
    company: str

    claims: list[VerifiedClaim]

    evidence: list[Evidence]

    verification_mode: Literal["live", "offline", "mixed"]

    supported_count: int = 0
    contradicted_count: int = 0
    vague_count: int = 0
    unverifiable_count: int = 0

    warnings: list[str] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    company: str

    overall_score: float | None = Field(ge=0, le=100)

    raw_score: float = Field(default=0, ge=0, le=100)

    average_claim_score: float = Field(default=0, ge=0, le=100)

    contradiction_penalty: float = Field(default=0, ge=0)

    final_cap: float = Field(default=100, ge=0, le=100)

    grade: str
    risk_level: str = ""
    verdict: str

    dimensions: dict[str, float]

    claims: list[VerifiedClaim]
    evidence: list[Evidence]

    total_claims: int = 0
    supported_count: int = 0
    contradicted_count: int = 0
    vague_count: int = 0
    unverifiable_count: int = 0

    evidence_coverage: float = Field(default=0, ge=0, le=100)

    supported_rate: float = Field(default=0, ge=0, le=100)

    contradiction_rate: float = Field(default=0, ge=0, le=100)

    independent_validation_rate: float = Field(default=0, ge=0, le=100)

    scoring_version: str = "1.0"

    applied_rules: list[str] = Field(default_factory=list)

    warnings: list[str] = Field(default_factory=list)
