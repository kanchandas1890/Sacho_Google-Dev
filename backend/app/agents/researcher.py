"""
Stage 2: Research Agent.
Queries Tavily Search API for each claim, fetches each source page via safe_fetch,
and preserves Tavily metadata (title, url, content, relevance score) for evidence analysis.
"""

from dataclasses import dataclass
import logging
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from openai import OpenAI
from pydantic import BaseModel, Field
from tavily import TavilyClient

from app.agents.claim_extractor import ExtractedClaim
from app.agents.gemini_client import (
    ConfigurationError,
    PipelineError,
    QuotaExceededError,
    generate_structured_response,
    get_current_date_context,
    get_current_nepal_date,
)
from app.agents.source_ranking import classify_source_tier, source_tier_rank
from app.config import settings
from app.services.safe_fetch import fetch_text, resolve_final_url

logger = logging.getLogger(__name__)

MAX_SOURCES_PER_CLAIM = 5
TAVILY_TIMEOUT_SECONDS = 20.0
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_TRACKING_QUERY_PREFIXES = ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid")


class BilingualQueryOutput(BaseModel):
    english_query: str = Field(description="Concise search query in English")
    nepali_query: str = Field(description="Concise search query in Nepali (Devanagari)")


@dataclass
class RetrievedSource:
    id: str
    claim_index: int
    title: str
    url: str
    domain: str
    page_retrieved: bool
    retrieved_at: Optional[str]
    page_text: str
    tavily_content: str = ""
    relevance_score: Optional[float] = None
    published_at: Optional[str] = None
    source_tier: str = "other"


def _get_tavily_api_key() -> str:
    api_key = (os.getenv("TAVILY_API_KEY") or settings.TAVILY_API_KEY or "").strip()
    if not api_key:
        raise ConfigurationError(
            "TAVILY_API_KEY is not configured. Please set TAVILY_API_KEY in backend/.env."
        )
    return api_key


def _extract_domain(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _canonicalize_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = (parsed.netloc or "").lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or "/"
    filtered_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not k.lower().startswith(_TRACKING_QUERY_PREFIXES)
    ]
    query = urlencode(filtered_params)
    return urlunparse((scheme, netloc, path, "", query, ""))


def _normalize_title_key(title: str) -> str:
    return re.sub(r"\W+", " ", (title or "").casefold()).strip()


def _build_bilingual_queries(
    client: Optional[OpenAI],
    model: str,
    primary_query: str,
    is_holiday_query: bool,
) -> List[str]:
    """Return [primary_query, secondary_language_query] deduplicated, when client is available."""
    queries = [primary_query]
    if client is None:
        return queries

    has_nepali = bool(_DEVANAGARI_RE.search(primary_query))
    prompt = (
        "Generate concise web search queries for fact-checking the claim below in BOTH English and Nepali (Devanagari).\n"
        "Preserve proper nouns, dates, and Nepal context.\n"
        f"Claim/Query: {primary_query}"
    )
    try:
        translated = generate_structured_response(
            client=client,
            model=model,
            prompt=prompt,
            response_schema=BilingualQueryOutput,
            temperature=0.0,
        )
        secondary = translated.english_query.strip() if has_nepali else translated.nepali_query.strip()
        if secondary and secondary.casefold() != primary_query.casefold():
            if is_holiday_query and not has_nepali and "नेपाल" not in secondary:
                secondary = f"{secondary} नेपाल सरकार बिदा"
            queries.append(secondary)
    except Exception as exc:
        logger.debug("Bilingual query generation skipped (%s); using primary query only.", type(exc).__name__)

    return queries


def research_claim(
    client: Optional[OpenAI],
    model: str,
    claim_index: int,
    extracted_claim: ExtractedClaim,
    evidence_counter_start: int = 1,
) -> List[RetrievedSource]:
    """
    Search Tavily for a single claim and fetch each resulting page via safe_fetch.
    Preserves title, url, content, and relevance_score for downstream evidence analysis.
    """
    api_key = _get_tavily_api_key()
    tavily_client = TavilyClient(api_key=api_key)

    query = extracted_claim.claim.strip()
    if not query:
        logger.warning("Empty claim text at index %d; skipping Tavily search.", claim_index)
        return []

    date_hint = " ".join(d for d in extracted_claim.dates if d.strip())
    if date_hint:
        query = f"{query} ({date_hint})"
    normalized_query = query.casefold()
    is_holiday_query = any(
        term in normalized_query
        for term in ("holiday", "day off", "weekend", "weekly", "साप्ताहिक", "बिदा", "छुट्टी")
    )
    search_options = {}
    if is_holiday_query:
        current_date = get_current_nepal_date().isoformat()
        if "weekend" in normalized_query or "weekly" in normalized_query or "साप्ताहिक" in normalized_query:
            query = (
                f"{query} Nepal current government office weekly holiday "
                f"Saturday Sunday policy as of {current_date}"
            )
        else:
            query = (
                f"{query} Nepal Ministry of Home Affairs official public "
                f"holiday schedule as of {current_date}"
            )
        search_options = {
            "include_domains": ["moha.gov.np", "rajpatra.dop.gov.np", "opmcm.gov.np"],
            "include_domains_mode": "prefer",
        }
    logger.debug("Researching claim %d (%s)", claim_index, get_current_date_context())

    queries = _build_bilingual_queries(client, model, query, is_holiday_query)
    raw_results: List[Dict[str, Any]] = []
    seen_raw_urls: Set[str] = set()
    seen_titles: Set[str] = set()

    for q in queries:
        try:
            response = tavily_client.search(
                query=q,
                search_depth="advanced",
                max_results=MAX_SOURCES_PER_CLAIM,
                timeout=TAVILY_TIMEOUT_SECONDS,
                **search_options,
            )
        except Exception as exc:
            msg = str(exc).lower()
            logger.warning("Tavily search failed for claim %d (%s).", claim_index, type(exc).__name__)
            if isinstance(exc, TimeoutError) or "timeout" in msg or "timed out" in msg:
                raise PipelineError(
                    "Web search timed out while contacting Tavily Search API. Please try again."
                ) from exc
            if any(tok in msg for tok in ("429", "rate limit", "quota", "too many requests")):
                raise QuotaExceededError(
                    "Search service quota or rate limit exceeded. Please wait a moment and try again."
                ) from exc
            raise PipelineError(
                f"Web search failed while contacting Tavily Search API ({type(exc).__name__})."
            ) from exc

        for item in (response or {}).get("results") or []:
            raw_url = (item.get("url") or "").strip()
            if not raw_url:
                continue
            canon_url = _canonicalize_url(raw_url)
            title_key = _normalize_title_key(item.get("title") or "")
            if canon_url in seen_raw_urls or (title_key and title_key in seen_titles):
                continue
            seen_raw_urls.add(canon_url)
            if title_key:
                seen_titles.add(title_key)
            raw_results.append(item)

    if not raw_results:
        logger.info("Tavily returned no results for claim %d.", claim_index)
        return []

    # Sort candidates by source tier (official_gov -> reliable_news -> other -> social_media), then Tavily score
    def _candidate_sort_key(item: Dict[str, Any]) -> Tuple[int, float]:
        domain = _extract_domain((item.get("url") or "").strip())
        tier = classify_source_tier(domain)
        score = item.get("score")
        score_val = float(score) if isinstance(score, (int, float)) else 0.0
        return (source_tier_rank(tier), -score_val)

    raw_results.sort(key=_candidate_sort_key)

    sources: List[RetrievedSource] = []
    seen_urls: Set[str] = set()

    for item in raw_results:
        if len(sources) >= MAX_SOURCES_PER_CLAIM:
            break

        raw_url = (item.get("url") or "").strip()
        if not raw_url:
            continue

        resolved_url = resolve_final_url(raw_url)
        if not resolved_url:
            continue
        canon_resolved = _canonicalize_url(resolved_url)
        if canon_resolved in seen_urls:
            continue
        seen_urls.add(canon_resolved)

        title = (item.get("title") or "").strip() or "Untitled Source"
        content = (item.get("content") or "").strip()
        raw_score = item.get("score")
        relevance_score = float(raw_score) if isinstance(raw_score, (int, float)) else None

        fetch_res = fetch_text(resolved_url)
        domain = fetch_res.domain or _extract_domain(resolved_url)
        source_tier = classify_source_tier(domain)

        sources.append(
            RetrievedSource(
                id="",
                claim_index=claim_index,
                title=title,
                url=fetch_res.final_url or resolved_url,
                domain=domain,
                page_retrieved=fetch_res.page_retrieved,
                retrieved_at=fetch_res.retrieved_at,
                page_text=fetch_res.text if fetch_res.page_retrieved else "",
                tavily_content=content,
                relevance_score=relevance_score,
                published_at=fetch_res.published_at,
                source_tier=source_tier,
            )
        )

    # Final rank after redirects/domain resolution and assign sequential evidence IDs
    sources.sort(key=lambda s: (source_tier_rank(s.source_tier), -(s.relevance_score or 0.0)))
    for offset, src in enumerate(sources):
        src.id = f"ev_{evidence_counter_start + offset}"

    logger.info(
        "Research complete for claim %d: tavily_results=%d, sources=%d, retrieved_pages=%d",
        claim_index,
        len(raw_results),
        len(sources),
        sum(1 for s in sources if s.page_retrieved),
    )
    return sources
