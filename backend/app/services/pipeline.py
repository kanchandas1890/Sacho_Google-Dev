import time
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.database.db import (
    get_investigation,
    save_investigation_results,
    set_investigation_failed,
    update_investigation_stage,
)


def run_investigation(investigation_id: str) -> None:
    """
    Synchronous pipeline task executed as a FastAPI BackgroundTask.
    Transitions through extracting -> researching -> analyzing -> reporting -> done.
    Catches any error, sets status='failed' with human-readable error, and avoids stack traces.
    """
    try:
        inv = get_investigation(investigation_id)
        if not inv:
            set_investigation_failed(investigation_id, "Investigation record not found.")
            return

        original_input = inv.get("original_input", "")
        language = inv.get("language", "en")
        snippet = (original_input[:80] + "...") if len(original_input) > 80 else original_input

        # Step 1: Extracting
        update_investigation_stage(investigation_id, stage="extracting", status="processing")
        time.sleep(0.5)

        # Step 2: Researching
        update_investigation_stage(investigation_id, stage="researching")
        time.sleep(0.5)

        # Step 3: Analyzing
        update_investigation_stage(investigation_id, stage="analyzing")
        time.sleep(0.5)

        # Step 4: Reporting
        update_investigation_stage(investigation_id, stage="reporting")
        time.sleep(0.5)

        # Build schema-compliant mock data
        now_iso = datetime.now(timezone.utc).isoformat()
        evidence_id = "ev_mock_001"

        if language == "ne":
            mock_claim_text = f"प्रस्तुत दाबी: {snippet}"
            mock_explanation = "हाल उपलब्ध आधिकारिक स्रोतहरूबाट यस दाबीको पूर्ण पुष्टि हुन सकेको छैन।"
            mock_summary = f"[MOCK] प्रारम्भिक अनुसन्धान: '{snippet}' सम्बन्धी दाबी थप प्रमाण बिना प्रमाणीकरण हुन सकेन।"
            mock_limitations = [
                "[MOCK] यो विकास तथा परीक्षण प्रयोजनका लागि सिर्जना गरिएको नमुना (mock) प्रतिवेदन हो।",
                "स्थानीय स्रोतहरूबाट प्रत्यक्ष प्रतिक्रिया आउन समय लाग्न सक्छ।"
            ]
        else:
            mock_claim_text = f"Extracted statement: {snippet}"
            mock_explanation = "Insufficient official documentation found in public record repositories to substantiate or refute the claim."
            mock_summary = f"[MOCK] Preliminary analysis of: '{snippet}'. The extracted claim remains unverified pending corroboration from authorized sources."
            mock_limitations = [
                "[MOCK] This is a mock investigation report generated for testing and validation purposes.",
                "Official announcements may have publication latency across government web portals."
            ]

        claims: List[Dict[str, Any]] = [
            {
                "claim": mock_claim_text,
                "verdict": "UNVERIFIED",
                "confidence": 0.65,
                "explanation": mock_explanation,
                "evidence_ids": [evidence_id],
            }
        ]

        evidence: List[Dict[str, Any]] = [
            {
                "id": evidence_id,
                "title": "National Information Center Index",
                "source": "Government Information Portal (Mock)",
                "domain": "nepal.gov.np",
                "url": "https://nepal.gov.np/mock-notice",
                "stance": "inconclusive",
                "published_at": None,
                "retrieved_at": now_iso,
                "page_retrieved": True,
                "excerpt": "No explicit national gazette or official press release found matching the exact query keywords.",
                "reason": "Standard primary governmental source for verifying public notifications in Nepal.",
                "source_type": "primary",
            }
        ]

        # Step 5: Save results & mark done / completed
        save_investigation_results(
            investigation_id=investigation_id,
            claims=claims,
            evidence=evidence,
            summary=mock_summary,
            limitations=mock_limitations,
        )

    except Exception as e:
        clean_err = f"Investigation pipeline failed during execution: {type(e).__name__}"
        set_investigation_failed(investigation_id, clean_err)
