"""
Stage 3: Evidence Analysis Agent.
Makes a second NVIDIA call without the search tool using strict structured JSON output.
Verifies verbatim excerpts against fetched page text and enforces verdict/confidence rules.
"""

from dataclasses import dataclass
from datetime import date
import logging
import re
from typing import Any, Dict, List, Literal, Optional, Set

from openai import OpenAI
from pydantic import BaseModel, Field

from app.agents.claim_extractor import ExtractedClaim
from app.agents.gemini_client import (
    PROMPT_INJECTION_GUARD,
    call_with_retry,
    generate_structured_response,
    get_current_date_context,
    get_current_nepal_date,
    wrap_untrusted_data,
)
from app.agents.researcher import RetrievedSource
from app.agents.source_ranking import (
    classify_source_tier,
    is_social_media_domain,
    source_tier_rank,
)

logger = logging.getLogger(__name__)

MAX_SOURCE_TEXT_FOR_PROMPT = 6000
_URL_DATE_RE = re.compile(r"/(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])(?:[-/](0[1-9]|[12]\d|3[01]))?(?:/|$|\?)")
_QUOTED_SPAN_RE = re.compile(r'["“]([^"”]{12,})["”]')
_ISO_YMD_RE = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?")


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
    return is_social_media_domain(domain)


def _extract_url_date_hint(url: str) -> Optional[str]:
    match = _URL_DATE_RE.search(url or "")
    if not match:
        return None
    year, month, day = match.groups()
    return f"{year}-{month}-{day}" if day else f"{year}-{month}"


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _quote_in_text(quote: str, page_text: str) -> bool:
    norm_quote = _normalize_ws(quote)
    norm_page = _normalize_ws(page_text)
    if not norm_quote or not norm_page:
        return False
    return norm_quote in norm_page


def _strip_unverified_quotes(text: str, page_text: str, page_retrieved: bool) -> str:
    if not text:
        return text

    def _replace(match: re.Match[str]) -> str:
        quoted = match.group(1)
        if page_retrieved and _quote_in_text(quoted, page_text):
            return match.group(0)
        return "[unverified quote removed]"

    return _QUOTED_SPAN_RE.sub(_replace, text)


def _token_set(text: str) -> Set[str]:
    return {w for w in re.findall(r"\w+", (text or "").casefold()) if len(w) > 2}


def _jaccard_similarity(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _are_same_story(ev_a: Dict[str, Any], ev_b: Dict[str, Any]) -> bool:
    if ev_a["domain"] == ev_b["domain"]:
        return True
    title_sim = _jaccard_similarity(_token_set(ev_a["title"]), _token_set(ev_b["title"]))
    if title_sim >= 0.70:
        return True
    excerpt_a = ev_a.get("excerpt", "")
    excerpt_b = ev_b.get("excerpt", "")
    if excerpt_a != "Excerpt unavailable" and excerpt_b != "Excerpt unavailable":
        ex_sim = _jaccard_similarity(_token_set(excerpt_a), _token_set(excerpt_b))
        if ex_sim >= 0.65:
            return True
    return False


def _count_independent_reliable_stories(items: List[Dict[str, Any]]) -> int:
    clusters: List[Dict[str, Any]] = []
    for item in items:
        if any(_are_same_story(item, existing) for existing in clusters):
            continue
        clusters.append(item)
    return len(clusters)


def _enforce_verdict_rule(verdict: str, evidence_items: List[Dict[str, Any]]) -> str:
    """
    Enforce in code:
    TRUE, FALSE, or MISLEADING requires:
    - at least 1 official_gov source directly addressing the claim, OR
    - at least 2 independent reliable sources (official_gov or reliable_news),
      with copies of the same story counted as 1.
    Otherwise return UNVERIFIED.
    """
    stances = [ev["stance"] for ev in evidence_items]
    has_supporting = "supporting" in stances
    has_contradicting = "contradicting" in stances

    if has_supporting and has_contradicting and verdict in {"TRUE", "FALSE"}:
        return "UNVERIFIED"
    if not has_supporting and not has_contradicting and verdict in {"TRUE", "FALSE"}:
        return "UNVERIFIED"
    if verdict not in {"TRUE", "FALSE", "MISLEADING"}:
        return "UNVERIFIED"

    if verdict == "TRUE":
        allowed_stances = {"supporting"}
    elif verdict == "FALSE":
        allowed_stances = {"contradicting"}
    else:  # MISLEADING
        allowed_stances = {"contradicting", "contextual", "supporting"}

    addressing = [
        ev
        for ev in evidence_items
        if ev.get("page_retrieved")
        and ev.get("stance") in allowed_stances
        and ev.get("excerpt") != "Excerpt unavailable"
    ]

    if any(ev.get("source_tier") == "official_gov" for ev in addressing):
        return verdict

    reliable_addressing = [
        ev for ev in addressing if ev.get("source_tier") in {"official_gov", "reliable_news"}
    ]
    if _count_independent_reliable_stories(reliable_addressing) >= 2:
        return verdict

    return "UNVERIFIED"


def _parse_iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    m = _ISO_YMD_RE.match(value.strip())
    if not m:
        return None
    year = int(m.group(1))
    month = int(m.group(2))
    day = int(m.group(3)) if m.group(3) else 1
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _detect_outdated_news(
    extracted_claim: ExtractedClaim,
    evidence_items: List[Dict[str, Any]],
    model_outdated_flag: bool,
) -> bool:
    if model_outdated_flag:
        return True
    # If claim explicitly mentions a past year (e.g. 2021, 2022), don't auto-flag as "old news presented as current"
    current_date = get_current_nepal_date()
    claim_years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", extracted_claim.claim)]
    if any(y < current_date.year for y in claim_years):
        return False

    decisive_dates = [
        _parse_iso_date(ev.get("published_at"))
        for ev in evidence_items
        if ev.get("stance") in {"supporting", "contradicting"}
    ]
    valid_dates = [d for d in decisive_dates if d is not None]
    if valid_dates and all((current_date - d).days > 365 for d in valid_dates):
        return True
    return False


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
        tier = getattr(src, "source_tier", None) or classify_source_tier(src.domain)
        is_social = tier == "social_media" or _is_social_media_domain(src.domain)

        if item:
            excerpt = item.excerpt.strip()
            # Verbatim/normalized-whitespace substring check against fetched page text
            if not src.page_retrieved or not excerpt or not _quote_in_text(excerpt, src.page_text):
                excerpt = "Excerpt unavailable"

            raw_source_name = item.source.strip()
            if not raw_source_name or raw_source_name.lower() in {"primary", "secondary", "unknown", "n/a"}:
                source_name = src.domain
            else:
                source_name = raw_source_name

            stance = item.stance
            source_type = "primary" if tier == "official_gov" else "secondary"
            published_at = (
                _normalize_published_at(item.published_at)
                or getattr(src, "published_at", None)
                or _extract_url_date_hint(src.url)
            )
            default_reason = (
                "दाबीसँग सम्बन्धित स्रोतको मूल्याङ्कन गरिएको छ।"
                if target_language == "ne"
                else "Evaluated against claim."
            )
            reason = _strip_unverified_quotes(item.reason.strip(), src.page_text, src.page_retrieved) or default_reason
        else:
            excerpt = "Excerpt unavailable"
            stance = "inconclusive"
            source_name = src.domain
            source_type = "primary" if tier == "official_gov" else "secondary"
            published_at = getattr(src, "published_at", None) or _extract_url_date_hint(src.url)
            reason = (
                "स्रोत प्राप्त भए पनि विश्लेषण प्रतिवेदनमा वर्गीकरण हुन सकेन।"
                if target_language == "ne"
                else "Source was retrieved but not classified in analysis output."
            )

        # Enforce social media & unverified/title/snippet-only -> inconclusive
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
                "source_tier": tier,
            }
        )

    # Sort evidence by source tier (official_gov -> reliable_news -> other -> social_media)
    evidence_items.sort(key=lambda ev: source_tier_rank(ev.get("source_tier", "other")))

    # Enforce epistemic, quote-recheck, outdated-news & confidence rules in code
    verdict = _enforce_verdict_rule(analysis.verdict, evidence_items)
    confidence = max(0.0, min(1.0, float(analysis.confidence)))

    any_page_retrieved = any(src.page_retrieved for src in retrieved_sources)
    if not any_page_retrieved:
        confidence = min(confidence, 0.5)

    outdated_flag = _detect_outdated_news(extracted_claim, evidence_items, analysis.outdated_flag)
    key_findings = list(analysis.key_findings)
    if outdated_flag:
        outdated_note = (
            "चेतावनी: यस दाबीलाई समर्थन गर्ने स्रोतहरू पुराना वा फरक समयका छन् (पुरानो समाचारलाई हालको जस्तै प्रस्तुत गरिएको हुन सक्छ)।"
            if target_language == "ne"
            else "Warning: Supporting sources are from an earlier date (old news may be presented as current)."
        )
        if outdated_note not in key_findings:
            key_findings.append(outdated_note)

    if verdict == "UNVERIFIED":
        confidence = min(confidence, 0.4)

    logger.info(
        "Analysis complete for claim: verdict=%s, confidence=%.2f, sources=%d, outdated=%s",
        verdict,
        confidence,
        len(evidence_items),
        outdated_flag,
    )
    return AnalyzedClaimResult(
        claim=extracted_claim.claim,
        verdict=verdict,
        confidence=confidence,
        date_place_entity_match=analysis.date_place_entity_match,
        outdated_flag=outdated_flag,
        key_findings=key_findings,
        evidence_items=evidence_items,
    )
