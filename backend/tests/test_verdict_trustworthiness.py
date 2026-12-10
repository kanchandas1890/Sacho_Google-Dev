"""
Tests for Sacho? verdict trustworthiness rules with mocked search and model responses:
1. Source ranking (official Nepal gov > established news/fact-checkers > other > social media; social media alone cannot support a verdict)
2. Code-enforced verdict rule (1 official source OR 2 independent reliable sources; copies of same story count as 1; else UNVERIFIED)
3. Bilingual search (Nepali + English queries and deduplication)
4. Dates (publication date extraction and outdated-news flagging)
5. Quote checking (verbatim check, unverified quote removal, and verdict recheck)
6. Report fields and language (source links, source_tier/type, date, reason in chosen language)
"""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.claim_extractor import ExtractedClaim  # noqa: E402
from app.agents.evidence_analyzer import (  # noqa: E402
    AnalyzedSourceItem,
    ClaimAnalysisOutput,
    analyze_claim_evidence,
)
from app.agents.reporter import ReportOutput, generate_report  # noqa: E402
from app.agents.researcher import (  # noqa: E402
    BilingualQueryOutput,
    RetrievedSource,
    research_claim,
)
from app.agents.source_ranking import classify_source_tier  # noqa: E402
from app.services.safe_fetch import FetchResult, extract_published_at  # noqa: E402


def _make_source(
    ev_id: str,
    domain: str,
    page_text: str,
    title: str = "Sample Article",
    published_at: str = "2026-12-09",
    source_tier: str = "other",
) -> RetrievedSource:
    return RetrievedSource(
        id=ev_id,
        claim_index=0,
        title=title,
        url=f"https://{domain}/article",
        domain=domain,
        page_retrieved=True,
        retrieved_at="2026-12-10T00:00:00+00:00",
        page_text=page_text,
        tavily_content=page_text[:100],
        relevance_score=0.9,
        published_at=published_at,
        source_tier=source_tier,
    )


def test_source_ranking_and_social_media_alone_unverified() -> None:
    claim = ExtractedClaim(claim="Nepal declared tomorrow a national holiday.", places=["Nepal"])
    sources = [
        _make_source(
            "ev_1",
            "facebook.com",
            "Rumor post on Facebook says tomorrow is a holiday in Nepal.",
            source_tier="social_media",
        ),
        _make_source(
            "ev_2",
            "kathmandupost.com",
            "Government officials confirmed tomorrow is a regular working day in Nepal.",
            source_tier="reliable_news",
        ),
        _make_source(
            "ev_3",
            "moha.gov.np",
            "Ministry of Home Affairs notice: tomorrow is not a public holiday.",
            source_tier="official_gov",
        ),
    ]

    mock_analysis = ClaimAnalysisOutput(
        verdict="FALSE",
        confidence=0.9,
        date_place_entity_match="Matches Nepal.",
        outdated_flag=False,
        key_findings=["MOHA confirmed it is not a holiday."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="Facebook",
                stance="supporting",
                source_type="primary",
                published_at="2026-12-09",
                excerpt="Rumor post on Facebook says tomorrow is a holiday in Nepal.",
                reason="Facebook post claims it is a holiday.",
            ),
            AnalyzedSourceItem(
                id="ev_2",
                source="The Kathmandu Post",
                stance="contradicting",
                source_type="secondary",
                published_at="2026-12-09",
                excerpt="Government officials confirmed tomorrow is a regular working day in Nepal.",
                reason="Contradicts the claim.",
            ),
            AnalyzedSourceItem(
                id="ev_3",
                source="Ministry of Home Affairs",
                stance="contradicting",
                source_type="primary",
                published_at="2026-12-09",
                excerpt="Ministry of Home Affairs notice: tomorrow is not a public holiday.",
                reason="Official notice refutes the claim.",
            ),
        ],
    )

    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=mock_analysis):
        result = analyze_claim_evidence(MagicMock(), "mock-model", claim, sources, target_language="en")

    # Ranked order: official_gov -> reliable_news -> social_media
    assert [ev["source_tier"] for ev in result.evidence_items] == [
        "official_gov",
        "reliable_news",
        "social_media",
    ]
    social_ev = result.evidence_items[2]
    assert social_ev["stance"] == "inconclusive"
    assert social_ev["source_type"] == "secondary"
    assert result.verdict == "FALSE"

    # Social media alone must return UNVERIFIED
    social_only_analysis = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.85,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["Viral post"],
        sources=[mock_analysis.sources[0]],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=social_only_analysis):
        social_res = analyze_claim_evidence(MagicMock(), "mock-model", claim, [sources[0]], target_language="en")
    assert social_res.verdict == "UNVERIFIED"


def test_verdict_rule_requires_official_or_two_independent_reliable_sources() -> None:
    claim = ExtractedClaim(claim="Kathmandu Metro banned plastic bags from today.", places=["Kathmandu"])
    text_a = "Kathmandu Metropolitan City announced a ban on single-use plastic bags starting today."
    src_news_1 = _make_source(
        "ev_1",
        "onlinekhabar.com",
        text_a,
        title="Kathmandu Metro bans plastic bags from today",
        source_tier="reliable_news",
    )
    # Copy of the same story on another outlet
    src_news_2_copy = _make_source(
        "ev_2",
        "setopati.com",
        text_a,
        title="Kathmandu Metro bans plastic bags from today",
        source_tier="reliable_news",
    )
    # Distinct independent story
    src_news_2_indep = _make_source(
        "ev_2",
        "kathmandupost.com",
        "City inspectors in Kathmandu began enforcing the new plastic bag prohibition across Ward 1.",
        title="City inspectors enforce new plastic ban in Kathmandu",
        source_tier="reliable_news",
    )

    single_news_output = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.8,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["One news outlet reported it."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="Onlinekhabar",
                stance="supporting",
                source_type="secondary",
                published_at="2026-12-09",
                excerpt=text_a,
                reason="Reports the ban.",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=single_news_output):
        res_single = analyze_claim_evidence(MagicMock(), "mock-model", claim, [src_news_1])
    assert res_single.verdict == "UNVERIFIED"

    # Two copies of the same story count as one -> UNVERIFIED
    copied_output = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.85,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["Two outlets carried identical story."],
        sources=[
            single_news_output.sources[0],
            AnalyzedSourceItem(
                id="ev_2",
                source="Setopati",
                stance="supporting",
                source_type="secondary",
                published_at="2026-12-09",
                excerpt=text_a,
                reason="Identical report.",
            ),
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=copied_output):
        res_copy = analyze_claim_evidence(MagicMock(), "mock-model", claim, [src_news_1, src_news_2_copy])
    assert res_copy.verdict == "UNVERIFIED"

    # Two independent reliable sources -> TRUE allowed
    indep_output = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.85,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["Two independent news outlets confirmed it."],
        sources=[
            single_news_output.sources[0],
            AnalyzedSourceItem(
                id="ev_2",
                source="The Kathmandu Post",
                stance="supporting",
                source_type="secondary",
                published_at="2026-12-09",
                excerpt="City inspectors in Kathmandu began enforcing the new plastic bag prohibition across Ward 1.",
                reason="Independent reporting confirms enforcement.",
            ),
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=indep_output):
        res_indep = analyze_claim_evidence(MagicMock(), "mock-model", claim, [src_news_1, src_news_2_indep])
    assert res_indep.verdict == "TRUE"


def test_bilingual_search_and_deduplication() -> None:
    claim = ExtractedClaim(claim="Nepal Standard Time is UTC+05:45.")
    bilingual = BilingualQueryOutput(
        english_query="Nepal Standard Time is UTC+05:45.",
        nepali_query="नेपालको मानक समय UTC+05:45 हो",
    )

    en_results = {
        "results": [
            {
                "title": "Nepal Standard Time Official",
                "url": "https://www.nepal.gov.np/time?utm_source=test",
                "content": "UTC+05:45",
                "score": 0.9,
            }
        ]
    }
    ne_results = {
        "results": [
            {
                "title": "Nepal Standard Time Official",
                "url": "https://nepal.gov.np/time",
                "content": "UTC+05:45",
                "score": 0.85,
            },
            {
                "title": "नेपालको समय बारे जानकारी",
                "url": "https://onlinekhabar.com/nepal-time",
                "content": "नेपालको मानक समय ५ घण्टा ४५ मिनेट छिटो छ।",
                "score": 0.88,
            },
        ]
    }

    with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
        "app.agents.researcher.generate_structured_response", return_value=bilingual
    ), patch("app.agents.researcher.TavilyClient") as mock_tavily, patch(
        "app.agents.researcher.resolve_final_url", side_effect=lambda u: u.split("?")[0]
    ), patch(
        "app.agents.researcher.fetch_text",
        side_effect=lambda u: FetchResult(
            url=u,
            final_url=u,
            domain="nepal.gov.np" if "nepal.gov.np" in u else "onlinekhabar.com",
            text="Nepal Standard Time is UTC+05:45.",
            page_retrieved=True,
            retrieved_at="2026-12-10T00:00:00+00:00",
        ),
    ):
        mock_tavily.return_value.search.side_effect = [en_results, ne_results]
        sources = research_claim(MagicMock(), "mock-model", 0, claim)

    assert mock_tavily.return_value.search.call_count == 2
    # Duplicate nepal.gov.np URL was deduplicated; 2 unique sources remain, official_gov ranked first
    assert len(sources) == 2
    assert sources[0].domain == "nepal.gov.np"
    assert sources[0].source_tier == "official_gov"
    assert sources[1].domain == "onlinekhabar.com"
    assert sources[1].source_tier == "reliable_news"


def test_publication_date_extraction_and_outdated_flag() -> None:
    html = '<html><head><meta property="article:published_time" content="2021-04-15T10:30:00Z"></head><body>Old news</body></html>'
    pub = extract_published_at(html, "https://onlinekhabar.com/old-story")
    assert pub == "2021-04-15"

    claim = ExtractedClaim(claim="The government is currently imposing a nationwide lockdown.")
    old_gov_source = _make_source(
        "ev_1",
        "moha.gov.np",
        "Nationwide lockdown order issued for April 2021.",
        published_at="2021-04-15",
        source_tier="official_gov",
    )
    analysis_out = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.9,
        date_place_entity_match="Year mismatch",
        outdated_flag=False,
        key_findings=["Notice is from 2021."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="MOHA",
                stance="supporting",
                source_type="primary",
                published_at="2021-04-15",
                excerpt="Nationwide lockdown order issued for April 2021.",
                reason="Old 2021 notice.",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=analysis_out):
        res = analyze_claim_evidence(MagicMock(), "mock-model", claim, [old_gov_source], target_language="en")

    assert res.outdated_flag is True
    assert res.evidence_items[0]["published_at"] == "2021-04-15"
    assert any("earlier date" in kf.lower() for kf in res.key_findings)


def test_quote_checking_removes_unverified_quotes_and_rechecks_verdict() -> None:
    claim = ExtractedClaim(claim="Nepal raised the minimum wage to NPR 25,000.")
    gov_src = _make_source(
        "ev_1",
        "moless.gov.np",
        "The Ministry published the annual labor gazette without specifying NPR 25,000.",
        source_tier="official_gov",
    )
    fabricated_out = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.95,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["Wage raised."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="MOLESS",
                stance="supporting",
                source_type="primary",
                published_at="2026-12-01",
                excerpt="Minimum wage is now officially NPR 25,000 across Nepal.",  # Not in page_text!
                reason='The notice states "Minimum wage is now officially NPR 25,000 across Nepal."',
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=fabricated_out):
        res = analyze_claim_evidence(MagicMock(), "mock-model", claim, [gov_src], target_language="en")

    assert res.evidence_items[0]["excerpt"] == "Excerpt unavailable"
    assert "[unverified quote removed]" in res.evidence_items[0]["reason"]
    assert res.evidence_items[0]["stance"] == "inconclusive"
    assert res.verdict == "UNVERIFIED"


def test_report_includes_required_fields_in_chosen_language() -> None:
    claim = ExtractedClaim(claim="नेपालको मानक समय UTC+05:45 हो।")
    gov_src = _make_source(
        "ev_1",
        "nepal.gov.np",
        "नेपालको मानक समय UTC+05:45 निर्धारण गरिएको छ।",
        published_at="2026-11-01",
        source_tier="official_gov",
    )
    analysis_out = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.95,
        date_place_entity_match="सबै विवरण मिल्दछन्।",
        outdated_flag=False,
        key_findings=["आधिकारिक सरकारी स्रोतले पुष्टि गरेको छ।"],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="नेपाल सरकार",
                stance="supporting",
                source_type="primary",
                published_at="2026-11-01",
                excerpt="नेपालको मानक समय UTC+05:45 निर्धारण गरिएको छ।",
                reason="आधिकारिक सरकारी वेबसाइटमा स्पष्ट उल्लेख छ।",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=analysis_out):
        analyzed = analyze_claim_evidence(MagicMock(), "mock-model", claim, [gov_src], target_language="ne")

    mock_report = ReportOutput(
        summary="आधिकारिक सरकारी स्रोत अनुसार दाबी सत्य हो।",
        claim_explanations=["नेपाल सरकारको आधिकारिक सूचनाले समय UTC+05:45 भएको पुष्टि गर्छ।"],
        limitations=[],
    )
    with patch("app.agents.reporter.generate_structured_response", return_value=mock_report):
        report = generate_report(MagicMock(), "mock-model", "ne", [analyzed])

    ev = analyzed.evidence_items[0]
    assert ev["url"] == "https://nepal.gov.np/article"
    assert ev["source_tier"] == "official_gov"
    assert ev["source_type"] == "primary"
    assert ev["published_at"] == "2026-11-01"
    assert "आधिकारिक" in ev["reason"]
    assert "पुष्टि" in report.claim_explanations[0]


def test_lookalike_domains_not_trusted_as_official_or_reliable() -> None:
    assert classify_source_tier("moha.gov.np.evil.com") == "other"
    assert classify_source_tier("fake-onlinekhabar.com") == "other"
    assert classify_source_tier("kathmandupost.com.example.org") == "other"
    assert classify_source_tier("moha.gov.np") == "official_gov"
    assert classify_source_tier("www.onlinekhabar.com") == "reliable_news"

    claim = ExtractedClaim(claim="Nepal declared a new national holiday.")
    lookalike_src = _make_source(
        "ev_1",
        "moha.gov.np.evil.com",
        "Fake notice claiming tomorrow is a public holiday across Nepal.",
        source_tier="other",
    )
    analysis_out = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.9,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["Lookalike site claimed holiday."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="Fake MOHA",
                stance="supporting",
                source_type="primary",
                published_at="2026-12-09",
                excerpt="Fake notice claiming tomorrow is a public holiday across Nepal.",
                reason="Claims holiday.",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=analysis_out):
        res = analyze_claim_evidence(MagicMock(), "mock-model", claim, [lookalike_src])

    assert res.evidence_items[0]["source_tier"] == "other"
    assert res.evidence_items[0]["source_type"] == "secondary"
    assert res.verdict == "UNVERIFIED"


def test_conflicting_official_and_reliable_sources_return_unverified() -> None:
    claim = ExtractedClaim(claim="The new highway toll starts today.")
    src_sup = _make_source(
        "ev_1",
        "moha.gov.np",
        "Highway toll collection starts today on the main route.",
        source_tier="official_gov",
    )
    src_con = _make_source(
        "ev_2",
        "kathmandupost.com",
        "Officials postponed the highway toll collection until next month.",
        source_tier="reliable_news",
    )
    analysis_out = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.85,
        date_place_entity_match="Matches",
        outdated_flag=False,
        key_findings=["Sources conflict."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="MOHA",
                stance="supporting",
                source_type="primary",
                published_at="2026-12-10",
                excerpt="Highway toll collection starts today on the main route.",
                reason="Supports start today.",
            ),
            AnalyzedSourceItem(
                id="ev_2",
                source="The Kathmandu Post",
                stance="contradicting",
                source_type="secondary",
                published_at="2026-12-10",
                excerpt="Officials postponed the highway toll collection until next month.",
                reason="Reports postponement.",
            ),
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=analysis_out):
        res = analyze_claim_evidence(MagicMock(), "mock-model", claim, [src_sup, src_con])

    assert res.verdict == "UNVERIFIED"
    assert res.confidence <= 0.4


def test_nepali_quote_matching_with_whitespace_and_fabrication() -> None:
    claim = ExtractedClaim(claim="नेपाल सरकारले नयाँ शैक्षिक पात्रो जारी गरेको छ।")
    page_text = "शिक्षा मन्त्रालयले\n  नयाँ शैक्षिक पात्रो २०८३  सार्वजनिक\tगरेको छ।"
    gov_src = _make_source(
        "ev_1",
        "moest.gov.np",
        page_text,
        source_tier="official_gov",
    )
    valid_nepali = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.9,
        date_place_entity_match="मिल्छ",
        outdated_flag=False,
        key_findings=["पुष्टि भयो"],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="शिक्षा मन्त्रालय",
                stance="supporting",
                source_type="primary",
                published_at="2026-12-01",
                excerpt="शिक्षा मन्त्रालयले नयाँ शैक्षिक पात्रो २०८३ सार्वजनिक गरेको छ।",
                reason="आधिकारिक सूचनामा उल्लेख छ।",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=valid_nepali):
        res_ok = analyze_claim_evidence(MagicMock(), "mock-model", claim, [gov_src], target_language="ne")
    assert res_ok.verdict == "TRUE"
    assert res_ok.evidence_items[0]["excerpt"] != "Excerpt unavailable"

    fake_nepali = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.9,
        date_place_entity_match="मिल्छ",
        outdated_flag=False,
        key_findings=["पुष्टि भयो"],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="शिक्षा मन्त्रालय",
                stance="supporting",
                source_type="primary",
                published_at="2026-12-01",
                excerpt="मन्त्रालयले सबै विद्यालय एक महिना बन्द गर्ने निर्णय गरेको छ।",
                reason="सूचनामा उल्लेख छ।",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=fake_nepali):
        res_fake = analyze_claim_evidence(MagicMock(), "mock-model", claim, [gov_src], target_language="ne")
    assert res_fake.evidence_items[0]["excerpt"] == "Excerpt unavailable"
    assert res_fake.evidence_items[0]["stance"] == "inconclusive"
    assert res_fake.verdict == "UNVERIFIED"


def test_bikram_sambat_and_unknown_dates() -> None:
    claim_bs = ExtractedClaim(
        claim="२०८३ सालमा नेपाल सरकारले नयाँ कर नीति लागू गरेको छ।",
        dates=["२०८३", "2083 BS"],
    )
    src_unknown_date = _make_source(
        "ev_1",
        "mof.gov.np",
        "अर्थ मन्त्रालयले २०८३ सालको नयाँ कर नीति कार्यान्वयनमा ल्याएको जनाएको छ।",
        published_at=None,
        source_tier="official_gov",
    )
    # Override published_at to None to simulate unknown publication date
    src_unknown_date.published_at = None

    analysis_out = ClaimAnalysisOutput(
        verdict="TRUE",
        confidence=0.85,
        date_place_entity_match="BS year matches",
        outdated_flag=False,
        key_findings=["Official MOF notice."],
        sources=[
            AnalyzedSourceItem(
                id="ev_1",
                source="Ministry of Finance",
                stance="supporting",
                source_type="primary",
                published_at=None,
                excerpt="अर्थ मन्त्रालयले २०८३ सालको नयाँ कर नीति कार्यान्वयनमा ल्याएको जनाएको छ।",
                reason="अर्थ मन्त्रालयको आधिकारिक सूचनामा उल्लेख छ।",
            )
        ],
    )
    with patch("app.agents.evidence_analyzer.generate_structured_response", return_value=analysis_out):
        res = analyze_claim_evidence(MagicMock(), "mock-model", claim_bs, [src_unknown_date], target_language="ne")

    assert res.evidence_items[0]["published_at"] is None
    assert res.outdated_flag is False
    assert res.verdict == "TRUE"
