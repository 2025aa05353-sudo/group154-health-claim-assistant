# Phase 2: Problem Statement, Use Cases, and Functional Requirements (Group 154)

- **Course:** S1-26_AIMLCZG521 (Conversational AI)
- **Group:** 154
- **Project:** Health Insurance Claim Assistant (Banking & Insurance)

## 1. Problem Statement
Policyholders often need clear, cited explanations of health insurance coverage, waiting periods, sub-limits, exclusions, and required claim documents across multi-turn interactions—including when details are corrected mid-conversation—using synthetic data and mock backend services without inventing policy terms or guaranteeing claim approval.

## 2. Target Users & Benefits
- **Target Users:** Policyholders checking coverage/documents and claims support staff performing preliminary synthetic claim readiness checks.
- **Benefits:** Multi-entity extraction, persistent dialogue state, mid-conversation re-evaluation, clause-cited explanations, pending-document checklists, and confirmed mock claim registration.

## 3. Scope & Boundaries
- **In Scope (Phase I):** NLU extraction, state & correction handling, synthetic policy & clause retrieval, coverage/exclusion/sub-limit/waiting-period checks, missing-document checklists, mock policy lookup & confirmed mock claim registration, error/edge handling, Streamlit UI.
- **Out of Scope (Phase I):** Real PII/medical records, guaranteed claim approval, fabricated clauses/results, and Phase II features (multi-agent planning, security hardening, AgentOps).

## 4. Use Cases (UC-01 to UC-06)
- **UC-01:** Single-turn multi-entity intake & coverage check.
- **UC-02:** Multi-turn slot filling for missing details.
- **UC-03:** Mid-conversation correction of treatment date & re-evaluation.
- **UC-04:** Exclusion / sub-limit detection & missing-document checklist.
- **UC-05:** Explicit confirmation & mock claim registration with reference ID.
- **UC-06:** Error & edge-case handling (invalid ID, invalid expense, out-of-scope query).

## 5. Team Members (Group 154)
- SHEETAL PRAKASH BARANWAL (2025AA05353)
- CHIRANJEEV KIRAN (2025AA05464)
- DEVASHISH VERMA (2025AA05826)
- SAKSHI GUPTA (2025AA05531)

## 5. Team Members (Group 154)
- SHEETAL PRAKASH BARANWAL (2025AA05353)
- CHIRANJEEV KIRAN (2025AA05464)
- DEVASHISH VERMA (2025AA05826)
- SAKSHI GUPTA (2025AA05531)
