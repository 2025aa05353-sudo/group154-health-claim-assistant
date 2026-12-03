"""Streamlit UI for Group 154 Health Insurance Claim Assistant (Phase I)."""

from __future__ import annotations

import json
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
        "Try multi-entity input or mid-conversation corrections, e.g.:\n"
        "- *'My policy is POL-1001, I had cataract surgery on 2026-10-12 at a network hospital for ₹45,000.'*\n"
        "- *'Actually, my treatment date was 2026-11-15.'*"
    )

    for msg in state["history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("Enter your policy number, treatment details, correction, or 'yes' to confirm mock registration...")
    if user_input:
        st.session_state.claim_state = dialogue_manager.handle_turn(state, user_input)
        st.rerun()

elif section == "3. Policy Details":
    st.title("Synthetic Policy Database & Active Policy")
    df_policies = pd.DataFrame(policy_engine.policies)
    st.dataframe(df_policies, use_container_width=True)

    if state.get("policy_record"):
        st.subheader(f"Retrieved Policy: {state['policy_record']['policy_id']}")
        st.json(state["policy_record"])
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
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Required Documents")
        st.write(state.get("required_documents") or ["None yet"])
    with col_b:
        st.subheader("Submitted Documents")
        st.write(state.get("submitted_docs") or ["None reported"])

    st.subheader("Pending / Missing Documents")
    st.warning(", ".join(state.get("missing_documents", [])) or "No missing documents identified yet.")

elif section == "6. Claim Summary":
    st.title("Structured Claim Assessment Summary")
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
    st.json(summary_payload)
    st.download_button(
        label="Download Claim Summary (JSON)",
        data=json.dumps(summary_payload, indent=2),
        file_name="claim_summary_group154.json",
        mime="application/json",
    )

    st.subheader("Registered Mock Claims (SQLite)")
    claims = mock_backend.list_registered_claims()
    if claims:
        st.dataframe(pd.DataFrame(claims), use_container_width=True)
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
    st.write("**Current Session Turn Count:**", state.get("turn_count", 0))
    st.write("**Last Errors:**", state.get("last_errors", []))

elif section == "8. About the Project":
    st.title("About Group 154 – Health Insurance Claim Assistant")
    st.markdown(
        "- **Course:** BITS Pilani M.Tech AI & ML – Conversational AI (`S1-26_AIMLCZG521`)\n"
        "- **Assessment:** Assignment 1 – Phase I (10 Marks)\n"
        "- **Group:** 154\n"
        "- **Members:** " + ", ".join(f"{m['name']} (`{m['id']}` - {m['role']})" for m in GROUP_154_MEMBERS) + "\n"
        "- **Data Policy:** Strictly synthetic data and mock backend services; no real PII or medical records."
    )