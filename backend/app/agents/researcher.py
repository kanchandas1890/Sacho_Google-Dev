"""
Stage 2: Research Agent.
Queries Tavily Search API for each claim, fetches each source page via safe_fetch,
and preserves Tavily metadata (title, url, content, relevance score) for evidence analysis.
"""

from dataclasses import dataclass
import logging
import os
from typing import List, Optional, Set
from urllib.parse import urlparse

from openai import OpenAI
from tavily import TavilyClient

from app.agents.claim_extractor import ExtractedClaim
from app.agents.gemini_client import (
    ConfigurationError,
    PipelineError,
    QuotaExceededError,
    get_current_date_context,
    get_current_nepal_date,
)
from app.config import settings
from app.services.safe_fetch import fetch_text, resolve_final_url

logger = logging.getLogger(__name__)

MAX_SOURCES_PER_CLAIM = 5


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

    try:
        response = tavily_client.search(
            query=query,
            search_depth="advanced",
            max_results=MAX_SOURCES_PER_CLAIM,
            **search_options,
        )
    except Exception as exc:
        msg = str(exc).lower()
        logger.warning("Tavily search failed for claim %d (%s).", claim_index, type(exc).__name__)
        if any(tok in msg for tok in ("429", "rate limit", "quota", "too many requests")):
            raise QuotaExceededError(
                "Search service quota or rate limit exceeded. Please wait a moment and try again."
            ) from exc
        raise PipelineError(
            f"Web search failed while contacting Tavily Search API ({type(exc).__name__})."
        ) from exc

    raw_results = (response or {}).get("results") or []
    if not raw_results:
        logger.info("Tavily returned no results for claim %d.", claim_index)
        return []

    sources: List[RetrievedSource] = []
    seen_urls: Set[str] = set()
    ev_num = evidence_counter_start

    for item in raw_results:
        if len(sources) >= MAX_SOURCES_PER_CLAIM:
            break

        raw_url = (item.get("url") or "").strip()
        if not raw_url:
            continue

        resolved_url = resolve_final_url(raw_url)
        if not resolved_url or resolved_url in seen_urls:
            continue
        seen_urls.add(resolved_url)

        title = (item.get("title") or "").strip() or "Untitled Source"
        content = (item.get("content") or "").strip()
        raw_score = item.get("score")
        relevance_score = float(raw_score) if isinstance(raw_score, (int, float)) else None

        fetch_res = fetch_text(resolved_url)
        domain = fetch_res.domain or _extract_domain(resolved_url)

        sources.append(
            RetrievedSource(
                id=f"ev_{ev_num}",
                claim_index=claim_index,
                title=title,
                url=fetch_res.final_url or resolved_url,
                domain=domain,
                page_retrieved=fetch_res.page_retrieved,
                retrieved_at=fetch_res.retrieved_at,
                page_text=fetch_res.text if fetch_res.page_retrieved else "",
                tavily_content=content,
                relevance_score=relevance_score,
            )
        )
        ev_num += 1

    logger.info(
        "Research complete for claim %d: tavily_results=%d, sources=%d, retrieved_pages=%d",
        claim_index,
        len(raw_results),
        len(sources),
        sum(1 for s in sources if s.page_retrieved),
    )
    return sources
