import os

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
# Claim extraction configuration

CHUNK_SIZE = 12000
CHUNK_OVERLAP = 1000

MAX_CHUNKS = 8
MAX_CLAIMS_PER_CHUNK = 15
MAX_TOTAL_CLAIMS = 40

EXTRACTION_TIMEOUT = 30.0


# Verification configuration


# Percentage-point tolerance for approximate claims.
NUMERIC_TOLERANCE = 1.0

MAX_AI_VERIFICATIONS = 8


# ==========================================
# SCORING CONFIGURATION
# ==========================================

SCORING_VERSION = "1.0"

MAX_CONTRADICTION_PENALTY = 15.0

CLAIM_SCORE_CAPS = {"Supported": 100, "Contradicted": 39, "Vague": 39, "Unverifiable": 59}

DIMENSION_LABELS = {
    "evidence": "Evidence",
    "specificity": "Specificity",
    "consistency": "Consistency",
    "completeness": "Completeness",
    "verifiability": "Verifiability",
}
