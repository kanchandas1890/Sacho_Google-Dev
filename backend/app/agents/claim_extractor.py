"""
Stage 1: Claim Extraction Agent.
Extracts up to 3 concrete, checkable factual claims with entities, dates, and places,
converts factual questions into checkable propositions, and detects language (en|ne).
"""

from __future__ import annotations

import logging
import re
from datetime import timedelta
from typing import List, Literal

from openai import OpenAI
from pydantic import BaseModel, Field

from app.agents.gemini_client import (
    PROMPT_INJECTION_GUARD,
    call_with_retry,
    generate_structured_response,
    get_current_date_context,
    get_current_nepal_date,
    wrap_untrusted_data,
)

logger = logging.getLogger(__name__)

MAX_CLAIMS = 3
ENGLISH_WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
NEPALI_WEEKDAYS = {
    "Monday": "सोमबार",
    "Tuesday": "मंगलबार",
    "Wednesday": "बुधबार",
    "Thursday": "बिहीबार",
    "Friday": "शुक्रबार",
    "Saturday": "शनिबार",
    "Sunday": "आइतबार",
}


def _normalize_relative_holiday_question(
    original_input: str,
    detected_language: str,
) -> ExtractedClaim | None:
    normalized = original_input.casefold().strip()
    holiday_terms = ("holiday", "day off", "weekend", "बिदा", "छुट्टी")
    if not any(term in normalized for term in holiday_terms):
        return None

    question_starts = (
        "is ",
        "are ",
        "was ",
        "were ",
        "will ",
        "does ",
        "do ",
        "did ",
        "what ",
        "when ",
        "whether ",
        "के ",
    )
    is_short_question = len(normalized) <= 160 and "?" in normalized
    if not is_short_question and not normalized.startswith(question_starts):
        return None

    institution_terms = (
        "school",
        "bank",
        "office",
        "employer",
        "company",
        "विद्यालय",
        "बैंक",
        "कार्यालय",
    )
    if any(term in normalized for term in institution_terms):
        return None

    if " in " in normalized:
        location = normalized.split(" in ", 1)[1].split()[0].strip("?!.,;:")
        if location and location != "nepal":
            return None

    relative_dates = [
        (term, offset, english_label, nepali_label)
        for term, offset, english_label, nepali_label in (
            ("tomorrow", 1, "Tomorrow", "भोलि"),
            ("भोलि", 1, "Tomorrow", "भोलि"),
            ("today", 0, "Today", "आज"),
            ("आज", 0, "Today", "आज"),
        )
        if term in normalized
    ]
    if len(relative_dates) != 1:
        return None

    date_term, day_offset, english_label, nepali_label = relative_dates[0]
    target_date = get_current_nepal_date() + timedelta(days=day_offset)
    date_text = target_date.isoformat()
    weekday = ENGLISH_WEEKDAYS[target_date.weekday()]

    if detected_language == "ne":
        claim = (
            f"{nepali_label} ({NEPALI_WEEKDAYS[weekday]}, {date_text}) "
            "नेपालमा सार्वजनिक बिदा छ।"
        )
        original_time_reference = date_term
    else:
        claim = (
            f"{english_label} ({weekday}, {date_text}) "
            "is a public holiday in Nepal."
        )
        original_time_reference = date_term

    return ExtractedClaim(
        claim=claim,
        dates=[original_time_reference, weekday, date_text],
        places=["Nepal"],
    )


def _deduplicate_claims(claims: List[ExtractedClaim]) -> List[ExtractedClaim]:
    stop_words = {"a", "an", "the", "is", "are", "was", "were", "be", "do", "does", "did"}
    unique_claims: List[ExtractedClaim] = []
    seen_keys: set[frozenset[str]] = set()

    for claim in claims:
        words = re.findall(r"\w+", claim.claim.casefold())
        key = frozenset(word for word in words if word not in stop_words)
        if key and key in seen_keys:
            continue
        if key:
            seen_keys.add(key)
        unique_claims.append(claim)

    return unique_claims


class ExtractedClaim(BaseModel):
    claim: str = Field(description="Exact or minimally trimmed original wording of the factual claim")
    entities: List[str] = Field(default_factory=list, description="People, organizations, or named entities")
    dates: List[str] = Field(
        default_factory=list,
        description="Original time references plus resolved calendar dates when applicable",
    )
    places: List[str] = Field(
        default_factory=list,
        description="Locations and jurisdictions required to verify the claim",
    )


class ClaimExtractionResult(BaseModel):
    detected_language: Literal["en", "ne"] = Field(
        description="Primary language of the submitted text: 'en' for English, 'ne' for Nepali"
    )
    claims: List[ExtractedClaim] = Field(
        default_factory=list,
        description="Up to 3 checkable factual claims, including factual questions converted to propositions",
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
        "2. Extract at most 3 concrete, verifiable factual claims, including direct questions "
        "that ask whether something is true now or on a specific date. A question mark or "
        "informal grammar does not make a factual question non-checkable.\n"
        "For one direct question, return one proposition only; do not include duplicate "
        "question and statement versions of the same claim.\n"
        "3. Convert a checkable question into a neutral proposition to investigate, without "
        "assuming the proposition is true. For example, 'is tomorrow is holiday' becomes "
        "'Tomorrow ([weekday], [resolved YYYY-MM-DD date]) is a public holiday in Nepal.'\n"
        "4. For a general public-holiday question with no other location specified, use Nepal "
        "as the jurisdiction. Do not assume a private employer, school, or other institution "
        "follows the same schedule as government offices.\n"
        "5. Exclude opinions, value judgments, satire, rhetorical questions, and hypothetical "
        "predictions that cannot be checked against evidence.\n"
        "6. Preserve the user's meaning in `claim`; for relative time words (e.g., tomorrow, "
        "today, this Friday, भोलि, आज), resolve them using the Nepal local date/time above. "
        "Put the explicit Gregorian YYYY-MM-DD date (and weekday where known) in `dates`, "
        "alongside the original relative wording.\n"
        "7. For each claim, list key entities, dates, and places explicitly mentioned or "
        "required to identify the jurisdiction (Nepal for the default above).\n"
        "8. If there are no checkable factual claims after applying these rules, return an "
        "empty claims list.\n\n"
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
    normalized_holiday_question = _normalize_relative_holiday_question(
        original_input,
        result.detected_language,
    )
    if normalized_holiday_question:
        result.claims = [normalized_holiday_question]
    result.claims = _deduplicate_claims(result.claims)

    # Enforce hard cap of 3 claims
    result.claims = result.claims[:MAX_CLAIMS]
    logger.info(
        "Claim extraction complete: language=%s, claims_count=%d",
        result.detected_language,
        len(result.claims),
    )
    return result
