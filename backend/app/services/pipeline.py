"""
Synchronous investigation pipeline using the NVIDIA API.
Transitions through extracting -> researching -> analyzing -> reporting -> done.
"""

import logging
from typing import Any, Dict, List, Optional

from app.agents import (
    AnalyzedClaimResult,
    PipelineError,
    RetrievedSource,
    analyze_claim_evidence,
    extract_claims,
    generate_report,
    get_ai_client,
    get_ai_model,
    research_claim,
)
from app.database.db import (
    get_investigation,
    save_investigation_results,
    set_investigation_failed,
    update_investigation_stage,
)
from app.services.safe_fetch import FRIENDLY_FETCH_ERROR, fetch_text

logger = logging.getLogger(__name__)


def run_investigation(investigation_id: str, extracted_text: Optional[str] = None) -> None:
    """
    Synchronous pipeline task executed as a FastAPI BackgroundTask.
    Transitions through extracting -> researching -> analyzing -> reporting -> done.
    Catches any error, sets status='failed' with a human-readable error, and never logs API keys.
    """
    try:
        inv = get_investigation(investigation_id)
        if not inv:
            set_investigation_failed(investigation_id, "Investigation record not found.")
            return

        original_input = inv.get("original_input", "")
        input_type = inv.get("input_type", "text")
        requested_language = inv.get("language", "en")

        client = get_ai_client()
        model = get_ai_model()

        # Stage 1: Extracting
        logger.info("[%s] Stage -> extracting (input_type=%s)", investigation_id, input_type)
        update_investigation_stage(investigation_id, stage="extracting", status="processing")

        text_for_extraction = original_input
        if input_type == "url":
            fetch_res = fetch_text(original_input)
            if not fetch_res.page_retrieved or not fetch_res.text.strip():
                set_investigation_failed(
                    investigation_id,
                    fetch_res.error or FRIENDLY_FETCH_ERROR,
                )
                return
            text_for_extraction = fetch_res.text
        elif input_type == "image":
            if not extracted_text or not extracted_text.strip():
                set_investigation_failed(
                    investigation_id,
                    "No readable text was found in the image. Please paste the text instead.",
                )
                return
            text_for_extraction = extracted_text.strip()

        extraction = extract_claims(client=client, model=model, original_input=text_for_extraction)
        target_language = requested_language if requested_language in {"en", "ne"} else extraction.detected_language

        # Stage 2: Researching
        logger.info("[%s] Stage -> researching (%d claims)", investigation_id, len(extraction.claims))
        update_investigation_stage(investigation_id, stage="researching")
        sources_by_claim: List[List[RetrievedSource]] = []
        evidence_counter = 1
        for idx, ext_claim in enumerate(extraction.claims):
            claim_sources = research_claim(
                client=client,
                model=model,
                claim_index=idx,
                extracted_claim=ext_claim,
                evidence_counter_start=evidence_counter,
            )
            sources_by_claim.append(claim_sources)
            evidence_counter += len(claim_sources)

        # Stage 3: Analyzing
        logger.info("[%s] Stage -> analyzing", investigation_id)
        update_investigation_stage(investigation_id, stage="analyzing")
        analyzed_claims: List[AnalyzedClaimResult] = []
        for ext_claim, claim_sources in zip(extraction.claims, sources_by_claim):
            analyzed = analyze_claim_evidence(
                client=client,
                model=model,
                extracted_claim=ext_claim,
                retrieved_sources=claim_sources,
                target_language=target_language,
            )
            analyzed_claims.append(analyzed)

        # Stage 4: Reporting
        logger.info("[%s] Stage -> reporting (language=%s)", investigation_id, target_language)
        update_investigation_stage(investigation_id, stage="reporting")
        report = generate_report(
            client=client,
            model=model,
            target_language=target_language,
            analyzed_claims=analyzed_claims,
        )

        # Assemble schema-compliant claims and evidence lists
        claims_payload: List[Dict[str, Any]] = []
        evidence_payload: List[Dict[str, Any]] = []

        for idx, ac in enumerate(analyzed_claims):
            explanation = (
                report.claim_explanations[idx]
                if idx < len(report.claim_explanations)
                else ""
            )
            evidence_ids = [ev["id"] for ev in ac.evidence_items]
            claims_payload.append(
                {
                    "claim": ac.claim,
                    "verdict": ac.verdict,
                    "confidence": ac.confidence,
                    "explanation": explanation,
                    "evidence_ids": evidence_ids,
                }
            )
            evidence_payload.extend(ac.evidence_items)

        limitations = list(report.limitations)
        if input_type == "image":
            screenshot_note = "Screenshots may be cropped, edited or taken out of context."
            if screenshot_note not in limitations:
                limitations.append(screenshot_note)

        # Stage 5: Save results & mark done / completed
        save_investigation_results(
            investigation_id=investigation_id,
            claims=claims_payload,
            evidence=evidence_payload,
            summary=report.summary,
            limitations=limitations,
        )
        logger.info("[%s] Stage -> done (status=completed)", investigation_id)

    except PipelineError as exc:
        logger.warning("[%s] Pipeline failed: %s", investigation_id, exc.user_message)
        set_investigation_failed(investigation_id, exc.user_message)
    except Exception as exc:
        clean_err = f"Investigation pipeline failed during execution: {type(exc).__name__}"
        logger.error("[%s] %s", investigation_id, clean_err)
        set_investigation_failed(investigation_id, clean_err)
