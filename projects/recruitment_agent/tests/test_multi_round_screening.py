
from projects.recruitment_agent.agent import nodes


ACCESS_CONTEXT = {
    "user_id": "recruiter_001",
    "role": "recruiter",
}

REQUIREMENTS = {
    "job_title": "Backend Developer",
    "required_skills": ["Python", "FastAPI"],
    "preferred_skills": ["Docker"],
    "role_keywords": ["Backend Developer"],
    "project_keywords": ["REST API"],
    "minimum_experience_years": 2,
}


class MockRegistry:
    pass


class MockRAGAdapter:
    def __init__(self, registry=None):
        self.calls = []

    def search_candidates(self, **kwargs):
        self.calls.append(kwargs)

        candidate_id = kwargs["candidate_ids"][0]

        return {
            "success": True,
            "data": [{
                "candidate_id": candidate_id,
                "chunk_id": f"round2_{candidate_id}",
                "content": "Additional Python and FastAPI experience",
                "section": "experience",
                "source_file": "resume.pdf",
            }],
            "error": None,
        }


def test_round2_retrieves_only_top_ranked_candidates(monkeypatch):
    mock_adapter = MockRAGAdapter()

    monkeypatch.setattr(
        nodes,
        "CandidateRegistry",
        lambda: MockRegistry(),
    )

    monkeypatch.setattr(
        nodes,
        "RAGAdapter",
        lambda registry: mock_adapter,
    )

    state = {
        "ranked_candidates": [
            {"candidate_id": "candidate_001"},
            {"candidate_id": "candidate_002"},
            {"candidate_id": "candidate_003"},
        ],
        "top_k": 2,
        "requirements": REQUIREMENTS,
        "access_context": ACCESS_CONTEXT,
        "filters": {"requisition_id": "REQ-001"},
    }

    result = nodes.round2_targeted_retrieval_node(state)

    assert result["error"] is None
    assert result["round2_candidate_ids"] == [
        "candidate_001",
        "candidate_002",
    ]

    assert len(mock_adapter.calls) == 2

    assert mock_adapter.calls[0]["candidate_ids"] == [
        "candidate_001"
    ]

    assert mock_adapter.calls[1]["candidate_ids"] == [
        "candidate_002"
    ]

    assert mock_adapter.calls[0]["filters"]["requisition_id"] == "REQ-001"

    assert len(result["round2_evidence"]) == 2


def test_round2_stops_when_targeted_retrieval_fails(monkeypatch):
    class FailingRAGAdapter:
        def __init__(self, registry=None):
            pass

        def search_candidates(self, **kwargs):
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "INVALID_ACCESS_CONTEXT",
                    "message": "Access denied",
                },
            }

    monkeypatch.setattr(
        nodes,
        "CandidateRegistry",
        lambda: MockRegistry(),
    )

    monkeypatch.setattr(
        nodes,
        "RAGAdapter",
        FailingRAGAdapter,
    )

    state = {
        "ranked_candidates": [
            {"candidate_id": "candidate_001"},
        ],
        "top_k": 1,
        "requirements": REQUIREMENTS,
        "access_context": ACCESS_CONTEXT,
    }

    result = nodes.round2_targeted_retrieval_node(state)

    assert result["current_step"] == "round2_retrieval_failed"
    assert result["error"]["code"] == "ROUND2_CANDIDATE_SEARCH_FAILED"


def test_deep_evaluation_deduplicates_combined_evidence(monkeypatch):
    captured = {}

    class MockRanker:
        def __init__(self, registry):
            pass

        def rank_candidates(self, evidence, requirements, top_k):
            captured["evidence"] = evidence
            captured["requirements"] = requirements
            captured["top_k"] = top_k

            return {
                "success": True,
                "data": [{
                    "candidate_id": "candidate_001",
                    "candidate_name": "Candidate One",
                    "rank": 1,
                    "eligibility": "eligible",
                    "final_score": 85.0,
                    "strengths": ["Python evidenced"],
                    "gaps": [],
                    "evidence": evidence,
                }],
                "error": None,
            }

    monkeypatch.setattr(
        nodes,
        "CandidateRegistry",
        lambda: MockRegistry(),
    )

    monkeypatch.setattr(nodes, "CandidateRanker", MockRanker)

    original_chunk = {
        "candidate_id": "candidate_001",
        "chunk_id": "chunk_001",
        "content": "Python experience",
        "section": "experience",
    }

    additional_chunk = {
        "candidate_id": "candidate_001",
        "chunk_id": "chunk_002",
        "content": "FastAPI project experience",
        "section": "projects",
    }

    state = {
        "round2_candidate_ids": ["candidate_001"],
        "candidate_evidence": [
            original_chunk,
        ],
        "round2_evidence": [
            original_chunk.copy(),
            additional_chunk,
        ],
        "requirements": REQUIREMENTS,
    }

    result = nodes.deep_evaluate_candidates_node(state)

    assert result["error"] is None
    assert result["current_step"] == "deep_evaluation_completed"

    assert len(captured["evidence"]) == 2

    assert {
        item["chunk_id"] for item in captured["evidence"]
    } == {"chunk_001", "chunk_002"}

    assert captured["top_k"] == 1

    assert len(result["deep_evaluations"]) == 1
    assert len(result["shortlist"]) == 1


def test_missing_required_skills_lead_to_verification_not_rejection():
    state = {
        "requirements": REQUIREMENTS,
        "deep_evaluations": [{
            "candidate_id": "candidate_001",
            "candidate_name": "Candidate One",
            "rank": 1,
            "final_score": 70.0,
            "eligibility": "not_meeting_required_skills",
            "skill_analysis": {
                "required": {
                    "missing": ["FastAPI"],
                },
            },
            "experience_analysis": {
                "status": "meets_requirement",
            },
            "project_analysis": {
                "missing": [],
            },
            "qualification_analysis": {
                "missing_education": [],
            },
            "strengths": ["Python evidenced"],
            "gaps": ["FastAPI not evidenced"],
            "evidence": [],
        }],
    }

    result = nodes.generate_final_recommendations_node(state)

    assert result["error"] is None

    recommendation = result["final_recommendations"][0]

    assert recommendation["recommendation"] == "hold_for_verification"
    assert "FastAPI" in recommendation["reasons"][0]

    assert result["recommendation_summary"] == {
        "total_evaluated": 1,
        "proceed": 0,
        "hold_for_verification": 1,
        "do_not_proceed": 0,
    }


def test_direct_experience_below_requirement_is_flagged():
    state = {
        "requirements": REQUIREMENTS,
        "deep_evaluations": [{
            "candidate_id": "candidate_002",
            "candidate_name": "Candidate Two",
            "rank": 2,
            "final_score": 55.0,
            "skill_analysis": {
                "required": {
                    "missing": [],
                },
            },
            "experience_analysis": {
                "status": "below_requirement",
            },
            "project_analysis": {
                "missing": [],
            },
            "qualification_analysis": {
                "missing_education": [],
            },
            "strengths": [],
            "gaps": [],
            "evidence": [],
        }],
    }

    result = nodes.generate_final_recommendations_node(state)

    recommendation = result["final_recommendations"][0]

    assert recommendation["recommendation"] == "do_not_proceed"
    assert result["recommendation_summary"]["do_not_proceed"] == 1


def test_report_contains_round2_and_final_recommendations(monkeypatch):
    class MockFileSystemAdapter:
        def save_report(self, report_id, content):
            return {
                "success": True,
                "data": {
                    "report_id": report_id,
                },
                "error": None,
            }

    monkeypatch.setattr(
        nodes,
        "FileSystemAdapter",
        MockFileSystemAdapter,
    )

    state = {
        "requirements": REQUIREMENTS,
        "candidate_evidence": [{"chunk_id": "chunk_001"}],
        "ranked_candidates": [{
            "candidate_id": "candidate_001",
            "candidate_name": "Candidate One",
            "rank": 1,
            "final_score": 80,
            "eligibility": "eligible",
            "strengths": ["Python"],
            "gaps": [],
        }],
        "round2_candidate_ids": ["candidate_001"],
        "round2_evidence": [{
            "candidate_id": "candidate_001",
            "chunk_id": "round2_001",
        }],
        "deep_evaluations": [{
            "candidate_id": "candidate_001",
            "candidate_name": "Candidate One",
            "rank": 1,
            "final_score": 85,
            "eligibility": "eligible",
            "relevant_experience_years": 3,
            "strengths": ["Python evidenced"],
            "gaps": [],
            "evidence": [
                {"chunk_id": "chunk_001"},
                {"chunk_id": "round2_001"},
            ],
        }],
        "shortlist": [],
        "final_recommendations": [{
            "candidate_id": "candidate_001",
            "candidate_name": "Candidate One",
            "rank": 1,
            "final_score": 85,
            "recommendation": "proceed",
            "experience_status": "meets_requirement",
            "reasons": ["Mandatory requirements are evidenced."],
            "strengths": ["Python evidenced"],
            "gaps": [],
        }],
        "recommendation_summary": {
            "total_evaluated": 1,
            "proceed": 1,
            "hold_for_verification": 0,
            "do_not_proceed": 0,
        },
    }

    result = nodes.generate_report_node(state)

    assert result["error"] is None

    report = result["report"]

    assert "Round 2 - Targeted Evidence Retrieval" in report
    assert "Deep Candidate Evaluation" in report
    assert "Final Candidate Recommendations" in report
    assert "Candidate One" in report
    assert "Proceed" in report
