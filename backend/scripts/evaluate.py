"""
Evaluation script for Sacho? fact-checking pipeline.

Reads a JSON list of test claims (default: backend/eval_claims.json), runs each
claim with a non-empty `expected_verdict` through the pipeline stages, reports
accuracy, and lists any FALSE claims that were marked TRUE.
"""

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict, List

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents import (  # noqa: E402
    analyze_claim_evidence,
    extract_claims,
    get_ai_client,
    get_ai_model,
    research_claim,
)


def evaluate_claims(claims_path: Path) -> int:
    items: List[Dict[str, Any]] = json.loads(claims_path.read_text(encoding="utf-8"))
    labeled = [item for item in items if (item.get("expected_verdict") or "").strip()]

    if not labeled:
        print(
            f"No labeled claims found in {claims_path}. "
            "Fill in `expected_verdict` (TRUE, FALSE, MISLEADING, or UNVERIFIED) and re-run."
        )
        return 0

    client = get_ai_client()
    model = get_ai_model()

    correct = 0
    false_marked_true: List[Dict[str, Any]] = []

    for item in labeled:
        claim_id = item.get("id", "unknown")
        claim_text = item["claim"]
        language = item.get("language", "en")
        expected = item["expected_verdict"].strip().upper()

        extraction = extract_claims(client=client, model=model, original_input=claim_text)
        if not extraction.claims:
            predicted = "UNVERIFIED"
        else:
            ext_claim = extraction.claims[0]
            sources = research_claim(
                client=client,
                model=model,
                claim_index=0,
                extracted_claim=ext_claim,
                evidence_counter_start=1,
            )
            analysis = analyze_claim_evidence(
                client=client,
                model=model,
                extracted_claim=ext_claim,
                retrieved_sources=sources,
                target_language=language,
            )
            predicted = analysis.verdict

        is_match = predicted == expected
        if is_match:
            correct += 1
        if expected == "FALSE" and predicted == "TRUE":
            false_marked_true.append(
                {
                    "id": claim_id,
                    "language": language,
                    "claim": claim_text,
                    "expected": expected,
                    "predicted": predicted,
                }
            )

        status_tag = "OK" if is_match else "MISS"
        print(f"[{status_tag}] {claim_id} ({language}): expected={expected}, predicted={predicted}")

    total = len(labeled)
    accuracy = (correct / total) * 100.0
    print(f"\nAccuracy: {correct}/{total} ({accuracy:.1f}%)")

    if false_marked_true:
        print("\nFALSE claims marked TRUE:")
        for bad in false_marked_true:
            print(f"  - {bad['id']} ({bad['language']}): {bad['claim']}")
    else:
        print("\nFALSE claims marked TRUE: None")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Sacho? verdict accuracy on labeled claims.")
    parser.add_argument(
        "--claims",
        type=Path,
        default=BACKEND_DIR / "eval_claims.json",
        help="Path to evaluation claims JSON file (default: backend/eval_claims.json)",
    )
    args = parser.parse_args()
    return evaluate_claims(args.claims)


if __name__ == "__main__":
    raise SystemExit(main())
