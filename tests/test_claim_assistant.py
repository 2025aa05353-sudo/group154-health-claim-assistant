"""End-to-end functional and edge-case tests for Group 154 Claim Assistant."""

from pathlib import Path
import pytest

from src.dialogue_manager import ClaimDialogueManager, create_initial_state
from src.doc_checklist import DocumentChecklistEngine
from src.mock_backend import MockClaimBackend
from src.policy_engine import PolicyEngine


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def build_manager(tmp_path: Path, simulate_failure: bool = False) -> ClaimDialogueManager:
    pe = PolicyEngine(DATA_DIR / "synthetic_policies.json", DATA_DIR / "policy_clauses.json")
    de = DocumentChecklistEngine(DATA_DIR / "policy_clauses.json")
    mb = MockClaimBackend(tmp_path / "test_claims.db", policy_engine=pe, simulate_failure=simulate_failure)
    return ClaimDialogueManager(policy_engine=pe, doc_engine=de, mock_backend=mb)


def test_uc01_single_turn_multi_entity_cataract_sublimit(tmp_path: Path):
    dm = build_manager(tmp_path)
    state = create_initial_state("uc01")
    state = dm.handle_turn(
        state,
        "My policy is POL-1001, I had cataract surgery on 2026-10-12 at a network hospital for ₹45,000.",
    )
    assert state["policy_id"] == "POL-1001"
    assert state["treatment_category"] == "daycare_surgery"
    assert state["expense_amount"] == 45000.0
    assert state["coverage_status"] == "CONDITIONALLY_COVERED"
    assert "CL-02" in state["cited_clause_ids"]
    assert "CL-06" in state["cited_clause_ids"]
    assert len(state["missing_documents"]) > 0


def test_uc02_multiturn_slot_filling(tmp_path: Path):
    dm = build_manager(tmp_path)
    state = create_initial_state("uc02")

    state = dm.handle_turn(state, "I want to file a claim for dengue hospitalization.")
    assert state["coverage_status"] == "UNDETERMINED"
    assert state["policy_id"] is None

    state = dm.handle_turn(
        state,
        "Policy POL-1002, admitted 2026-11-05, network hospital, bill ₹32,000.",
    )
    assert state["policy_id"] == "POL-1002"
    assert state["treatment_date"] == "2026-11-05"
    assert state["expense_amount"] == 32000.0
    assert state["coverage_status"] == "COVERED"
    assert "CL-04" in state["cited_clause_ids"]


def test_uc03_mid_conversation_correction_and_revalidation(tmp_path: Path):
    dm = build_manager(tmp_path)
    state = create_initial_state("uc03")

    # Initial joint replacement on 2026-04-10 under POL-1003 (start 2026-03-01, specific wait 365d -> excluded)
    state = dm.handle_turn(
        state,
        "Policy POL-1003, knee replacement on 2026-04-10 at network hospital, expense ₹120,000.",
    )
    assert state["coverage_status"] == "EXCLUDED"

    # Correction to 2027-04-15 (past 365-day waiting period, within cap 150,000)
    state = dm.handle_turn(state, "Actually, my treatment date was 2027-04-15.")
    assert state["treatment_date"] == "2027-04-15"
    assert state["coverage_status"] == "COVERED"


def test_uc04_exclusion_and_missing_documents(tmp_path: Path):
    dm = build_manager(tmp_path)
    state = create_initial_state("uc04")
    state = dm.handle_turn(
        state,
        "Policy POL-1003, cosmetic procedure on 2026-06-10 at network hospital for ₹60,000. I have policy copy.",
    )
    assert state["coverage_status"] == "EXCLUDED"
    assert "CL-05" in state["cited_clause_ids"]
    assert "policy_copy" not in state["missing_documents"]
    assert len(state["missing_documents"]) >= 1


def test_uc05_confirmation_gate_and_mock_claim_registration(tmp_path: Path):
    dm = build_manager(tmp_path)
    state = create_initial_state("uc05")
    state = dm.handle_turn(
        state,
        "Policy POL-1002, dengue hospitalization on 2026-11-05 at network hospital, bill ₹32,000.",
    )
    assert state["awaiting_confirmation"] is True
    assert state["registration_result"] is None

    state = dm.handle_turn(state, "Yes, please register this mock claim now.")
    assert state["registration_result"] is not None
    assert state["registration_result"]["ok"] is True
    assert state["registration_result"]["claim_id"].startswith("CLM-SYN-")


def test_uc06_errors_and_out_of_scope(tmp_path: Path):
    dm = build_manager(tmp_path)
    state = create_initial_state("uc06")

    state = dm.handle_turn(state, "My policy is ABC and expense is -500.")
    assert len(state["last_errors"]) >= 1

    state = dm.handle_turn(state, "Can you write a python sorting algorithm?")
    assert state["intent"] == "out_of_scope"


def test_mock_backend_failure_mode(tmp_path: Path):
    dm = build_manager(tmp_path, simulate_failure=True)
    state = create_initial_state("uc07_fail")
    state = dm.handle_turn(
        state,
        "Policy POL-1002, dengue hospitalization on 2026-11-05 at network hospital, bill ₹32,000.",
    )
    state = dm.handle_turn(state, "Yes, please register this mock claim now.")
    assert state["registration_result"] is not None
    assert state["registration_result"]["ok"] is False
    assert state["registration_result"]["claim_id"] is None