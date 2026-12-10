"""
Source tier classification and ranking helpers for Sacho?.

Tiers (from highest to lowest trust):
1. official_gov: Official Nepal government (.gov.np, .mil.np, nrb.org.np) and major international official bodies (who.int, un.org).
2. reliable_news: Established Nepal and international newsrooms and fact-checking organizations.
3. other: General web sources not in official_gov, reliable_news, or social_media.
4. social_media: Social media platforms (never sufficient on their own for a verdict).
"""

from typing import Literal

SourceTier = Literal["official_gov", "reliable_news", "other", "social_media"]

OFFICIAL_EXACT_DOMAINS = {
    "nrb.org.np",
    "who.int",
    "un.org",
    "worldbank.org",
}

RELIABLE_NEWS_AND_FACTCHECK_DOMAINS = {
    # Fact-checkers
    "nepalcheck.org",
    "nepalfactcheck.org",
    "southasiacheck.org",
    "factcheck.org",
    "snopes.com",
    "politifact.com",
    "altnews.in",
    "boomlive.in",
    "factcheck.afp.com",
    # Established Nepal news
    "kathmandupost.com",
    "ekantipur.com",
    "kantipurdaily.com",
    "onlinekhabar.com",
    "setopati.com",
    "ratopati.com",
    "nagariknews.nagariknetwork.com",
    "myrepublica.nagariknetwork.com",
    "thehimalayantimes.com",
    "risingnepaldaily.com",
    "gorkhapatraonline.com",
    "annapurnapost.com",
    "pahilopost.com",
    "nepalkhabar.com",
    "himalkhabar.com",
    "nepalitimes.com",
    "nayapatrikadaily.com",
    "khabarhub.com",
    "deshsanchar.com",
    "ukeraa.com",
    "shilapatra.com",
    "lokaantar.com",
    "baahrakhari.com",
    "nepallive.com",
    # International wire & established news
    "bbc.com",
    "bbc.co.uk",
    "reuters.com",
    "apnews.com",
    "aljazeera.com",
    "theguardian.com",
    "nytimes.com",
}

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

TIER_ORDER = {
    "official_gov": 0,
    "reliable_news": 1,
    "other": 2,
    "social_media": 3,
}


def _matches_domain_set(domain: str, domain_set: set[str]) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in domain_set)


def classify_source_tier(domain: str) -> SourceTier:
    """Classify a normalized domain into official_gov, reliable_news, other, or social_media."""
    d = (domain or "").lower().strip()
    if d.startswith("www."):
        d = d[4:]
    if not d:
        return "other"

    if d.endswith(".gov.np") or d.endswith(".mil.np") or _matches_domain_set(d, OFFICIAL_EXACT_DOMAINS):
        return "official_gov"
    if _matches_domain_set(d, SOCIAL_MEDIA_DOMAINS):
        return "social_media"
    if _matches_domain_set(d, RELIABLE_NEWS_AND_FACTCHECK_DOMAINS):
        return "reliable_news"
    return "other"


def source_tier_rank(tier: str) -> int:
    """Return sort rank (lower is higher priority)."""
    return TIER_ORDER.get(tier, 2)


def is_social_media_domain(domain: str) -> bool:
    return classify_source_tier(domain) == "social_media"
