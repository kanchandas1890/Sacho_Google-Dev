"""
Stage 4: Report Agent.
Generates summary, per-claim explanations, and limitations in the requested
language ('en' or 'ne'), using only facts established in the analysis step.
"""

import logging
from typing import List

from openai import OpenAI
from pydantic import BaseModel, Field

from app.agents.evidence_analyzer import AnalyzedClaimResult
from app.agents.gemini_client import (
    PROMPT_INJECTION_GUARD,
    call_with_retry,
    generate_structured_response,
    wrap_untrusted_data,
)

logger = logging.getLogger(__name__)


class ReportOutput(BaseModel):
    summary: str = Field(description="Overall investigation summary in the target language")
    claim_explanations: List[str] = Field(
        description="One explanation per claim in the exact same order as input claims"
    )
    limitations: List[str] = Field(
        default_factory=list,
        description="Honest limitations of the investigation in the target language",
    )


def generate_report(
    client: OpenAI,
    model: str,
    target_language: str,
    analyzed_claims: List[AnalyzedClaimResult],
) -> ReportOutput:
    """
    Generate summary, per-claim explanations, and limitations in 'en' or 'ne'.
    """
    if not analyzed_claims:
        if target_language == "ne":
            return ReportOutput(
                summary="प्रस्तुत सामग्रीमा जाँच गर्न मिल्ने कुनै स्पष्ट तथ्यगत दाबी फेला परेन।",
                claim_explanations=[],
                limitations=[
                    "प्रस्तुत पाठ मुख्यतः विचार, प्रश्न, वा अस्पष्ट कथन भएकाले तथ्य-जाँच गर्न सकिएन।"
                ],
            )
        return ReportOutput(
            summary="No checkable factual claims were found in the submitted content.",
            claim_explanations=[],
            limitations=[
                "The submission appears to contain opinions, questions, or non-verifiable statements rather than concrete factual claims."
            ],
        )

    lang_instruction = (
        "Write all fields in natural, clear Nepali using Devanagari script."
        if target_language == "ne"
        else "Write all fields in clear, concise English."
    )

    facts_lines: List[str] = []
    for idx, ac in enumerate(analyzed_claims, start=1):
        ev_summaries = [
            f"- [{ev['id']}] ({ev['source']}, domain={ev['domain']}, url={ev['url']}, "
            f"tier={ev.get('source_tier', ev['source_type'])}, published_at={ev.get('published_at') or 'unknown'}, "
            f"stance={ev['stance']}, page_retrieved={ev['page_retrieved']}): {ev['reason']}"
            for ev in ac.evidence_items
        ]
        facts_lines.append(
            f"Claim {idx}: {ac.claim}\n"
            f"Verdict: {ac.verdict}\n"
            f"Confidence (system assessment, not calibrated probability): {ac.confidence:.2f}\n"
            f"Date/Place/Entity Match: {ac.date_place_entity_match}\n"
            f"Outdated Flag: {ac.outdated_flag}\n"
            f"Key Findings: {'; '.join(ac.key_findings) or 'None'}\n"
            f"Evidence:\n" + ("\n".join(ev_summaries) if ev_summaries else "- None")
        )

    wrapped_facts = wrap_untrusted_data("ANALYSIS_FACTS", "\n\n".join(facts_lines))

    prompt = (
        f"{PROMPT_INJECTION_GUARD}\n\n"
        "You are the report writer for Sacho? (Know Before You Share), a Nepal misinformation investigation platform.\n"
        f"{lang_instruction}\n\n"
        "Rules:\n"
        "1. Use ONLY the facts provided in the analysis below. Never invent new sources, URLs, dates, or claims.\n"
        "2. Return exactly one explanation in `claim_explanations` for each claim, in the exact order given, "
        "giving a plain, easy-to-understand reason for the verdict in the target language.\n"
        "3. Clearly note if evidence was unretrieved, thin, conflicting, or outdated in `limitations`.\n"
        "4. Remember that UNVERIFIED is not FALSE.\n\n"
        f"{wrapped_facts}"
    )

    def _call() -> ReportOutput:
        return generate_structured_response(
            client=client,
            model=model,
            prompt=prompt,
            response_schema=ReportOutput,
            temperature=0.1,
        )

    report = call_with_retry(_call, stage_name="reporting")

    # Ensure claim_explanations length matches analyzed_claims
    while len(report.claim_explanations) < len(analyzed_claims):
        fallback = (
            "उपलब्ध प्रमाणका आधारमा यो निष्कर्ष निकालिएको हो।"
            if target_language == "ne"
            else "Assessment based on the retrieved evidence."
        )
        report.claim_explanations.append(fallback)
    report.claim_explanations = report.claim_explanations[: len(analyzed_claims)]

    logger.info("Report generation complete in language='%s'.", target_language)
    return report
