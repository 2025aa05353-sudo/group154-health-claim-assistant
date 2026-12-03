"""Dialogue manager handling state, corrections, re-validation, and response generation."""

from __future__ import annotations

from typing import Any, Dict, List

from src.doc_checklist import DocumentChecklistEngine
from src.mock_backend import MockClaimBackend
from src.nlu_extractor import parse_user_message
from src.policy_engine import PolicyEngine


def create_initial_state(session_id: str = "sess-group154-01") -> Dict[str, Any]:
    return {
        "session_id": session_id,
        "turn_count": 0,
        "intent": "greeting_help",
        "policy_id": None,
        "policy_record": None,
        "treatment_type": None,
        "treatment_category": None,
        "hospitalization_type": None,
        "treatment_date": None,
        "hospital_type": None,
        "expense_amount": None,
        "submitted_docs": [],
        "required_documents": [],
        "missing_documents": [],
        "coverage_status": "UNDETERMINED",
        "cited_clause_ids": [],
        "matched_clauses": [],
        "assessment_notes": [],
        "awaiting_confirmation": False,
        "registration_result": None,
        "last_errors": [],
        "history": [],
    }


class ClaimDialogueManager:
    """Coordinates NLU extraction, policy evaluation, document checklist, and mock backend."""

    def __init__(
        self,
        policy_engine: PolicyEngine | None = None,
        doc_engine: DocumentChecklistEngine | None = None,
        mock_backend: MockClaimBackend | None = None,
    ) -> None:
        self.policy_engine = policy_engine or PolicyEngine()
        self.doc_engine = doc_engine or DocumentChecklistEngine()
        self.mock_backend = mock_backend or MockClaimBackend(policy_engine=self.policy_engine)

    def _get_missing_prompt_slots(self, state: Dict[str, Any]) -> List[str]:
        missing: List[str] = []
        if not state.get("policy_id"):
            missing.append("synthetic policy ID (e.g., POL-1001)")
        if not state.get("treatment_type"):
            missing.append("treatment type (e.g., cataract surgery, dengue hospitalization, knee/joint replacement)")
        if not state.get("treatment_date"):
            missing.append("treatment date (e.g., 2026-11-15)")
        if state.get("expense_amount") is None:
            missing.append("estimated or actual expense in INR (e.g., 45000)")
        return missing

    def handle_turn(self, state: Dict[str, Any], user_message: str) -> Dict[str, Any]:
        state["turn_count"] = int(state.get("turn_count", 0)) + 1
        nlu = parse_user_message(user_message, state)
        state["intent"] = nlu["intent"]
        state["last_errors"] = list(nlu["validation_errors"])

        state["history"].append(
            {
                "role": "user",
                "content": user_message,
                "intent": nlu["intent"],
                "slots": nlu["slots"],
                "errors": nlu["validation_errors"],
            }
        )

        # Out-of-scope handling
        if nlu["is_out_of_scope"]:
            reply = (
                "I am a **Health Insurance Claim Assistant** for synthetic policies in Phase I. "
                "I cannot help with general coding, travel/weather, or non-claim requests. "
                "Please share a synthetic policy ID (such as `POL-1001`) and your treatment details."
            )
            state["history"].append({"role": "assistant", "content": reply})
            return state

        # Handle explicit mock registration confirmation
        if nlu["intent"] == "confirm_registration" and state.get("awaiting_confirmation"):
            reg_res = self.mock_backend.register_mock_claim(state, user_confirmed=True)
            state["registration_result"] = reg_res
            state["awaiting_confirmation"] = False
            if reg_res["ok"]:
                reply = (
                    f"Mock claim registered successfully.\n"
                    f"- **Mock Claim Reference ID:** `{reg_res['claim_id']}`\n"
                    f"- **Coverage Status:** `{state['coverage_status']}`\n"
                    f"- **Cited Clauses:** `{', '.join(state['cited_clause_ids']) or 'None'}`\n"
                    f"- **Pending Documents:** `{', '.join(state['missing_documents']) or 'None'}`\n"
                    f"- *Disclaimer:* {reg_res['message']}"
                )
            else:
                reply = (
                    f"Mock claim registration did not complete: **{reg_res['message']}** "
                    f"(Error code: `{reg_res['error_code']}`). No claim ID was generated."
                )
            state["history"].append({"role": "assistant", "content": reply})
            return state

        # Merge newly extracted slots & track corrections
        revalidation_needed = False
        slots = nlu["slots"]
        for field in ("policy_id", "treatment_type", "treatment_category", "hospitalization_type", "treatment_date", "hospital_type", "expense_amount"):
            if field in slots and slots[field] is not None:
                prev_val = state.get(field)
                if prev_val is not None and prev_val != slots[field]:
                    revalidation_needed = True
                elif prev_val is None:
                    revalidation_needed = True
                state[field] = slots[field]

        if nlu["submitted_docs"]:
            existing_docs = list(state.get("submitted_docs", []))
            for doc in nlu["submitted_docs"]:
                if doc not in existing_docs:
                    existing_docs.append(doc)
            state["submitted_docs"] = existing_docs

        if revalidation_needed:
            state["registration_result"] = None
            state["awaiting_confirmation"] = False

        # Policy lookup if policy_id present
        if state.get("policy_id"):
            lookup_res = self.mock_backend.lookup_policy(state["policy_id"])
            state["policy_record"] = lookup_res.get("policy")
            if not lookup_res["ok"] and lookup_res.get("error_code") == "MOCK_SERVICE_UNAVAILABLE":
                state["last_errors"].append(lookup_res["message"])

        # Evaluate coverage & clauses
        eval_res = self.policy_engine.evaluate_coverage(state)
        state["coverage_status"] = eval_res["status"]
        state["cited_clause_ids"] = eval_res["cited_clause_ids"]
        state["matched_clauses"] = eval_res["clauses"]
        state["assessment_notes"] = eval_res["notes"]

        # Evaluate document checklist
        doc_res = self.doc_engine.evaluate_documents(state.get("treatment_category"), state.get("submitted_docs"))
        state["required_documents"] = doc_res["required_documents"]
        state["missing_documents"] = doc_res["missing_documents"]

        # Build conversational response
        parts: List[str] = []
        if state["last_errors"]:
            parts.append("**Input / Service Notice:** " + " ".join(state["last_errors"]))

        if nlu["corrected_fields"]:
            parts.append(
                f"Updated **{', '.join(nlu['corrected_fields'])}** and re-evaluated coverage, clauses, and pending documents."
            )

        if state.get("policy_id"):
            if state.get("policy_record"):
                p = state["policy_record"]
                parts.append(
                    f"**Policy Retrieved:** `{p['policy_id']}` ({p['plan_name']}, {p['policy_type']}, Sum Insured ₹{p['sum_insured']:,.0f}, Valid {p['start_date']} to {p['end_date']})."
                )
            elif eval_res.get("lookup_status") == "NOT_FOUND":
                parts.append(f"**Policy Lookup:** Policy `{state['policy_id']}` was not found in the synthetic dataset.")

        missing_slots = self._get_missing_prompt_slots(state)
        if missing_slots:
            parts.append(
                f"**Current Coverage Status:** `{state['coverage_status']}`\n"
                f"To complete the coverage check, please provide: **{', '.join(missing_slots)}**."
            )
        else:
            clauses_fmt = ", ".join(state["cited_clause_ids"]) if state["cited_clause_ids"] else "None"
            missing_fmt = ", ".join(state["missing_documents"]) if state["missing_documents"] else "None"
            notes_bullets = "\n".join(f"- {n}" for n in state["assessment_notes"])
            parts.append(
                f"**Coverage Assessment:** `{state['coverage_status']}`\n"
                f"**Cited Policy Clauses:** `{clauses_fmt}`\n"
                f"**Missing Documents:** `{missing_fmt}`\n"
                f"{notes_bullets}"
            )
            if state["coverage_status"] != "UNDETERMINED":
                state["awaiting_confirmation"] = True
                parts.append(
                    "Would you like me to register this **mock claim** now? Reply **yes** to confirm or share any correction."
                )

        reply = "\n\n".join(parts) if parts else (
            "Hello! I am your **Health Insurance Claim Assistant** (Group 154). "
            "Please share your synthetic policy ID (e.g., `POL-1001`) and treatment details."
        )
        state["history"].append({"role": "assistant", "content": reply})
        return state