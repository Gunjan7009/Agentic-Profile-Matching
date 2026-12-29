
import pytest

from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry
)


@pytest.fixture
def registry(tmp_path):
    db_path = tmp_path / "test_registry.db"
    return CandidateRegistry(db_path=db_path)


def test_database_initializes(registry):
    assert registry.db_path.exists()


def test_add_and_get_candidate(registry):
    registry.add_candidate(
        candidate_id="CAND-001",
        candidate_name="Aarav Mehta",
        summary="Backend developer",
        total_experience_years=4,
        relevant_experience_years=3
    )

    candidate = registry.get_candidate("CAND-001")

    assert candidate is not None
    assert candidate["candidate_name"] == "Aarav Mehta"
    assert candidate["total_experience_years"] == 4


def test_user_can_access_assigned_candidate(registry):
    registry.add_candidate("CAND-001", "Aarav Mehta")

    registry.grant_candidate_access(
        candidate_id="CAND-001",
        user_id="recruiter-001"
    )

    result = registry.get_authorized_candidate_ids(
        user_id="recruiter-001",
        user_role="recruiter"
    )

    assert result == ["CAND-001"]


def test_role_can_access_assigned_candidate(registry):
    registry.add_candidate("CAND-001", "Aarav Mehta")

    registry.grant_candidate_access(
        candidate_id="CAND-001",
        role="recruiter"
    )

    result = registry.get_authorized_candidate_ids(
        user_id="recruiter-002",
        user_role="recruiter"
    )

    assert result == ["CAND-001"]


def test_requisition_access_is_restricted(registry):
    registry.add_candidate("CAND-001", "Aarav Mehta")
    registry.add_candidate("CAND-002", "Priya Sharma")

    registry.add_requisition(
        "REQ-001",
        "Backend Developer"
    )

    registry.add_requisition(
        "REQ-002",
        "Frontend Developer"
    )

    registry.grant_candidate_access(
        candidate_id="CAND-001",
        user_id="recruiter-001",
        requisition_id="REQ-001"
    )

    registry.grant_candidate_access(
        candidate_id="CAND-002",
        user_id="recruiter-001",
        requisition_id="REQ-002"
    )

    result = registry.get_authorized_candidate_ids(
        user_id="recruiter-001",
        user_role="recruiter",
        requisition_id="REQ-001"
    )

    assert result == ["CAND-001"]


def test_unknown_user_gets_no_candidates(registry):
    registry.add_candidate("CAND-001", "Aarav Mehta")

    result = registry.get_authorized_candidate_ids(
        user_id="unknown-user",
        user_role="unknown-role"
    )

    assert result == []


def test_missing_identity_gets_no_candidates(registry):
    result = registry.get_authorized_candidate_ids(
        user_id=None,
        user_role="recruiter"
    )

    assert result == []


def test_candidate_access_requires_user_or_role(registry):
    registry.add_candidate("CAND-001", "Aarav Mehta")

    with pytest.raises(ValueError):
        registry.grant_candidate_access(
            candidate_id="CAND-001"
        )
