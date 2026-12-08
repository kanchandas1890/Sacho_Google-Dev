from datetime import date
import unittest
from unittest.mock import MagicMock, patch

from app.agents.claim_extractor import ClaimExtractionResult, ExtractedClaim, extract_claims


class TestClaimExtractorQuestionHandling(unittest.TestCase):
    @patch("app.agents.claim_extractor.generate_structured_response")
    def test_date_bound_holiday_questions_are_investigated(
        self, generate_response: MagicMock
    ) -> None:
        model_result = ClaimExtractionResult(
            detected_language="en",
            claims=[
                ExtractedClaim(
                    claim="Tomorrow (2026-12-09, Tuesday) is a public holiday in Nepal.",
                    dates=["tomorrow", "2026-12-09", "Tuesday"],
                ),
                ExtractedClaim(
                    claim="Is 2026-12-09 a public holiday in Nepal?",
                    dates=["2026-12-09"],
                    places=["Nepal"],
                ),
            ],
        )
        generate_response.return_value = model_result

        with patch(
            "app.agents.claim_extractor.get_current_nepal_date",
            return_value=date(2026, 12, 8),
        ):
            result = extract_claims(
                client=MagicMock(),
                model="nvidia/test-model",
                original_input="is tomorrow is holiday",
            )

        prompt = generate_response.call_args.kwargs["prompt"]
        self.assertIn("including direct questions", prompt)
        self.assertIn("does not make a factual question non-checkable", prompt)
        self.assertIn("Tomorrow ([weekday], [resolved YYYY-MM-DD date])", prompt)
        self.assertEqual(len(result.claims), 1)
        self.assertEqual(
            result.claims[0].claim,
            "Tomorrow (Wednesday, 2026-12-09) is a public holiday in Nepal.",
        )
        self.assertEqual(result.claims[0].dates, ["tomorrow", "Wednesday", "2026-12-09"])
        self.assertEqual(result.claims[0].places, ["Nepal"])

    @patch("app.agents.claim_extractor.generate_structured_response")
    def test_statement_and_question_versions_are_deduplicated(
        self, generate_response: MagicMock
    ) -> None:
        generate_response.return_value = ClaimExtractionResult(
            detected_language="en",
            claims=[
                ExtractedClaim(
                    claim="Saturday and Sunday are weekly holidays for government offices in Nepal."
                ),
                ExtractedClaim(
                    claim="Are Saturday and Sunday weekly holidays for government offices in Nepal?"
                ),
            ],
        )

        result = extract_claims(
            client=MagicMock(),
            model="nvidia/test-model",
            original_input="Are Saturday and Sunday weekly holidays for government offices in Nepal?",
        )

        self.assertEqual(len(result.claims), 1)

    @patch("app.agents.claim_extractor.generate_structured_response")
    def test_nepali_relative_holiday_question_gets_local_date(
        self, generate_response: MagicMock
    ) -> None:
        generate_response.return_value = ClaimExtractionResult(
            detected_language="ne",
            claims=[],
        )

        with patch(
            "app.agents.claim_extractor.get_current_nepal_date",
            return_value=date(2026, 12, 8),
        ):
            result = extract_claims(
                client=MagicMock(),
                model="nvidia/test-model",
                original_input="भोलि बिदा हो?",
            )

        self.assertEqual(len(result.claims), 1)
        self.assertEqual(
            result.claims[0].claim,
            "भोलि (बुधबार, 2026-12-09) नेपालमा सार्वजनिक बिदा छ।",
        )


if __name__ == "__main__":
    unittest.main()
