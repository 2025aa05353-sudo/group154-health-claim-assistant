"""Synthetic policy retrieval, TF-IDF clause matching, and coverage evaluation."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class PolicyEngine:
    """Loads synthetic policies and clauses and evaluates coverage deterministically."""

    def __init__(
        self,
        policies_path: str | Path = "data/synthetic_policies.json",
        clauses_path: str | Path = "data/policy_clauses.json",
    ) -> None:
        self.policies_path = Path(policies_path)
        self.clauses_path = Path(clauses_path)
        self.policies: List[Dict[str, Any]] = []
        self.clauses: List[Dict[str, Any]] = []
        self.clause_map: Dict[str, Dict[str, Any]] = {}
        self.document_rules: Dict[str, List[str]] = {}
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._clause_matrix = None
        self.reload()

    def reload(self) -> None:
        with self.policies_path.open("r", encoding="utf-8") as f:
            p_data = json.load(f)
        with self.clauses_path.open("r", encoding="utf-8") as f:
            c_data = json.load(f)

        self.policies = p_data.get("policies", [])
        self.clauses = c_data.get("clauses", [])
        self.clause_map = {c["clause_id"]: c for c in self.clauses}
        self.document_rules = c_data.get("document_rules", {})

        if self.clauses:
            corpus = [f"{c['title']} {c['text']}" for c in self.clauses]
            self._vectorizer = TfidfVectorizer(stop_words="english")
            self._clause_matrix = self._vectorizer.fit_transform(corpus)

    def get_policy(self, policy_id: Optional[str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        if not policy_id:
            return None, "MISSING_POLICY_ID"
        matches = [p for p in self.policies if p["policy_id"].upper() == policy_id.strip().upper()]
        if not matches:
            return None, "NOT_FOUND"
        if len(matches) > 1:
            return None, "MULTIPLE_MATCHES"
        return matches[0], None

    def retrieve_relevant_clauses(self, query_text: str, policy: Optional[Dict[str, Any]] = None, top_k: int = 3) -> List[Dict[str, Any]]:
        """Retrieve relevant policy clauses using policy links plus TF-IDF similarity."""
        selected_ids: List[str] = []
        if policy:
            for cid in policy.get("clause_ids", []):
                if cid in self.clause_map and cid not in selected_ids:
                    selected_ids.append(cid)

        if self._vectorizer is not None and self._clause_matrix is not None and query_text.strip():
            q_vec = self._vectorizer.transform([query_text])
            scores = cosine_similarity(q_vec, self._clause_matrix).flatten()
            ranked_indices = scores.argsort()[::-1][:top_k]
            for idx in ranked_indices:
                if scores[idx] > 0.05:
                    cid = self.clauses[idx]["clause_id"]
                    if cid not in selected_ids:
                        selected_ids.append(cid)

        return [self.clause_map[cid] for cid in selected_ids if cid in self.clause_map]

    def evaluate_coverage(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate coverage status, cited clauses, sub-limits, waiting periods, and notes."""
        policy_id = state.get("policy_id")
        policy, lookup_err = self.get_policy(policy_id)

        treatment_type = state.get("treatment_type")
        treatment_category = state.get("treatment_category")
        treatment_date_str = state.get("treatment_date")
        hospital_type = state.get("hospital_type")
        expense_amount = state.get("expense_amount")

        query_str = f"{treatment_type or ''} {treatment_category or ''} {hospital_type or ''}".strip()
        relevant_clauses = self.retrieve_relevant_clauses(query_str, policy=policy, top_k=3)
        cited_ids = [c["clause_id"] for c in relevant_clauses]

        if lookup_err == "NOT_FOUND":
            return {
                "status": "UNDETERMINED",
                "lookup_status": "NOT_FOUND",
                "policy": None,
                "cited_clause_ids": [],
                "clauses": [],
                "notes": [f"Policy '{policy_id}' was not found in the synthetic policy database."],
            }

        if not policy or not treatment_type or not treatment_date_str or expense_amount is None:
            missing = []
            if not policy:
                missing.append("valid policy ID")
            if not treatment_type:
                missing.append("treatment type")
            if not treatment_date_str:
                missing.append("treatment date")
            if expense_amount is None:
                missing.append("estimated/actual expense")
            return {
                "status": "UNDETERMINED",
                "lookup_status": "FOUND" if policy else "PENDING",
                "policy": policy,
                "cited_clause_ids": cited_ids,
                "clauses": relevant_clauses,
                "notes": [f"Coverage is currently undetermined pending: {', '.join(missing)}."],
            }

        notes: List[str] = []
        status = "COVERED"

        # 1. Check policy validity window
        t_date = datetime.strptime(treatment_date_str, "%Y-%m-%d").date()
        start_date = datetime.strptime(policy["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(policy["end_date"], "%Y-%m-%d").date()

        if t_date < start_date or t_date > end_date:
            status = "EXCLUDED"
            if "CL-08" not in cited_ids:
                cited_ids.append("CL-08")
            notes.append(
                f"Treatment date {t_date} is outside policy validity window ({start_date} to {end_date}) [Clause CL-08]."
            )

        # 2. Check excluded treatment categories
        excluded_cats = policy.get("excluded_categories", [])
        if treatment_category in excluded_cats:
            status = "EXCLUDED"
            if "CL-05" not in cited_ids:
                cited_ids.append("CL-05")
            notes.append(
                f"Treatment category '{treatment_category}' ({treatment_type}) is excluded under {policy['policy_id']} rules [Clause CL-05]."
            )

        # 3. Check waiting periods (initial & specific)
        days_since_start = (t_date - start_date).days
        init_wait = int(policy.get("initial_waiting_days", 0))
        spec_map = policy.get("specific_waiting_days", {})

        spec_key = None
        if treatment_category == "daycare_surgery" and "cataract" in treatment_type.lower():
            spec_key = "cataract"
        elif treatment_category == "orthopedic":
            spec_key = "joint_replacement"

        spec_wait = int(spec_map.get(spec_key, 0)) if spec_key else 0

        if status != "EXCLUDED":
            if days_since_start < init_wait:
                status = "CONDITIONALLY_COVERED"
                if "CL-01" not in cited_ids:
                    cited_ids.append("CL-01")
                notes.append(
                    f"Treatment occurred {days_since_start} days after policy start; initial waiting period is {init_wait} days [Clause CL-01]."
                )
            elif spec_wait > 0 and days_since_start < spec_wait:
                status = "EXCLUDED"
                if spec_key == "cataract" and "CL-02" not in cited_ids:
                    cited_ids.append("CL-02")
                if spec_key == "joint_replacement" and "CL-03" not in cited_ids:
                    cited_ids.append("CL-03")
                notes.append(
                    f"Treatment occurred {days_since_start} days after policy start, which is within the {spec_wait}-day waiting period for {treatment_type}."
                )
            else:
                if "CL-04" not in cited_ids and treatment_category in ("hospitalization", "orthopedic"):
                    cited_ids.append("CL-04")
                notes.append(f"Policy active and waiting period check passed ({days_since_start} days since start).")

        # 4. Check sub-limits and non-network co-payment
        sub_limits = policy.get("sub_limits", {})
        if status != "EXCLUDED":
            if spec_key == "cataract" and "cataract_per_eye" in sub_limits:
                cap = float(sub_limits["cataract_per_eye"])
                if "CL-02" not in cited_ids:
                    cited_ids.append("CL-02")
                if float(expense_amount) > cap:
                    status = "CONDITIONALLY_COVERED"
                    if "CL-06" not in cited_ids:
                        cited_ids.append("CL-06")
                    notes.append(
                        f"Expense ₹{expense_amount:,.0f} exceeds cataract per-eye sub-limit of ₹{cap:,.0f} [Clauses CL-02, CL-06]."
                    )
                else:
                    notes.append(f"Within cataract per-eye sub-limit of ₹{cap:,.0f} [Clause CL-02].")

            if spec_key == "joint_replacement" and "joint_replacement" in sub_limits:
                cap = float(sub_limits["joint_replacement"])
                if "CL-03" not in cited_ids:
                    cited_ids.append("CL-03")
                if float(expense_amount) > cap:
                    status = "CONDITIONALLY_COVERED"
                    if "CL-06" not in cited_ids:
                        cited_ids.append("CL-06")
                    notes.append(
                        f"Expense ₹{expense_amount:,.0f} exceeds joint replacement sub-limit of ₹{cap:,.0f} [Clauses CL-03, CL-06]."
                    )

        copay_pct = float(policy.get("non_network_copay_pct", 0))
        if hospital_type == "non_network" and copay_pct > 0 and status != "EXCLUDED":
            status = "CONDITIONALLY_COVERED"
            if "CL-07" not in cited_ids:
                cited_ids.append("CL-07")
            notes.append(
                f"Non-network hospital selected; {copay_pct:.0f}% co-payment applies to eligible expenses [Clause CL-07]."
            )

        notes.append("Note: Preliminary synthetic policy check only; final claim settlement is never guaranteed.")
        ordered_clauses = [self.clause_map[cid] for cid in cited_ids if cid in self.clause_map]

        return {
            "status": status,
            "lookup_status": "FOUND",
            "policy": policy,
            "cited_clause_ids": cited_ids,
            "clauses": ordered_clauses,
            "notes": notes,
        }