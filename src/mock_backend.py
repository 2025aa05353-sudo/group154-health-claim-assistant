"""Mock backend service for synthetic policy lookup and simulated claim registration."""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from src.policy_engine import PolicyEngine


class MockClaimBackend:
    """Simulates lookup and write operations using JSON policies and a local SQLite table."""

    def __init__(
        self,
        db_path: str | Path = "data/claims_mock.db",
        policy_engine: Optional[PolicyEngine] = None,
        simulate_failure: Optional[bool] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.policy_engine = policy_engine or PolicyEngine()
        if simulate_failure is None:
            env_val = os.getenv("MOCK_BACKEND_FAIL_MODE", "false").strip().lower()
            self.simulate_failure = env_val in ("1", "true", "yes")
        else:
            self.simulate_failure = simulate_failure
        self._init_db()

    def _init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mock_claims (
                    claim_id TEXT PRIMARY KEY,
                    policy_id TEXT NOT NULL,
                    treatment_type TEXT NOT NULL,
                    treatment_date TEXT NOT NULL,
                    hospital_type TEXT,
                    expense_amount REAL NOT NULL,
                    coverage_status TEXT NOT NULL,
                    cited_clauses TEXT NOT NULL,
                    missing_documents TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def lookup_policy(self, policy_id: Optional[str]) -> Dict[str, Any]:
        if self.simulate_failure:
            return {
                "ok": False,
                "error_code": "MOCK_SERVICE_UNAVAILABLE",
                "message": "Simulated mock backend failure during policy lookup.",
                "policy": None,
            }
        policy, err = self.policy_engine.get_policy(policy_id)
        if err == "MISSING_POLICY_ID":
            return {"ok": False, "error_code": err, "message": "No policy ID provided.", "policy": None}
        if err == "NOT_FOUND":
            return {
                "ok": False,
                "error_code": err,
                "message": f"Policy '{policy_id}' not found in synthetic policy store.",
                "policy": None,
            }
        return {"ok": True, "error_code": None, "message": "Synthetic policy retrieved.", "policy": policy}

    def register_mock_claim(self, state: Dict[str, Any], user_confirmed: bool) -> Dict[str, Any]:
        """Register a simulated claim ONLY after explicit user confirmation and slot validation."""
        if not user_confirmed:
            return {
                "ok": False,
                "error_code": "CONFIRMATION_REQUIRED",
                "message": "Explicit user confirmation is required before registering a mock claim.",
                "claim_id": None,
            }

        if self.simulate_failure:
            return {
                "ok": False,
                "error_code": "MOCK_WRITE_FAILED",
                "message": "Simulated mock backend failure: claim registration could not be completed. No claim ID generated.",
                "claim_id": None,
            }

        required_fields = ["policy_id", "treatment_type", "treatment_date", "expense_amount"]
        missing_fields = [f for f in required_fields if state.get(f) in (None, "")]
        if missing_fields:
            return {
                "ok": False,
                "error_code": "INCOMPLETE_STATE",
                "message": f"Cannot register claim; missing required fields: {', '.join(missing_fields)}.",
                "claim_id": None,
            }

        claim_id = f"CLM-SYN-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now(timezone.utc).isoformat()
        cited_str = ",".join(state.get("cited_clause_ids", []))
        missing_docs_str = ",".join(state.get("missing_documents", []))

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO mock_claims (
                    claim_id, policy_id, treatment_type, treatment_date,
                    hospital_type, expense_amount, coverage_status,
                    cited_clauses, missing_documents, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    claim_id,
                    state["policy_id"],
                    state["treatment_type"],
                    state["treatment_date"],
                    state.get("hospital_type") or "unspecified",
                    float(state["expense_amount"]),
                    state.get("coverage_status", "UNDETERMINED"),
                    cited_str,
                    missing_docs_str,
                    created_at,
                ),
            )
            conn.commit()

        return {
            "ok": True,
            "error_code": None,
            "message": "Mock claim registered in local SQLite store (simulation only; not a binding insurer decision).",
            "claim_id": claim_id,
            "created_at": created_at,
        }

    def list_registered_claims(self) -> list[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM mock_claims ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]