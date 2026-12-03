"""Document checklist evaluator for synthetic health insurance claims."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional


class DocumentChecklistEngine:
    """Computes required, submitted, and missing claim documents by category."""

    def __init__(self, clauses_path: str | Path = "data/policy_clauses.json") -> None:
        self.clauses_path = Path(clauses_path)
        self.document_rules: Dict[str, List[str]] = {}
        self.reload()

    def reload(self) -> None:
        with self.clauses_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        self.document_rules = data.get("document_rules", {})

    def get_required_documents(self, treatment_category: Optional[str]) -> List[str]:
        if not treatment_category:
            return ["policy_copy", "itemized_hospital_bill", "payment_receipts"]
        return list(
            self.document_rules.get(
                treatment_category,
                ["policy_copy", "hospital_discharge_summary", "itemized_hospital_bill", "payment_receipts"],
            )
        )

    def evaluate_documents(
        self,
        treatment_category: Optional[str],
        submitted_docs: Optional[List[str]] = None,
    ) -> Dict[str, List[str]]:
        submitted = list(dict.fromkeys(submitted_docs or []))
        required = self.get_required_documents(treatment_category)
        missing = [doc for doc in required if doc not in submitted]
        return {
            "required_documents": required,
            "submitted_documents": submitted,
            "missing_documents": missing,
        }