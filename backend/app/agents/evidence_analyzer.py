"""
Stage 3: Evidence Analysis Agent.
Makes a second NVIDIA call without the search tool using strict structured JSON output.
Verifies verbatim excerpts against fetched page text and enforces verdict/confidence rules.
"""

from dataclasses import dataclass
import logging
import re
from typing import Any, Dict, List, Literal, Optional

from openai import OpenAI
from pydantic import BaseModel, Field

from app.agents.claim_extractor import ExtractedClaim
from app.agents.gemini_client import (
    PROMPT_INJECTION_GUARD,
    call_with_retry,
    generate_structured_response,
    get_current_date_context,
    wrap_untrusted_data,
)
from app.agents.researcher import RetrievedSource

logger = logging.getLogger(__name__)

MAX_SOURCE_TEXT_FOR_PROMPT = 6000
SOCIAL_MEDIA_DOMAINS = {
    "facebook.com",
    "fb.com",
    "m.facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "tiktok.com",
    "youtube.com",
    "youtu.be",
    "reddit.com",
    "threads.net",
    "linkedin.com",
}
_URL_DATE_RE = re.compile(r"/(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])(?:[-/](0[1-9]|[12]\d|3[01]))?(?:/|$|\?)")


class AnalyzedSourceItem(BaseModel):
    id: str = Field(description="Exact evidence ID provided in input, e.g. ev_1")
    source: str = Field(description="Name of the publisher or organization")
    stance: Literal["supporting", "contradicting", "contextual", "inconclusive"]
    source_type: Literal["primary", "secondary"]
    published_at: Optional[str] = Field(
        default=None,
        description="ISO 8601 date-time ONLY if explicitly stated in the source; otherwise null",
    )
    excerpt: str = Field(
        description="Exact verbatim substring copied from the fetched page text, or 'Excerpt unavailable' if page was not retrieved or no exact quote applies"
    )
    reason: str = Field(description="Why this source is relevant and why it was assigned this stance")


class ClaimAnalysisOutput(BaseModel):
    verdict: Literal["TRUE", "FALSE", "MISLEADING", "UNVERIFIED"]
    confidence: float = Field(ge=0.0, le=1.0, description="system assessment, not a calibrated probability")
    date_place_entity_match: str = Field(
        description="Assessment of whether dates, places, and entities in sources match the claim"
    )
    outdated_flag: bool = Field(
        default=False,
        description="True if the claim relies on outdated information or old events presented as current",
    )
    key_findings: List[str] = Field(
        default_factory=list,
        description="Concise factual findings from the evidence for use in the final report",
    )
    sources: List[AnalyzedSourceItem] = Field(default_factory=list)


@dataclass
class AnalyzedClaimResult:
    claim: str
    verdict: str
    confidence: float
    date_place_entity_match: str
    outdated_flag: bool
    key_findings: List[str]
    evidence_items: List[Dict[str, Any]]


def _normalize_published_at(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned or cleaned.lower() in {"null", "none", "unknown", "n/a"}:
        return None
    return cleaned


def _is_social_media_domain(domain: str) -> bool:
    d = (domain or "").lower().strip()
    return any(d == sm or d.endswith("." + sm) for sm in SOCIAL_MEDIA_DOMAINS)


def _extract_url_date_hint(url: str) -> Optional[str]:
    match = _URL_DATE_RE.search(url or "")
    if not match:
        return None
    year, month, day = match.groups()
    return f"{year}-{month}-{day}" if day else f"{year}-{month}"


def analyze_claim_evidence(
    client: OpenAI,
    model: str,
    extracted_claim: ExtractedClaim,
    retrieved_sources: List[RetrievedSource],
    target_language: str = "en",
) -> AnalyzedClaimResult:
    """
    Analyze collected sources for a claim without search tools, verify verbatim
    excerpts in code, and enforce epistemic guardrails.
    """
    if not retrieved_sources:
        logger.info("No sources found for claim; returning UNVERIFIED.")
        return AnalyzedClaimResult(
            claim=extracted_claim.claim,
            verdict="UNVERIFIED",
            confidence=0.2,
            date_place_entity_match="No sources were retrieved to check entities, dates, or places.",
            outdated_flag=False,
            key_findings=["No verifiable sources were returned by search for this claim."],
            evidence_items=[],
        )

    date_ctx = get_current_date_context()
    reason_lang_instruction = (
        "Write every `reason` field in natural Nepali (Devanagari script)."
        if target_language == "ne"
        else "Write every `reason` field in clear English."
    )

    source_blocks: List[str] = []
    source_map: Dict[str, RetrievedSource] = {}
    for src in retrieved_sources:
        source_map[src.id] = src
        page_snippet = src.page_text[:MAX_SOURCE_TEXT_FOR_PROMPT] if src.page_retrieved else "[PAGE NOT RETRIEVED]"
        score_str = f"{src.relevance_score:.4f}" if src.relevance_score is not None else "N/A"
        tavily_snippet = src.tavily_content[:2000] if src.tavily_content else "[NONE]"
        url_date_hint = _extract_url_date_hint(src.url) or "None"
        block_content = (
            f"ID: {src.id}\n"
            f"Title: {src.title}\n"
            f"Domain: {src.domain}\n"
            f"URL: {src.url}\n"
            f"URL Date Hint: {url_date_hint}\n"
            f"Relevance Score: {score_str}\n"
            f"Tavily Search Content:\n{tavily_snippet}\n"
            f"Page Retrieved: {src.page_retrieved}\n"
            f"Fetched Page Text:\n{page_snippet}"
        )
        source_blocks.append(wrap_untrusted_data(f"SOURCE_{src.id}", block_content))

    wrapped_claim = wrap_untrusted_data(
        "CLAIM",
        f"Claim: {extracted_claim.claim}\n"
        f"Entities: {', '.join(extracted_claim.entities) or 'None'}\n"
        f"Dates: {', '.join(extracted_claim.dates) or 'None'}\n"
        f"Places: {', '.join(extracted_claim.places) or 'None'}",
    )

    prompt = (
        f"{PROMPT_INJECTION_GUARD}\n\n"
        f"{date_ctx}\n\n"
        "You are an evidence analyst for Sacho?, a Nepal fact-checking platform.\n"
        "Evaluate ONLY the provided claim and the collected sources below.\n\n"
        "Strict Rules:\n"
        "1. Classify each source's stance as 'supporting', 'contradicting', 'contextual', or 'inconclusive'.\n"
        "2. Set `source` to the human-readable publisher, organization, or site name (e.g. 'Ministry of Home Affairs', 'Onlinekhabar', 'Facebook')—NEVER set `source` to 'primary' or 'secondary'.\n"
        "3. Classify `source_type` as 'primary' (official government portals, agencies, direct records, WHO) "
        "or 'secondary' (news media, fact-checkers, social media, commentary).\n"
        "4. Recency & Date Check: Use any date in the URL (like /2022/05/) or clearly stated in the article body as a hint for the source's age. "
        "Note that site headers, navigation menus, and 'today's date' widgets are NOT article publication dates. "
        "If a source is clearly about a different date or year than the claim, set `stance` to 'contextual' or 'inconclusive' "
        "and explicitly note 'outdated or different date' in `reason`; it must NOT be 'supporting' or 'contradicting'.\n"
        "5. Current Policy Changes: For a policy or weekly-schedule claim, prefer current official notices and dated sources "
        "whose effective period includes the Current Date/Time above. Do not treat a policy as expired only because it began "
        "as an emergency measure; require a later cancellation, expiry, or superseding official notice. Treat older, undated "
        "general guidance as contextual when it conflicts with a newer effective notice.\n"
        "6. Weak / Social Media Sources: Treat social media domains (facebook.com, x.com, tiktok.com, youtube.com, etc.) as weak sources and set their stance to 'inconclusive'. "
        "If only a title, search snippet, or social-media post title is available (no substantive article excerpt), set stance to 'inconclusive'.\n"
        "7. For `excerpt`: if Page Retrieved is true, copy an EXACT, verbatim substring from that source's Fetched Page Text "
        "(no paraphrasing, no ellipses added). If Page Retrieved is false or no exact substring applies, set excerpt to 'Excerpt unavailable'.\n"
        "8. Set `published_at` ONLY if the source clearly states an article publication date/time (ignoring header/menu/today widgets); otherwise set null.\n"
        f"9. {reason_lang_instruction}\n"
        "10. Verdicts: TRUE, FALSE, MISLEADING, or UNVERIFIED. Never force a verdict. "
        "UNVERIFIED is not FALSE. If evidence is thin, missing, or conflicting, choose UNVERIFIED.\n\n"
        f"{wrapped_claim}\n\n"
        "Collected Sources:\n"
        + "\n\n".join(source_blocks)
    )

    def _call() -> ClaimAnalysisOutput:
        return generate_structured_response(
            client=client,
            model=model,
            prompt=prompt,
            response_schema=ClaimAnalysisOutput,
            temperature=0.0,
        )

    analysis = call_with_retry(_call, stage_name="analyzing")

    # Build verified evidence items
    analyzed_by_id: Dict[str, AnalyzedSourceItem] = {
        item.id: item for item in analysis.sources if item.id in source_map
    }
    evidence_items: List[Dict[str, Any]] = []
    stances: List[str] = []

    for src in retrieved_sources:
        item = analyzed_by_id.get(src.id)
        is_social = _is_social_media_domain(src.domain)

        if item:
            excerpt = item.excerpt.strip()
            # Verbatim substring check against fetched page text
            if not src.page_retrieved or not excerpt or excerpt not in src.page_text:
                excerpt = "Excerpt unavailable"

            raw_source_name = item.source.strip()
            if not raw_source_name or raw_source_name.lower() in {"primary", "secondary", "unknown", "n/a"}:
                source_name = src.domain
            else:
                source_name = raw_source_name

            stance = item.stance
            source_type = "secondary" if is_social else item.source_type
            published_at = _normalize_published_at(item.published_at)
            default_reason = (
                "दाबीसँग सम्बन्धित स्रोतको मूल्याङ्कन गरिएको छ।"
                if target_language == "ne"
                else "Evaluated against claim."
            )
            reason = item.reason.strip() or default_reason
        else:
            excerpt = "Excerpt unavailable"
            stance = "inconclusive"
            source_name = src.domain
            source_type = "primary" if src.domain.endswith(".gov.np") or src.domain == "who.int" else "secondary"
            published_at = None
            reason = (
                "स्रोत प्राप्त भए पनि विश्लेषण प्रतिवेदनमा वर्गीकरण हुन सकेन।"
                if target_language == "ne"
                else "Source was retrieved but not classified in analysis output."
            )

        # Enforce social media & title/snippet-only -> inconclusive
        is_title_or_snippet_only = (
            excerpt == "Excerpt unavailable"
            or excerpt.strip().lower() == src.title.strip().lower()
            or (not src.page_retrieved)
            or len(excerpt.strip()) < 25
        )
        if is_social or is_title_or_snippet_only:
            stance = "inconclusive"

        stances.append(stance)
        evidence_items.append(
            {
                "id": src.id,
                "title": src.title,
                "source": source_name,
                "domain": src.domain,
                "url": src.url,
                "stance": stance,
                "published_at": published_at,
                "retrieved_at": src.retrieved_at,
                "page_retrieved": src.page_retrieved,
                "excerpt": excerpt,
                "reason": reason,
                "source_type": source_type,
            }
        )

    # Enforce epistemic & confidence rules in code
    verdict = analysis.verdict
    confidence = max(0.0, min(1.0, float(analysis.confidence)))

    any_page_retrieved = any(src.page_retrieved for src in retrieved_sources)
    if not any_page_retrieved:
        confidence = min(confidence, 0.5)

    has_supporting = "supporting" in stances
    has_contradicting = "contradicting" in stances

    # Conflicting or completely inconclusive evidence -> UNVERIFIED
    if has_supporting and has_contradicting:
        verdict = "UNVERIFIED"
    elif not has_supporting and not has_contradicting and verdict in {"TRUE", "FALSE"}:
        verdict = "UNVERIFIED"

    if verdict == "UNVERIFIED":
        confidence = min(confidence, 0.4)

    logger.info(
        "Analysis complete for claim: verdict=%s, confidence=%.2f, sources=%d",
        verdict,
        confidence,
        len(evidence_items),
    )
    return AnalyzedClaimResult(
        claim=extracted_claim.claim,
        verdict=verdict,
        confidence=confidence,
        date_place_entity_match=analysis.date_place_entity_match,
        outdated_flag=analysis.outdated_flag,
        key_findings=analysis.key_findings,
        evidence_items=evidence_items,
    )
