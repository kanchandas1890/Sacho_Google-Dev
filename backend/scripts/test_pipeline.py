"""
CLI test script to run one sample claim through the real Sacho? pipeline.

Usage (from backend/ directory):
    python scripts/test_pipeline.py
    python scripts/test_pipeline.py --text "Your claim here" --lang en
"""

import argparse
import json
import logging
import sys
import uuid
from pathlib import Path

from dotenv import load_dotenv

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Load backend/.env before importing app modules
load_dotenv(dotenv_path=BACKEND_DIR / ".env")

from app.database.db import create_investigation, get_investigation, init_db  # noqa: E402
from app.services.pipeline import run_investigation  # noqa: E402


DEFAULT_SAMPLE_CLAIM = (
    "The Government of Nepal has declared a 3-day nationwide public holiday "
    "starting tomorrow for an unscheduled solar eclipse."
)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Run a sample claim through the Sacho? pipeline.")
    parser.add_argument("--text", default=DEFAULT_SAMPLE_CLAIM, help="Claim text to investigate")
    parser.add_argument("--lang", default="en", choices=["en", "ne"], help="Target report language")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    init_db()
    investigation_id = f"inv_cli_{uuid.uuid4().hex[:10]}"
    create_investigation(
        investigation_id=investigation_id,
        original_input=args.text,
        language=args.lang,
        input_type="text",
    )

    run_investigation(investigation_id)
    result = get_investigation(investigation_id)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result and result.get("status") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
