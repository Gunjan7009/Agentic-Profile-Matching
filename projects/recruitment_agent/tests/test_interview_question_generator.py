
import pytest

from projects.recruitment_agent.tools.interview_question_generator import (
    InterviewQuestionGenerator,
)


class FakeCandidateRegistry:
    """Isolated registry for interview-question tests."""

    def get_authorized_candidate_ids(
        self, user_id, user_role, requisition_id=None
    ):
        if user_id == "recruiter-001" and user_role == "recruiter":
            return ["CAND-001"]

        return []

    def get_candidate(self, candidate_id):
        if candidate_id != "CAND-001":
            return None

        return {
            "candidate_id": "CAND-001",
            "candidate_name": "Aarav Mehta",
            "total_experience_years": 4.0,
            "calculated_experience_years": 4.2,
            "experience_source": "explicit",
            "skills": ["Python", "FastAPI", "PostgreSQL"],
            "projects": [
                "Built a backend API using FastAPI and PostgreSQL."
            ],
            "employment_history": [
                {
                    "job_title": "Backend Developer",
                    "company": "ABC Technologies",
                }
            ],
            "education": ["B.Tech Computer Science"],
        }


@pytest.fixture
def question_tool():
    return InterviewQuestionGenerator(
        registry=FakeCandidateRegistry()
    )


@pytest.fixture
def access_context():
    return {
        "user_id": "recruiter-001",
        "role": "recruiter",
    }


def test_generate_questions_for_authorized_candidate(
    question_tool, access_context
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
    )

    assert result["success"] is True
    assert result["error"] is None
    assert result["data"]["candidate_name"] == "Aarav Mehta"
    assert result["data"]["question_count"] > 0


def test_questions_are_based_on_candidate_skills(
    question_tool, access_context
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
    )

    questions = result["data"]["questions"]
    question_text = " ".join(
        question["question"] for question in questions
    )

    assert "Python" in question_text
    assert "FastAPI" in question_text


def test_questions_include_project_and_experience(
    question_tool, access_context
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
    )

    categories = {
        question["category"]
        for question in result["data"]["questions"]
    }

    assert "Project deep dive" in categories
    assert "Experience" in categories
    assert "Employment history" in categories


def test_ranking_gaps_generate_targeted_questions(
    question_tool, access_context
):
    ranked_candidate = {
        "candidate_id": "CAND-001",
        "strengths": ["Python experience"],
        "gaps": [
            "Required skill not evidenced: Django",
            "Required skill not evidenced: Docker",
        ],
    }

    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
        ranked_candidate=ranked_candidate,
    )

    assert result["success"] is True
    assert result["data"]["ranking_data_available"] is True
    assert len(result["data"]["gaps_to_probe"]) == 2

    gap_questions = [
        question
        for question in result["data"]["questions"]
        if question["category"] == "Role-specific gap"
    ]

    assert len(gap_questions) == 2
    assert "Django" in gap_questions[0]["question"]
    assert "Docker" in gap_questions[1]["question"]


def test_unauthorized_user_cannot_generate_questions(
    question_tool,
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context={
            "user_id": "unauthorized-user",
            "role": "guest",
        },
    )

    assert result["success"] is False
    assert result["error"]["code"] == "CANDIDATE_ACCESS_DENIED"


def test_ranking_data_for_another_candidate_is_rejected(
    question_tool, access_context
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
        ranked_candidate={
            "candidate_id": "CAND-002",
            "gaps": ["Missing Docker"],
        },
    )

    assert result["success"] is False
    assert result["error"]["code"] == "RANKING_CANDIDATE_MISMATCH"


def test_max_questions_limit_is_respected(
    question_tool, access_context
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
        max_questions=3,
    )

    assert result["success"] is True
    assert result["data"]["question_count"] <= 3


def test_invalid_max_questions_is_rejected(
    question_tool, access_context
):
    result = question_tool.generate_interview_questions(
        candidate_id="CAND-001",
        access_context=access_context,
        max_questions=25,
    )

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_MAX_QUESTIONS"
