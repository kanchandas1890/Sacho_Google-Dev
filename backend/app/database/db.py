import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import settings


def get_db_path() -> str:
    db_p = Path(settings.DB_PATH)
    if not db_p.is_absolute():
        backend_dir = Path(__file__).resolve().parent.parent.parent
        db_p = (backend_dir / db_p).resolve()
    db_p.parent.mkdir(parents=True, exist_ok=True)
    return str(db_p)


@contextmanager
def get_db():
    conn = sqlite3.connect(get_db_path(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS investigations (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                stage TEXT NOT NULL,
                input_type TEXT NOT NULL,
                language TEXT NOT NULL,
                original_input TEXT NOT NULL,
                summary TEXT NOT NULL DEFAULT '',
                limitations TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                error TEXT
            );
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                investigation_id TEXT NOT NULL,
                claim TEXT NOT NULL,
                verdict TEXT NOT NULL,
                confidence REAL NOT NULL,
                explanation TEXT NOT NULL,
                evidence_ids TEXT NOT NULL DEFAULT '[]',
                claim_order INTEGER DEFAULT 0,
                FOREIGN KEY (investigation_id) REFERENCES investigations(id) ON DELETE CASCADE
            );
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS evidence (
                id TEXT NOT NULL,
                investigation_id TEXT NOT NULL,
                title TEXT NOT NULL,
                source TEXT NOT NULL,
                domain TEXT NOT NULL,
                url TEXT NOT NULL,
                stance TEXT NOT NULL,
                published_at TEXT,
                retrieved_at TEXT,
                page_retrieved INTEGER NOT NULL DEFAULT 1,
                excerpt TEXT NOT NULL,
                reason TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_tier TEXT,
                PRIMARY KEY (investigation_id, id),
                FOREIGN KEY (investigation_id) REFERENCES investigations(id) ON DELETE CASCADE
            );
        """)

        cols = {row[1] for row in conn.execute("PRAGMA table_info(evidence);").fetchall()}
        if "source_tier" not in cols:
            conn.execute("ALTER TABLE evidence ADD COLUMN source_tier TEXT;")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_investigation ON claims(investigation_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_evidence_investigation ON evidence(investigation_id);")


def create_investigation(
    investigation_id: str,
    original_input: str,
    language: str = "en",
    input_type: str = "text"
) -> Dict[str, Any]:
    created_at = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO investigations (
                id, status, stage, input_type, language, original_input, summary, limitations, created_at, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                investigation_id,
                "queued",
                "queued",
                input_type,
                language,
                original_input,
                "",
                "[]",
                created_at,
                None,
            ),
        )
    return {
        "investigation_id": investigation_id,
        "status": "queued",
        "stage": "queued",
        "input_type": input_type,
        "language": language,
        "original_input": original_input,
        "claims": [],
        "evidence": [],
        "summary": "",
        "limitations": [],
        "created_at": created_at,
        "error": None,
    }


def update_investigation_stage(investigation_id: str, stage: str, status: Optional[str] = None) -> None:
    with get_db() as conn:
        if status:
            conn.execute(
                "UPDATE investigations SET stage = ?, status = ? WHERE id = ?",
                (stage, status, investigation_id),
            )
        else:
            conn.execute(
                "UPDATE investigations SET stage = ? WHERE id = ?",
                (stage, investigation_id),
            )


def set_investigation_failed(investigation_id: str, error_message: str) -> None:
    with get_db() as conn:
        conn.execute(
            "UPDATE investigations SET status = ?, error = ? WHERE id = ?",
            ("failed", error_message, investigation_id),
        )


def save_investigation_results(
    investigation_id: str,
    claims: List[Dict[str, Any]],
    evidence: List[Dict[str, Any]],
    summary: str,
    limitations: List[str],
) -> None:
    with get_db() as conn:
        conn.execute(
            """
            UPDATE investigations
            SET status = 'completed', stage = 'done', summary = ?, limitations = ?, error = NULL
            WHERE id = ?
            """,
            (summary, json.dumps(limitations), investigation_id),
        )

        # Clear any existing claims/evidence for this investigation
        conn.execute("DELETE FROM claims WHERE investigation_id = ?", (investigation_id,))
        conn.execute("DELETE FROM evidence WHERE investigation_id = ?", (investigation_id,))

        for idx, cl in enumerate(claims):
            conn.execute(
                """
                INSERT INTO claims (
                    investigation_id, claim, verdict, confidence, explanation, evidence_ids, claim_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    investigation_id,
                    cl["claim"],
                    cl["verdict"],
                    cl["confidence"],
                    cl["explanation"],
                    json.dumps(cl.get("evidence_ids", [])),
                    idx,
                ),
            )

        for ev in evidence:
            conn.execute(
                """
                INSERT INTO evidence (
                    id, investigation_id, title, source, domain, url, stance,
                    published_at, retrieved_at, page_retrieved, excerpt, reason, source_type, source_tier
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev["id"],
                    investigation_id,
                    ev["title"],
                    ev["source"],
                    ev["domain"],
                    ev["url"],
                    ev["stance"],
                    ev.get("published_at"),
                    ev.get("retrieved_at"),
                    1 if ev.get("page_retrieved", True) else 0,
                    ev["excerpt"],
                    ev["reason"],
                    ev["source_type"],
                    ev.get("source_tier"),
                ),
            )


def get_investigation(investigation_id: str) -> Optional[Dict[str, Any]]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM investigations WHERE id = ?", (investigation_id,)).fetchone()
        if not row:
            return None

        inv = dict(row)
        # Load claims
        claim_rows = conn.execute(
            "SELECT * FROM claims WHERE investigation_id = ? ORDER BY claim_order ASC, id ASC",
            (investigation_id,),
        ).fetchall()
        claims = []
        for cr in claim_rows:
            c_dict = dict(cr)
            c_dict["evidence_ids"] = json.loads(c_dict["evidence_ids"])
            claims.append({
                "claim": c_dict["claim"],
                "verdict": c_dict["verdict"],
                "confidence": c_dict["confidence"],
                "explanation": c_dict["explanation"],
                "evidence_ids": c_dict["evidence_ids"],
            })

        # Load evidence
        evidence_rows = conn.execute(
            "SELECT * FROM evidence WHERE investigation_id = ?",
            (investigation_id,),
        ).fetchall()
        evidence = []
        for er in evidence_rows:
            e_dict = dict(er)
            evidence.append({
                "id": e_dict["id"],
                "title": e_dict["title"],
                "source": e_dict["source"],
                "domain": e_dict["domain"],
                "url": e_dict["url"],
                "stance": e_dict["stance"],
                "published_at": e_dict["published_at"],
                "retrieved_at": e_dict["retrieved_at"],
                "page_retrieved": bool(e_dict["page_retrieved"]),
                "excerpt": e_dict["excerpt"],
                "reason": e_dict["reason"],
                "source_type": e_dict["source_type"],
                "source_tier": e_dict.get("source_tier"),
            })

        try:
            limitations = json.loads(inv["limitations"])
        except Exception:
            limitations = []

        return {
            "investigation_id": inv["id"],
            "status": inv["status"],
            "stage": inv["stage"],
            "input_type": inv["input_type"],
            "language": inv["language"],
            "original_input": inv["original_input"],
            "claims": claims,
            "evidence": evidence,
            "summary": inv["summary"],
            "limitations": limitations,
            "created_at": inv["created_at"],
            "error": inv["error"],
        }


def list_investigations() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute("SELECT id, summary, created_at FROM investigations ORDER BY created_at DESC").fetchall()
        results = []
        for r in rows:
            inv_id = r["id"]
            first_claim = conn.execute(
                "SELECT verdict FROM claims WHERE investigation_id = ? ORDER BY claim_order ASC, id ASC LIMIT 1",
                (inv_id,),
            ).fetchone()
            first_verdict = first_claim["verdict"] if first_claim else None
            results.append({
                "id": inv_id,
                "investigation_id": inv_id,
                "summary": r["summary"],
                "first_claim_verdict": first_verdict,
                "created_at": r["created_at"],
            })
        return results
