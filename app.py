"""Streamlit UI for Group 154 Health Insurance Claim Assistant (Phase I)."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import streamlit as st

from src.dialogue_manager import ClaimDialogueManager, create_initial_state
from src.doc_checklist import DocumentChecklistEngine
from src.mock_backend import MockClaimBackend
from src.policy_engine import PolicyEngine


GROUP_154_MEMBERS = [
    {"name": "Sheetal Prakash Baranwal", "id": "2025AA05353", "role": "NLU & Dialogue State"},
    {"name": "Chiranjeev Kiran", "id": "2025AA05464", "role": "Policy & Clause Engine"},
    {"name": "Devashish Verma", "id": "2025AA05826", "role": "Document Checklist & Mock Backend"},
    {"name": "Sakshi Gupta", "id": "2025AA05531", "role": "Streamlit UI & Test Suite"},
]

st.set_page_config(
    page_title="Group 154 | Health Insurance Claim Assistant",
    page_icon="🩺",
    layout="wide",
)


def format_label(value: str | None) -> str:
    if not value:
        return "Not specified"
    return str(value).replace("_", " ").title()


def format_inr(amount) -> str:
    if amount is None or amount == "":
        return "Not specified"
    try:
        return f"₹{float(amount):,.0f}"
    except (TypeError, ValueError):
        return str(amount)


@st.cache_resource
def load_engines():
    policy_engine = PolicyEngine("data/synthetic_policies.json", "data/policy_clauses.json")
    doc_engine = DocumentChecklistEngine("data/policy_clauses.json")
    mock_backend = MockClaimBackend("data/claims_mock.db", policy_engine=policy_engine)
    dialogue_manager = ClaimDialogueManager(
        policy_engine=policy_engine,
        doc_engine=doc_engine,
        mock_backend=mock_backend,
    )
    return policy_engine, doc_engine, mock_backend, dialogue_manager


policy_engine, doc_engine, mock_backend, dialogue_manager = load_engines()

if "claim_state" not in st.session_state:
    st.session_state.claim_state = create_initial_state()

state = st.session_state.claim_state

st.sidebar.title("Group 154 Claim Assistant")
st.sidebar.caption("BITS Pilani M.Tech AI & ML | S1-26_AIMLCZG521")

sim_fail = st.sidebar.checkbox(
    "Simulate Mock Backend Failure",
    value=mock_backend.simulate_failure,
    help="Toggle to test error handling when mock lookup or mock claim registration fails.",
)
mock_backend.simulate_failure = sim_fail

if st.sidebar.button("Reset Conversation", use_container_width=True):
    st.session_state.claim_state = create_initial_state()
    st.rerun()

section = st.sidebar.radio(
    "Navigation",
    [
        "1. Home / Project Overview",
        "2. Conversational Claim Assistant",
        "3. Policy Details",
        "4. Coverage Assessment",
        "5. Missing Documents",
        "6. Claim Summary",
        "7. Testing / Evaluation Dashboard",
        "8. About the Project",
    ],
)

if section == "1. Home / Project Overview":
    st.title("Health Insurance Claim Assistant (Group 154)")
    st.markdown(
        "Task-oriented conversational assistant for **Assignment 1 – Phase I** (`S1-26_AIMLCZG521`). "
        "Uses **100% synthetic policies and clauses** and a **mock backend**—never guaranteeing claim approval or inventing policy terms."
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Synthetic Policies", len(policy_engine.policies))
    c2.metric("Policy Clauses", len(policy_engine.clauses))
    c3.metric("Coverage Status", state["coverage_status"])
    c4.metric("Missing Docs", len(state["missing_documents"]))

    st.subheader("End-to-End Workflow")
    st.markdown(
        "1. User describes claim goal or provides policy ID & treatment details.\n"
        "2. Assistant extracts entities, tracks multi-turn state, and supports mid-conversation corrections.\n"
        "3. Assistant retrieves synthetic policy & matching clauses, flags exclusions/waiting periods/sub-limits, and lists missing documents.\n"
        "4. After explicit user confirmation, assistant simulates claim registration and generates a mock claim reference ID."
    )

elif section == "2. Conversational Claim Assistant":
    st.title("Conversational Claim Assistant")
    st.info(
        "**End-to-End Test Sequence (click Reset Conversation first):**\n"
        "1. *'My policy is POL-1001, I had cataract surgery on 2026-10-12 at a network hospital for ?45,000.'*\n"
        "2. *'Actually, my treatment date was 2026-11-15.'*\n"
        "3. *'I already have the policy copy and payment receipts.'*\n"
        "4. *'yes'* (confirms mock claim registration in SQLite)"
    )
    with st.expander("More Test Prompts for Evaluators (click Reset Conversation between scenarios)"):
        st.markdown(
            "- **Multi-Turn Slot Filling:**  \n"
            "  - Turn 1: *'I need to check claim coverage for dengue hospitalization under POL-1001.'*  \n"
            "  - Turn 2: *'Admitted on 2026-08-10 at a network hospital with a bill of ?65,000.'*\n"
            "- **Excluded Category Check:**  \n"
            "  - *'Under policy POL-1001, I had a cosmetic procedure on 2026-06-01 for ?30,000.'*\n"
            "- **Invalid Input & Negative Expense Guardrails:**  \n"
            "  - *'Policy number is INVALID123, cataract surgery on 2026-07-01 for -5000 rupees.'*\n"
            "- **Out-of-Scope Query Handling:**  \n"
            "  - *'Can you write a Python sorting script or check the weather today?'*"
        )

    for msg in state["history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    st.markdown(
        """
        <style>
        div[data-testid="stChatInput"] {
            border: 2px solid #0ea5e9 !important;
            border-radius: 14px !important;
            box-shadow: 0 0 0 4px rgba(14, 165, 233, 0.16), 0 6px 18px rgba(15, 23, 42, 0.08) !important;
            background-color: #f0f9ff !important;
            transition: all 0.2s ease-in-out;
        }
        div[data-testid="stChatInput"]:focus-within {
            border-color: #0284c7 !important;
            box-shadow: 0 0 0 5px rgba(2, 132, 199, 0.24), 0 8px 22px rgba(2, 132, 199, 0.14) !important;
            background-color: #ffffff !important;
        }
        div[data-testid="stChatInput"] textarea::placeholder {
            color: #0f172a !important;
            opacity: 0.78 !important;
            font-weight: 500;
        }
        .claim-input-cue {
            font-size: 0.85rem;
            font-weight: 600;
            color: #0369a1;
            margin-bottom: 0.35rem;
        }
        </style>
        <div class="claim-input-cue">?? Type your claim message, date/document update, or <code>yes</code> below and press Enter:</div>
        """,
        unsafe_allow_html=True,
    )
    user_input = st.chat_input("Enter your policy number, treatment details, correction, or 'yes' to confirm mock registration...")
    if user_input:
        st.session_state.claim_state = dialogue_manager.handle_turn(state, user_input)
        st.rerun()

elif section == "3. Policy Details":
    st.title("Synthetic Policy Database & Active Policy")
    df_policies = pd.DataFrame(policy_engine.policies)
    st.dataframe(df_policies, use_container_width=True)

    pol = state.get("policy_record")
    if pol:
        st.subheader(f"Active Policy Overview: {pol.get('policy_id', 'N/A')}")
        st.markdown(f"**Plan Name:** {pol.get('plan_name', 'N/A')}")
        m1, m2, m3 = st.columns(3)
        m1.metric("Sum Insured", format_inr(pol.get("sum_insured")))
        m2.metric("Initial Waiting", f"{pol.get('initial_waiting_days', 0)} days")
        m3.metric("Non-Network Co-Pay", f"{pol.get('non_network_copay_pct', 0)}%")

        st.markdown(
            f"- **Policy Type:** {pol.get('policy_type', 'N/A')}  \n"
            f"- **Synthetic Holder ID:** `{pol.get('synthetic_holder_id', 'N/A')}`  \n"
            f"- **Coverage Period:** `{pol.get('start_date', 'N/A')}` to `{pol.get('end_date', 'N/A')}`  \n"
            f"- **Linked Clause IDs:** `{', '.join(pol.get('linked_clauses', [])) or 'None'}`"
        )

        col_w, col_s, col_e = st.columns(3)
        with col_w:
            st.markdown("**Specific Waiting Periods**")
            waiting = pol.get("specific_waiting_days", {})
            if waiting:
                df_wait = pd.DataFrame(
                    [{"Condition / Rule": format_label(k), "Waiting Period": f"{v} days"} for k, v in waiting.items()]
                )
                st.dataframe(df_wait, use_container_width=True, hide_index=True)
            else:
                st.caption("None specified.")

        with col_s:
            st.markdown("**Sub-Limits**")
            sub_limits = pol.get("sub_limits", {})
            if sub_limits:
                df_sub = pd.DataFrame(
                    [{"Limit Item": format_label(k), "Cap": format_inr(v)} for k, v in sub_limits.items()]
                )
                st.dataframe(df_sub, use_container_width=True, hide_index=True)
            else:
                st.caption("None specified.")

        with col_e:
            st.markdown("**Excluded Categories**")
            excluded = pol.get("excluded_categories", [])
            if excluded:
                for item in excluded:
                    st.markdown(f"- {format_label(item)}")
            else:
                st.caption("None specified.")
    else:
        st.caption("No active policy retrieved in the current conversation yet.")

elif section == "4. Coverage Assessment":
    st.title("Coverage Assessment & Cited Clauses")
    st.write(f"**Status:** `{state['coverage_status']}`")
    st.write(f"**Cited Clause IDs:** `{', '.join(state['cited_clause_ids']) or 'None'}`")

    for note in state.get("assessment_notes", []):
        st.write(f"- {note}")

    if state.get("matched_clauses"):
        st.subheader("Matched Policy Clauses")
        st.dataframe(pd.DataFrame(state["matched_clauses"]), use_container_width=True)

elif section == "5. Missing Documents":
    st.title("Missing Documents Checklist")
    st.write(f"**Treatment Category:** `{state.get('treatment_category') or 'Not determined'}`")

    required_docs = state.get("required_documents") or []
    submitted_docs = state.get("submitted_docs") or []
    missing_docs = state.get("missing_documents") or []

    m1, m2, m3 = st.columns(3)
    m1.metric("Required", len(required_docs))
    m2.metric("Submitted", len(submitted_docs))
    m3.metric("Pending / Missing", len(missing_docs))

    if required_docs:
        rows = []
        for doc_name in required_docs:
            is_submitted = doc_name in submitted_docs
            rows.append({
                "Document": format_label(doc_name),
                "Document Code": doc_name,
                "Status": "Submitted" if is_submitted else "Missing",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No required documents determined yet. Provide a policy and treatment details in the chat.")

    if missing_docs:
        st.warning("Still needed: " + ", ".join(format_label(d) for d in missing_docs))
    elif required_docs:
        st.success("All required documents for this category have been reported.")

elif section == "6. Claim Summary":
    st.title("Structured Claim Assessment Summary")

    s1, s2, s3 = st.columns(3)
    s1.metric("Policy ID", state.get("policy_id") or "Pending")
    s2.metric("Treatment", format_label(state.get("treatment_type")))
    s3.metric("Claimed Expense", format_inr(state.get("expense_amount")))
    st.markdown(f"**Coverage Status:** `{state.get('coverage_status') or 'UNDETERMINED'}`")

    summary_rows = [
        {"Field": "Policy ID", "Value": state.get("policy_id") or "Not provided"},
        {"Field": "Treatment Type", "Value": format_label(state.get("treatment_type"))},
        {"Field": "Treatment Category", "Value": format_label(state.get("treatment_category"))},
        {"Field": "Hospitalization Type", "Value": format_label(state.get("hospitalization_type"))},
        {"Field": "Treatment Date", "Value": state.get("treatment_date") or "Not provided"},
        {"Field": "Hospital Type", "Value": format_label(state.get("hospital_type"))},
        {"Field": "Claimed Expense", "Value": format_inr(state.get("expense_amount"))},
        {"Field": "Coverage Status", "Value": state.get("coverage_status") or "UNDETERMINED"},
        {"Field": "Cited Clause IDs", "Value": ", ".join(state.get("cited_clause_ids") or []) or "None"},
        {"Field": "Missing Documents", "Value": ", ".join(format_label(d) for d in (state.get("missing_documents") or [])) or "None"},
    ]
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    missing_list = state.get("missing_documents") or []
    if missing_list:
        st.markdown("**Missing Documents (Full List)**")
        for doc_item in missing_list:
            st.markdown(f"- {format_label(doc_item)} (`{doc_item}`)")

    reg = state.get("registration_result")
    if reg:
        st.subheader("Latest Mock Registration Result")
        if isinstance(reg, dict):
            for k, v in reg.items():
                st.markdown(f"- **{format_label(k)}:** `{v}`")
        else:
            st.write(reg)

    st.caption("Synthetic data & mock backend only. Never a guarantee of claim approval.")

    summary_payload = {
        "policy_id": state.get("policy_id"),
        "treatment_type": state.get("treatment_type"),
        "treatment_category": state.get("treatment_category"),
        "hospitalization_type": state.get("hospitalization_type"),
        "treatment_date": state.get("treatment_date"),
        "hospital_type": state.get("hospital_type"),
        "expense_amount": state.get("expense_amount"),
        "coverage_status": state.get("coverage_status"),
        "cited_clause_ids": state.get("cited_clause_ids"),
        "missing_documents": state.get("missing_documents"),
        "registration_result": state.get("registration_result"),
        "disclaimer": "Synthetic data & mock backend only. Never a guarantee of claim approval.",
    }
    st.download_button(
        label="Download Claim Summary (JSON)",
        data=json.dumps(summary_payload, indent=2),
        file_name="claim_summary_group154.json",
        mime="application/json",
    )

    st.subheader("Registered Mock Claims (SQLite)")
    claims = mock_backend.list_registered_claims()
    if claims:
        st.dataframe(pd.DataFrame(claims), use_container_width=True, hide_index=True)
    else:
        st.caption("No mock claims registered yet.")

elif section == "7. Testing / Evaluation Dashboard":
    st.title("Testing & Evaluation Dashboard")
    st.markdown(
        "Run automated unit and integration tests locally with `pytest -v` in PowerShell. "
        "Metrics tracked for Phase I: policy retrieval accuracy, intent/slot extraction accuracy, "
        "coverage decision accuracy against synthetic ground truth, missing-document accuracy, "
        "multi-turn context & correction handling, mock claim registration, and error handling."
    )
    st.code("pytest -v", language="powershell")

    t1, t2 = st.columns(2)
    t1.metric("Current Session Turn Count", state.get("turn_count", 0))
    t2.metric("Recorded Session Errors", len(state.get("last_errors") or []))

    last_errors = state.get("last_errors") or []
    st.markdown("**Last Session Errors**")
    if last_errors:
        for err in last_errors:
            st.error(str(err))
    else:
        st.success("No errors recorded in the current session.")

    pytest_log_path = Path("docs/pytest_output.txt")
    if pytest_log_path.exists():
        with st.expander("View Saved Pytest Output (docs/pytest_output.txt)"):
            st.code(pytest_log_path.read_text(encoding="utf-8"), language="text")

elif section == "8. About the Project":
    st.title("About Group 154 – Health Insurance Claim Assistant")
    st.markdown(
        "- **Course:** BITS Pilani M.Tech AI & ML – Conversational AI (`S1-26_AIMLCZG521`)\n"
        "- **Assessment:** Assignment 1 – Phase I (10 Marks)\n"
        "- **Group:** 154\n"
        "- **Members:** " + ", ".join(f"{m['name']} (`{m['id']}` - {m['role']})" for m in GROUP_154_MEMBERS) + "\n"
        "- **Data Policy:** Strictly synthetic data and mock backend services; no real PII or medical records."
    )