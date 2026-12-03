from pathlib import Path

CONTENT = '''"""Natural language understanding, slot extraction, and correction detection."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional


MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

TREATMENT_PATTERNS = [
    ("cataract surgery", "daycare_surgery", ["cataract"]),
    ("knee/joint replacement", "orthopedic", ["knee replacement", "hip replacement", "joint replacement", "orthopedic", "arthroplasty"]),
    ("dengue hospitalization", "hospitalization", ["dengue"]),
    ("viral fever hospitalization", "hospitalization", ["viral fever", "typhoid", "malaria", "pneumonia", "hospitalization", "admitted", "inpatient"]),
    ("cosmetic procedure", "cosmetic_dental", ["cosmetic", "rhinoplasty", "liposuction", "aesthetic", "botox", "laser skin", "bleaching"]),
    ("outpatient consultation", "opd_diagnostic", ["opd", "outpatient", "consultation only", "checkup", "diagnostic test"]),
]

DOC_KEYWORDS = {
    "policy_copy": ["policy copy", "policy document", "policy schedule"],
    "hospital_discharge_summary": ["discharge summary", "discharge report"],
    "daycare_discharge_summary": ["daycare summary", "day care summary", "discharge summary", "ot note"],
    "itemized_hospital_bill": ["itemized bill", "hospital bill", "final bill"],
    "payment_receipts": ["payment receipt", "receipts", "paid receipt", "invoice receipt"],
    "doctor_admission_note": ["admission note", "doctor note", "doctor prescription", "prescription"],
    "orthopedic_surgeon_report": ["surgeon report", "orthopedic report", "implant sticker"],
    "surgeon_prescription": ["surgeon prescription", "doctor prescription", "prescription"],
    "doctor_consultation_note": ["consultation note", "doctor note", "prescription"],
    "itemized_bill_and_receipts": ["bill", "receipt", "receipts"],
    "diagnostic_bill_and_receipts": ["diagnostic bill", "lab bill", "bill", "receipts"],
}

OUT_OF_SCOPE_PATTERNS = [
    r"\\b(python|java|c\\+\\+|sql|code|sorting algorithm|weather|stock price|cricket|movie|flight booking|hotel booking)\\b",
]


def _normalize_date(year: int, month: int, day: int) -> Optional[str]:
    try:
        dt = datetime(year, month, day)
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return None


def extract_dates(text: str) -> Dict[str, Any]:
    found_valid: List[str] = []
    invalid_found: List[str] = []

    for m in re.finditer(r"\\b(\\d{4})[-/](\\d{1,2})[-/](\\d{1,2})\\b", text):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        norm = _normalize_date(y, mo, d)
        if norm:
            found_valid.append(norm)
        else:
            invalid_found.append(m.group(0))

    for m in re.finditer(r"\\b(\\d{1,2})[-/](\\d{1,2})[-/](\\d{4})\\b", text):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        norm = _normalize_date(y, mo, d)
        if norm:
            if norm not in found_valid:
                found_valid.append(norm)
        else:
            invalid_found.append(m.group(0))

    month_names = "|".join(sorted(MONTH_MAP.keys(), key=len, reverse=True))
    for m in re.finditer(rf"\\b(\\d{{1,2}})\\s+({month_names})(?:\\s+(\\d{{4}}))?\\b", text, re.IGNORECASE):
        d = int(m.group(1))
        mo = MONTH_MAP[m.group(2).lower()]
        y = int(m.group(3)) if m.group(3) else 2026
        norm = _normalize_date(y, mo, d)
        if norm and norm not in found_valid:
            found_valid.append(norm)
        elif not norm:
            invalid_found.append(m.group(0))

    return {
        "treatment_date": found_valid[0] if found_valid else None,
        "invalid_dates": invalid_found,
    }


def _apply_scale(val: float, suffix: Optional[str]) -> float:
    if not suffix:
        return val
    s = suffix.lower()
    if s in ("k", "thousand"):
        return val * 1000.0
    if s in ("lakh", "lac", "lakhs", "lacs"):
        return val * 100000.0
    return val


def extract_expense(text: str) -> Dict[str, Any]:
    """Extract expense amounts or flag invalid/negative expense inputs."""
    for m in re.finditer(r"(?<![A-Za-z0-9_])-\\s*(\\d[\\d,]*(?:\\.\\d{1,2})?)", text):
        return {"expense_amount": None, "invalid_expense": f"-{m.group(1)}"}

    for m in re.finditer(
        r"(?<![A-Za-z0-9_.-])(\\d[\\d,]*(?:\\.\\d{1,2})?)(?:\\s*(k|thousand|lakh|lac|lakhs|lacs))?(?![A-Za-z0-9_.-])",
        text,
        re.IGNORECASE,
    ):
        start, end = m.span(1)
        if (start > 0 and text[start - 1] in ("-", "/")) or (end < len(text) and text[end] in ("-", "/")):
            continue
        prefix_window = text[max(0, start - 25):start]
        has_cue = bool(
            re.search(
                r"(?:rs\\.?|inr|\\$|[^\\x00-\\x7F]|\\b(?:bill|expense|expenses|cost|amount|estimate|estimated|for)\\b)",
                prefix_window,
                re.IGNORECASE,
            )
        )
        if not has_cue:
            continue
        try:
            val = _apply_scale(float(m.group(1).replace(",", "")), m.group(2))
        except ValueError:
            continue
        if val <= 0:
            return {"expense_amount": None, "invalid_expense": str(val)}
        return {"expense_amount": val, "invalid_expense": None}

    return {"expense_amount": None, "invalid_expense": None}


def extract_policy_id(text: str) -> Dict[str, Any]:
    valid_match = re.search(r"\\b(POL-\\d{4})\\b", text, re.IGNORECASE)
    if valid_match:
        return {"policy_id": valid_match.group(1).upper(), "invalid_policy_id": None}

    malformed = re.search(
        r"\\bpolicy\\s*(?:number|no\\.?|id|#)?\\s*(?:is|:)?\\s*([A-Za-z0-9_-]{1,15})\\b",
        text,
        re.IGNORECASE,
    )
    if malformed:
        token = malformed.group(1).upper()
        if token not in {"IS", "NO", "ID", "NUMBER", "MY", "FOR", "AT", "ON", "THE", "A", "AN"}:
            if not re.fullmatch(r"POL-\\d{4}", token):
                return {"policy_id": None, "invalid_policy_id": token}

    return {"policy_id": None, "invalid_policy_id": None}


def extract_treatment_and_hospital(text: str) -> Dict[str, Optional[str]]:
    lower = text.lower()
    treatment_type: Optional[str] = None
    treatment_category: Optional[str] = None

    for label, category, keywords in TREATMENT_PATTERNS:
        if any(kw in lower for kw in keywords):
            treatment_type = label
            treatment_category = category
            break

    hospital_type: Optional[str] = None
    if re.search(r"\\bnon[- ]network\\b", lower):
        hospital_type = "non_network"
    elif re.search(r"\\bnetwork\\b", lower):
        hospital_type = "network"

    hospitalization_type: Optional[str] = None
    if treatment_category == "daycare_surgery":
        hospitalization_type = "daycare"
    elif treatment_category in ("hospitalization", "orthopedic") or re.search(
        r"\\b(hospitalized|hospitalization|admitted|inpatient)\\b", lower
    ):
        hospitalization_type = "inpatient"
    elif treatment_category == "opd_diagnostic" or re.search(r"\\b(opd|outpatient|day visit)\\b", lower):
        hospitalization_type = "non_hospitalized"

    return {
        "treatment_type": treatment_type,
        "treatment_category": treatment_category,
        "hospital_type": hospital_type,
        "hospitalization_type": hospitalization_type,
    }


def extract_submitted_docs(text: str) -> List[str]:
    lower = text.lower()
    docs: List[str] = []
    for doc_key, phrases in DOC_KEYWORDS.items():
        if any(p in lower for p in phrases) and doc_key not in docs:
            docs.append(doc_key)
    return docs


def detect_intent_and_correction(text: str, current_state: Dict[str, Any]) -> Dict[str, Any]:
    lower = text.strip().lower()
    is_out_of_scope = any(re.search(pat, lower) for pat in OUT_OF_SCOPE_PATTERNS)
    is_confirmation = bool(
        re.search(
            r"\\b(yes|confirm|confirmed|proceed|register claim|submit claim|go ahead|please register)\\b",
            lower,
        )
    ) and not re.search(r"\\b(no|cancel|don't|do not|change|actually)\\b", lower)
    is_correction = bool(
        re.search(
            r"\\b(actually|correction|correct|change|changed|update|updated|instead|not on|meant to say)\\b",
            lower,
        )
    )

    if is_out_of_scope:
        intent = "out_of_scope"
    elif is_confirmation and current_state.get("awaiting_confirmation"):
        intent = "confirm_registration"
    elif is_correction:
        intent = "correction"
    elif re.search(r"\\b(hi|hello|hey|good morning|good afternoon|help)\\b", lower) and len(lower.split()) <= 5:
        intent = "greeting_help"
    else:
        intent = "claim_inquiry"

    return {
        "intent": intent,
        "is_correction": is_correction,
        "is_confirmation": is_confirmation,
        "is_out_of_scope": is_out_of_scope,
    }


def parse_user_message(text: str, current_state: Dict[str, Any]) -> Dict[str, Any]:
    intent_info = detect_intent_and_correction(text, current_state)
    pol_info = extract_policy_id(text)
    treat_info = extract_treatment_and_hospital(text)
    date_info = extract_dates(text)
    exp_info = extract_expense(text)
    submitted_docs = extract_submitted_docs(text)

    slots: Dict[str, Any] = {}
    if pol_info["policy_id"]:
        slots["policy_id"] = pol_info["policy_id"]
    if treat_info["treatment_type"]:
        slots["treatment_type"] = treat_info["treatment_type"]
        slots["treatment_category"] = treat_info["treatment_category"]
    if treat_info["hospital_type"]:
        slots["hospital_type"] = treat_info["hospital_type"]
    if treat_info["hospitalization_type"]:
        slots["hospitalization_type"] = treat_info["hospitalization_type"]
    if date_info["treatment_date"]:
        slots["treatment_date"] = date_info["treatment_date"]
    if exp_info["expense_amount"] is not None:
        slots["expense_amount"] = exp_info["expense_amount"]

    validation_errors: List[str] = []
    if pol_info["invalid_policy_id"]:
        validation_errors.append(
            f"Invalid policy number format '{pol_info['invalid_policy_id']}'. Expected format like POL-1001."
        )
    if date_info["invalid_dates"]:
        validation_errors.append(
            f"Invalid date '{', '.join(date_info['invalid_dates'])}'. Please provide a valid calendar date (e.g., 2026-11-15)."
        )
    if exp_info["invalid_expense"]:
        validation_errors.append(
            f"Invalid expense amount '{exp_info['invalid_expense']}'. Expense must be a positive number."
        )

    corrected_fields: List[str] = []
    if intent_info["is_correction"]:
        for key, val in slots.items():
            if current_state.get(key) is not None and current_state.get(key) != val:
                corrected_fields.append(key)

    return {
        **intent_info,
        "slots": slots,
        "submitted_docs": submitted_docs,
        "validation_errors": validation_errors,
        "corrected_fields": corrected_fields,
    }
'''

Path("src/nlu_extractor.py").write_text(CONTENT, encoding="utf-8")
print("Updated src/nlu_extractor.py cleanly.")