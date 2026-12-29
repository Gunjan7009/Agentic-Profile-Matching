
import pytest

from projects.recruitment_agent.tools.candidate_comparison import (
    CandidateComparisonTool,
)


class FakeCandidateRegistry:
    """Isolated registry for testing candidate comparison."""

    def get_authorized_candidate_ids(
        self, user_id, user_role, requisition_id=None
    ):
        if user_id == "recruiter-001" and user_role == "recruiter":
            return ["CAND-001", "CAND-002"]

        return []

    def get_candidate(self, candidate_id):
        candidates = {
            "CAND-001": {
                "candidate_id": "CAND-001",
                "candidate_name": "Aarav Mehta",
                "total_experience_years": 4.0,
                "calculated_experience_years": 4.2,
                "experience_source": "explicit",
                "skills": ["Python", "FastAPI", "PostgreSQL"],
                "projects": ["Backend API project"],
                "education": ["B.Tech Computer Science"],
                "employment_history": [],
            },
            "CAND-002": {
                "candidate_id": "CAND-002",
                "candidate_name": "Priya Sharma",
                "total_experience_years": 5.0,
                "calculated_experience_years": 5.3,
                "experience_source": "explicit",
                "skills": ["Python", "Django", "MySQL"],
                "projects": ["Django application"],
                "education": ["B.Tech Information Technology"],
                "employment_history": [],
            },
        }

        return candidates.get(candidate_id)


@pytest.fixture
def comparison_tool():
    return CandidateComparisonTool(
        registry=FakeCandidateRegistry()
    )


@pytest.fixture
def access_context():
    return {
        "user_id": "recruiter-001",
        "role": "recruiter",
    }


def test_compare_two_authorized_candidates(
    comparison_tool, access_context
):
    result = comparison_tool.compare_candidates(
        candidate_ids=["CAND-001", "CAND-002"],
        access_context=access_context,
    )

    assert result["success"] is True
    assert result["error"] is None
    assert result["data"]["candidate_count"] == 2

    candidates = result["data"]["candidates"]

    assert candidates[0]["candidate_name"] == "Aarav Mehta"
    assert candidates[1]["candidate_name"] == "Priya Sharma"


def test_comparison_preserves_experience_values(
    comparison_tool, access_context
):
    result = comparison_tool.compare_candidates(
        candidate_ids=["CAND-001", "CAND-002"],
        access_context=access_context,
    )

    aarav = result["data"]["candidates"][0]

    assert aarav["experience"]["stated_years"] == 4.0
    assert aarav["experience"]["calculated_years"] == 4.2
    assert aarav["experience"]["source"] == "explicit"


def test_comparison_includes_ranking_data(
    comparison_tool, access_context
):
    ranked_candidates = [
        {
            "candidate_id": "CAND-001",
            "rank": 1,
            "final_score": 85.5,
            "eligibility": "eligible",
            "strengths": ["Python", "FastAPI"],
            "gaps": [],
        },
        {
            "candidate_id": "CAND-002",
            "rank": 2,
            "final_score": 72.0,
            "eligibility": "not_meeting_required_skills",
            "strengths": ["Python"],
            "gaps": ["PostgreSQL"],
        },
    ]

    result = comparison_tool.compare_candidates(
        candidate_ids=["CAND-001", "CAND-002"],
        access_context=access_context,
        ranked_candidates=ranked_candidates,
    )

    assert result["success"] is True
    assert result["data"]["ranking_data_available"] is True
    assert result["data"]["highest_scoring_candidate_id"] == "CAND-001"

    candidates = result["data"]["candidates"]

    assert candidates[0]["ranking"]["final_score"] == 85.5
    assert candidates[1]["ranking"]["final_score"] == 72.0


def test_unauthorized_user_cannot_compare_candidates(
    comparison_tool,
):
    result = comparison_tool.compare_candidates(
        candidate_ids=["CAND-001", "CAND-002"],
        access_context={
            "user_id": "unauthorized-user",
            "role": "guest",
        },
    )

    assert result["success"] is False
    assert result["error"]["code"] == "CANDIDATE_ACCESS_DENIED"


def test_duplicate_candidate_ids_are_rejected(
    comparison_tool, access_context
):
    result = comparison_tool.compare_candidates(
        candidate_ids=["CAND-001", "CAND-001"],
        access_context=access_context,
    )

    assert result["success"] is False
    assert result["error"]["code"] == "DUPLICATE_CANDIDATE_IDS"


def test_single_candidate_is_rejected(
    comparison_tool, access_context
):
    result = comparison_tool.compare_candidates(
        candidate_ids=["CAND-001"],
        access_context=access_context,
    )

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_CANDIDATE_IDS"
