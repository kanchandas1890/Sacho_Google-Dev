"""
Unit/integration tests for Tavily Search API integration in researcher.py
and downstream evidence_analyzer.py.
"""

import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.claim_extractor import ExtractedClaim  # noqa: E402
from app.agents.evidence_analyzer import analyze_claim_evidence  # noqa: E402
from app.agents.gemini_client import ConfigurationError, PipelineError  # noqa: E402
from app.agents.researcher import research_claim  # noqa: E402
from app.services.safe_fetch import FetchResult  # noqa: E402


class TestTavilySearchIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.claim = ExtractedClaim(
            claim="Nepal's standard time is UTC+05:45.",
            entities=["Nepal"],
            dates=[],
            places=["Nepal"],
        )

    def test_missing_tavily_api_key_raises_configuration_error(self) -> None:
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}, clear=False), patch(
            "app.agents.researcher.settings.TAVILY_API_KEY", ""
        ):
            with self.assertRaises(ConfigurationError):
                research_claim(
                    client=None,
                    model="gemini-2.5-flash",
                    claim_index=0,
                    extracted_claim=self.claim,
                )

    def test_tavily_api_failure_raises_pipeline_error(self) -> None:
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
            "app.agents.researcher.TavilyClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.search.side_effect = RuntimeError("network down")
            with self.assertRaises(PipelineError):
                research_claim(
                    client=None,
                    model="gemini-2.5-flash",
                    claim_index=0,
                    extracted_claim=self.claim,
                )

    def test_holiday_search_includes_date_and_official_source_context(self) -> None:
        claim = ExtractedClaim(
            claim="Tomorrow is a public holiday in Nepal.",
            entities=[],
            dates=["2026-12-09", "Wednesday"],
            places=["Nepal"],
        )
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
            "app.agents.researcher.TavilyClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.search.return_value = {"results": []}

            research_claim(
                client=None,
                model="nvidia/test-model",
                claim_index=0,
                extracted_claim=claim,
            )

        query = mock_client_cls.return_value.search.call_args.kwargs["query"]
        self.assertIn("2026-12-09", query)
        self.assertIn("Nepal Ministry of Home Affairs official public holiday schedule", query)
        self.assertIn("moha.gov.np", mock_client_cls.return_value.search.call_args.kwargs["include_domains"])
        self.assertEqual(
            mock_client_cls.return_value.search.call_args.kwargs["include_domains_mode"],
            "prefer",
        )

    def test_weekend_search_includes_current_nepal_policy_date(self) -> None:
        claim = ExtractedClaim(
            claim="Saturday and Sunday are weekly holidays in Nepal.",
            entities=[],
            dates=[],
            places=["Nepal"],
        )
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
            "app.agents.researcher.TavilyClient"
        ) as mock_client_cls, patch(
            "app.agents.researcher.get_current_nepal_date",
            return_value=date(2026, 12, 8),
        ):
            mock_client_cls.return_value.search.return_value = {"results": []}

            research_claim(
                client=None,
                model="nvidia/test-model",
                claim_index=0,
                extracted_claim=claim,
            )

        query = mock_client_cls.return_value.search.call_args.kwargs["query"]
        self.assertIn("current government office weekly holiday", query)
        self.assertIn("as of 2026-12-08", query)

    def test_empty_tavily_results_returns_empty_and_unverified(self) -> None:
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
            "app.agents.researcher.TavilyClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.search.return_value = {"results": []}
            sources = research_claim(
                client=None,
                model="gemini-2.5-flash",
                claim_index=0,
                extracted_claim=self.claim,
            )
            self.assertEqual(sources, [])

            analysis = analyze_claim_evidence(
                client=MagicMock(),
                model="gemini-2.5-flash",
                extracted_claim=self.claim,
                retrieved_sources=sources,
            )
            self.assertEqual(analysis.verdict, "UNVERIFIED")
            self.assertEqual(analysis.evidence_items, [])

    def test_tavily_results_preserved_and_passed_to_nvidia(self) -> None:
        sample_url = "https://www.nepal.gov.np/time-zone"
        sample_page_text = "Nepal Standard Time (NPT) is UTC+05:45 across the country."
        tavily_payload = {
            "results": [
                {
                    "title": "Nepal Time Zone Official Info",
                    "url": sample_url,
                    "content": "Official Nepal Standard Time is 5 hours 45 minutes ahead of UTC.",
                    "score": 0.94,
                }
            ]
        }
        fake_fetch = FetchResult(
            url=sample_url,
            final_url=sample_url,
            domain="nepal.gov.np",
            text=sample_page_text,
            page_retrieved=True,
            retrieved_at="2026-12-07T12:00:00+00:00",
            error=None,
        )

        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
            "app.agents.researcher.TavilyClient"
        ) as mock_client_cls, patch(
            "app.agents.researcher.resolve_final_url", return_value=sample_url
        ), patch(
            "app.agents.researcher.fetch_text", return_value=fake_fetch
        ):
            mock_client_cls.return_value.search.return_value = tavily_payload
            sources = research_claim(
                client=None,
                model="gemini-2.5-flash",
                claim_index=0,
                extracted_claim=self.claim,
            )

        self.assertEqual(len(sources), 1)
        src = sources[0]
        self.assertEqual(src.title, "Nepal Time Zone Official Info")
        self.assertEqual(src.url, sample_url)
        self.assertAlmostEqual(src.relevance_score, 0.94)
        self.assertIn("5 hours 45 minutes", src.tavily_content)

        # Verify the NVIDIA client receives Tavily fields and preserves the source URL.
        nvidia_client = MagicMock()
        nvidia_client.chat.completions.create.return_value.choices[0].message.content = (
            '{"verdict": "TRUE", "confidence": 0.95, '
            '"date_place_entity_match": "Matches Nepal", '
            '"outdated_flag": false, '
            '"key_findings": ["Confirmed UTC+05:45"], '
            '"sources": [{"id": "ev_1", "source": "Government of Nepal", '
            '"stance": "supporting", "source_type": "primary", '
            '"published_at": null, '
            '"excerpt": "Nepal Standard Time (NPT) is UTC+05:45 across the country.", '
            '"reason": "Official confirmation."}]}'
        )

        analyzed = analyze_claim_evidence(
            client=nvidia_client,
            model="gemini-2.5-flash",
            extracted_claim=self.claim,
            retrieved_sources=sources,
        )
        prompt_sent = nvidia_client.chat.completions.create.call_args.kwargs["messages"][0]["content"]
        self.assertIn("Relevance Score: 0.9400", prompt_sent)
        self.assertIn("Tavily Search Content:", prompt_sent)
        self.assertIn(sample_url, prompt_sent)
        self.assertEqual(analyzed.verdict, "TRUE")
        self.assertEqual(analyzed.evidence_items[0]["url"], sample_url)

    def test_tavily_search_passes_explicit_timeout_and_handles_timeout(self) -> None:
        from app.agents.researcher import TAVILY_TIMEOUT_SECONDS

        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}, clear=False), patch(
            "app.agents.researcher.TavilyClient"
        ) as mock_client_cls:
            mock_client_cls.return_value.search.return_value = {"results": []}
            research_claim(
                client=None,
                model="mock-model",
                claim_index=0,
                extracted_claim=self.claim,
            )
            self.assertEqual(
                mock_client_cls.return_value.search.call_args.kwargs.get("timeout"),
                TAVILY_TIMEOUT_SECONDS,
            )

            mock_client_cls.return_value.search.side_effect = TimeoutError("Read timed out")
            with self.assertRaises(PipelineError) as ctx:
                research_claim(
                    client=None,
                    model="mock-model",
                    claim_index=0,
                    extracted_claim=self.claim,
                )
            self.assertIn("timed out", ctx.exception.user_message.lower())


if __name__ == "__main__":
    unittest.main()
