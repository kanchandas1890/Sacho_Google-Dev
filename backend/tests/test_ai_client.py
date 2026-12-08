import unittest
from unittest.mock import MagicMock

from app.agents.claim_extractor import ClaimExtractionResult
from app.agents.gemini_client import generate_structured_response


class TestNvidiaStructuredResponses(unittest.TestCase):
    def test_response_is_validated_against_schema(self) -> None:
        client = MagicMock()
        client.chat.completions.create.return_value.choices[0].message.content = (
            '{"detected_language":"ne","claims":[]}'
        )

        result = generate_structured_response(
            client=client,
            model="nvidia/test-model",
            prompt="Extract claims.",
            response_schema=ClaimExtractionResult,
        )

        self.assertEqual(result.detected_language, "ne")
        self.assertEqual(result.claims, [])
        request = client.chat.completions.create.call_args.kwargs
        self.assertEqual(request["response_format"]["type"], "json_schema")
        self.assertEqual(request["response_format"]["json_schema"]["name"], "ClaimExtractionResult")


if __name__ == "__main__":
    unittest.main()
