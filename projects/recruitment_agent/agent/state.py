
from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    # Conversation
    messages: list[dict[str, str]]
    user_message: str
    conversation_intent: str
    conversation_summary: str

    # Job description and extracted requirements
    job_description: str
    requirements: dict[str, Any]

    # Requirement refinement
    original_requirements: dict[str, Any]
    previous_requirements: dict[str, Any]
    requirement_changes: dict[str, Any]
    refinement_reason: str

    # Authenticated user context
    access_context: dict[str, Any]

    # Optional candidate search filters
    filters: dict[str, Any]

    # Round 1: Candidate retrieval and ranking
    candidate_evidence: list[dict[str, Any]]
    ranked_candidates: list[dict[str, Any]]
    shortlist: list[dict[str, Any]]
    top_k: int

    # Round 2: Targeted evidence retrieval
    round2_candidate_ids: list[str]
    round2_evidence: list[dict[str, Any]]

    # Deep candidate evaluation
    deep_evaluations: list[dict[str, Any]]

    # Final recommendations
    final_recommendations: list[dict[str, Any]]
    recommendation_summary: dict[str, Any]

    # Comparison and explainability
    comparison_result: dict[str, Any]
    ranking_explanation: str

    # Interview preparation
    interview_questions: list[dict[str, Any]]
    selected_candidate_id: str

    # Human feedback
    feedback: str
    feedback_history: list[str]
    feedback_status: str

    # Report generation
    report_id: str
    report: str
    saved_report: dict[str, Any]

    # Workflow status
    current_step: str
    error: dict[str, Any] | None
