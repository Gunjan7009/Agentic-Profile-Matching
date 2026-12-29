
import json
from types import SimpleNamespace

import pytest

from projects.recruitment_agent.services.conversation_handler import (
    ConversationHandler,
)


class FakeChatCompletions:
    def __init__(self, response_data):
        self.response_data = response_data
        self.last_request = None

    def create(self, **kwargs):
        self.last_request = kwargs

        message = SimpleNamespace(
            content=json.dumps(self.response_data)
        )

        choice = SimpleNamespace(message=message)

        return SimpleNamespace(choices=[choice])


class FakeClient:
    def __init__(self, response_data):
        self.chat = SimpleNamespace(
            completions=FakeChatCompletions(response_data)
        )


@pytest.fixture
def current_requirements():
    return {
        "job_title": "Python Backend Developer",
        "role_keywords": ["Python Backend Developer"],
        "required_skills": ["Python", "FastAPI"],
        "preferred_skills": ["Docker"],
        "minimum_experience_years": 3,
        "project_keywords": [],
        "required_education": ["Bachelor's degree"],
        "preferred_certifications": [],
    }


def make_handler(response_data):
    client = FakeClient(response_data)
    return ConversationHandler(
        client=client,
        model="test-model",
    ), client


def test_interpret_new_screening():
    handler, _ = make_handler({
        "intent": "new_screening",
        "job_description": "Python developer with 3 years experience",
        "requirement_changes": {},
        "candidate_ids": [],
        "candidate_name": None,
        "question": None,
        "reason": None,
    })

    result = handler.interpret_message(
        "Find Python developers with 3 years experience"
    )

    assert result["success"] is True
    assert result["data"]["intent"] == "new_screening"


def test_interpret_requirement_refinement():
    handler, _ = make_handler({
        "intent": "refine_requirements",
        "job_description": None,
        "requirement_changes": {
            "minimum_experience_years": 5
        },
        "candidate_ids": [],
        "candidate_name": None,
        "question": None,
        "reason": None,
    })

    result = handler.interpret_message(
        "Increase minimum experience to 5 years"
    )

    assert result["success"] is True
    assert result["data"]["requirement_changes"] == {
        "minimum_experience_years": 5
    }


def test_requirement_changes_preserve_unchanged_fields(
    current_requirements,
):
    changes = {
        "minimum_experience_years": 5
    }

    updated = ConversationHandler.apply_requirement_changes(
        current_requirements,
        changes,
    )

    assert updated["minimum_experience_years"] == 5
    assert updated["required_skills"] == ["Python", "FastAPI"]
    assert updated["preferred_skills"] == ["Docker"]
    assert updated["job_title"] == "Python Backend Developer"


def test_multiple_requirement_changes(current_requirements):
    changes = {
        "minimum_experience_years": 5,
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
    }

    updated = ConversationHandler.apply_requirement_changes(
        current_requirements,
        changes,
    )

    assert updated["minimum_experience_years"] == 5
    assert updated["required_skills"] == [
        "Python",
        "FastAPI",
        "PostgreSQL",
    ]
    assert updated["preferred_skills"] == ["Docker"]


def test_interpret_candidate_comparison():
    handler, _ = make_handler({
        "intent": "compare_candidates",
        "job_description": None,
        "requirement_changes": {},
        "candidate_ids": ["CAND-001", "CAND-002"],
        "candidate_name": None,
        "question": None,
        "reason": None,
    })

    result = handler.interpret_message(
        "Compare CAND-001 and CAND-002"
    )

    assert result["success"] is True
    assert result["data"]["intent"] == "compare_candidates"
    assert len(result["data"]["candidate_ids"]) == 2


def test_interpret_ranking_explanation():
    handler, _ = make_handler({
        "intent": "explain_ranking",
        "job_description": None,
        "requirement_changes": {},
        "candidate_ids": [],
        "candidate_name": "Aarav Mehta",
        "question": "Why did Aarav rank first?",
        "reason": None,
    })

    result = handler.interpret_message(
        "Why did Aarav rank first?"
    )

    assert result["success"] is True
    assert result["data"]["intent"] == "explain_ranking"


def test_interpret_interview_question_request():
    handler, _ = make_handler({
        "intent": "generate_interview_questions",
        "job_description": None,
        "requirement_changes": {},
        "candidate_ids": ["CAND-001"],
        "candidate_name": "Aarav Mehta",
        "question": None,
        "reason": None,
    })

    result = handler.interpret_message(
        "Generate interview questions for Aarav"
    )

    assert result["success"] is True
    assert result["data"]["intent"] == "generate_interview_questions"


def test_unknown_requirement_fields_are_rejected():
    handler, _ = make_handler({
        "intent": "refine_requirements",
        "job_description": None,
        "requirement_changes": {
            "salary_expectation": "10 LPA"
        },
        "candidate_ids": [],
        "candidate_name": None,
        "question": None,
        "reason": None,
    })

    result = handler.interpret_message(
        "Change the salary expectation"
    )

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_REQUIREMENT_FIELDS"


def test_negative_experience_is_rejected():
    handler, _ = make_handler({
        "intent": "refine_requirements",
        "job_description": None,
        "requirement_changes": {
            "minimum_experience_years": -2
        },
        "candidate_ids": [],
        "candidate_name": None,
        "question": None,
        "reason": None,
    })

    result = handler.interpret_message(
        "Set minimum experience to negative two"
    )

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_EXPERIENCE"


def test_empty_message_is_rejected():
    handler, _ = make_handler({})

    result = handler.interpret_message(" ")

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_USER_MESSAGE"


def test_conversation_history_is_sent_to_model():
    handler, client = make_handler({
        "intent": "refine_requirements",
        "job_description": None,
        "requirement_changes": {
            "minimum_experience_years": 5
        },
        "candidate_ids": [],
        "candidate_name": None,
        "question": None,
        "reason": None,
    })

    history = [
        {
            "role": "user",
            "content": "Find Python developers",
        },
        {
            "role": "assistant",
            "content": "I found 10 candidates",
        },
    ]

    result = handler.interpret_message(
        "Increase experience to 5 years",
        current_requirements={
            "minimum_experience_years": 3
        },
        conversation_history=history,
    )

    assert result["success"] is True
    assert client.chat.completions.last_request is not None

    request_messages = client.chat.completions.last_request["messages"]
    prompt = request_messages[1]["content"]

    assert "Find Python developers" in prompt
    assert "Increase experience to 5 years" in prompt
