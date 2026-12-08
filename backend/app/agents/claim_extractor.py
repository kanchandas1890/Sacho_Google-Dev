"""
Stage 1: Claim Extraction Agent.
Extracts up to 3 concrete, checkable factual claims with entities, dates, and places,
separating facts from opinions, predictions, and questions, and detects language (en|ne).
"""

import logging
from typing import List, Literal

from openai import OpenAI
from pydantic import BaseModel, Field

from app.agents.gemini_client import (
    PROMPT_INJECTION_GUARD,
    call_with_retry,
    generate_structured_response,
    get_current_date_context,
    wrap_untrusted_data,
)

logger = logging.getLogger(__name__)

MAX_CLAIMS = 3


class ExtractedClaim(BaseModel):
    claim: str = Field(description="Exact or minimally trimmed original wording of the factual claim")
    entities: List[str] = Field(default_factory=list, description="People, organizations, or named entities")
    dates: List[str] = Field(default_factory=list, description="Dates or time references mentioned")
    places: List[str] = Field(default_factory=list, description="Locations or jurisdictions mentioned")


class ClaimExtractionResult(BaseModel):
    detected_language: Literal["en", "ne"] = Field(
        description="Primary language of the submitted text: 'en' for English, 'ne' for Nepali"
    )
    claims: List[ExtractedClaim] = Field(
        default_factory=list,
        description="Up to 3 checkable factual claims",
    )


def extract_claims(
    client: OpenAI,
    model: str,
    original_input: str,
) -> ClaimExtractionResult:
    """Extract at most 3 factual claims and detect input language."""
    wrapped_input = wrap_untrusted_data("USER_SUBMISSION", original_input)
    date_ctx = get_current_date_context()

    prompt = (
        f"{PROMPT_INJECTION_GUARD}\n\n"
        f"{date_ctx}\n\n"
        "You are a fact-checking claim extractor for Nepal (Sacho?).\n"
        "Analyze the user submission below and:\n"
        "1. Detect its primary language: 'en' (English) or 'ne' (Nepali).\n"
        "2. Extract at most 3 concrete, verifiable factual claims.\n"
        "3. Separate facts from opinions, value judgments, predictions, satire, or questions—"
        "do NOT extract opinions, predictions, or questions as claims.\n"
        "4. Preserve the original wording of each claim as closely as possible in `claim`.\n"
        "5. For each claim, list key entities, dates, and places explicitly mentioned. "
        "Resolve any relative time words (e.g., tomorrow, today, this Friday, भोलि, आज) "
        "into explicit YYYY-MM-DD dates in `dates` using the Current Date/Time above, "
        "while keeping the original relative word too (e.g., 'भोलि (2026-12-09)').\n"
        "6. If there are no checkable factual claims, return an empty claims list.\n\n"
        f"{wrapped_input}"
    )

    def _call() -> ClaimExtractionResult:
        return generate_structured_response(
            client=client,
            model=model,
            prompt=prompt,
            response_schema=ClaimExtractionResult,
            temperature=0.0,
        )

    result = call_with_retry(_call, stage_name="extracting")
    # Enforce hard cap of 3 claims
    result.claims = result.claims[:MAX_CLAIMS]
    logger.info(
        "Claim extraction complete: language=%s, claims_count=%d",
        result.detected_language,
        len(result.claims),
    )
    return result
