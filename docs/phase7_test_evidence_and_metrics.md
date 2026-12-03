# Phase 7: Test Evidence, Evaluation Metrics, and Screenshots Checklist (Group 154)

## 1. Executed Test Suite (`tests/test_claim_assistant.py`)
- `test_uc01_single_turn_multi_entity_cataract_sublimit`: PASSED
- `test_uc02_multiturn_slot_filling`: PASSED
- `test_uc03_mid_conversation_correction_and_revalidation`: PASSED
- `test_uc04_exclusion_and_missing_documents`: PASSED
- `test_uc05_confirmation_gate_and_mock_claim_registration`: PASSED
- `test_uc06_errors_and_out_of_scope`: PASSED
- `test_mock_backend_failure_mode`: PASSED

## 2. Evaluation Criteria & Methodology
- **Policy Retrieval Accuracy:** Measured against synthetic policy lookup ground truth (`POL-1001` to `POL-1012` and unknown IDs).
- **Intent & Entity Extraction Accuracy:** Measured across test utterances for policy ID, treatment type/category, date, hospital type, expense, submitted docs, corrections, and out-of-scope prompts.
- **Coverage Decision Accuracy:** Measured by comparing `coverage_status` and `cited_clause_ids` against rule-based ground truth.
- **Missing-Document Detection Accuracy:** Measured by comparing `missing_documents` against required minus submitted category documents.
- **Multi-Turn Context & Correction Success:** Measured on multi-turn dialogues where slots persist across turns and dependent checks update upon correction.
- **Mock Registration & Error Handling Success:** Measured on confirmation-gated mock claim writes, invalid inputs, out-of-scope queries, and simulated backend failures.

## 3. Known Limitations (Phase I)
- Rule/keyword NLU covers defined treatment categories, dates, currency amounts, and document keywords; novel phrasing may require rule expansion.
- Coverage evaluation uses simplified synthetic rules and does not guarantee claim approval or perform Phase II extensions.

## 4. Screenshots Checklist
1. `pytest -v` passing output in PowerShell.
2. Streamlit `2. Conversational Claim Assistant` with multi-turn and correction flow.
3. Streamlit `3. Policy Details` and `4. Coverage Assessment` with clause citations.
4. Streamlit `5. Missing Documents` and `6. Claim Summary` (JSON download / SQLite mock claims).
5. Streamlit error / `Simulate Mock Backend Failure` state.
