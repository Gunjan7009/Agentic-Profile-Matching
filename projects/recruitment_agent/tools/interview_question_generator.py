"""Permission-aware interview question generation from candidate evidence."""

from typing import Any

from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry,
)


class InterviewQuestionGenerator:
    """Generate interview questions grounded in an authorized candidate profile."""

    def __init__(self, registry: CandidateRegistry | None = None):
        self.registry = registry or CandidateRegistry()

    @staticmethod
    def _error(code: str, message: str) -> dict[str, Any]:
        return {
            "success": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
                "retryable": False,
            },
        }

    @staticmethod
    def _as_list(value: Any) -> list:
        return value if isinstance(value, list) else []

    def generate_interview_questions(
        self,
        candidate_id: str,
        access_context: dict[str, Any],
        ranked_candidate: dict[str, Any] | None = None,
        requisition_id: str | None = None,
        max_questions: int = 8,
    ) -> dict[str, Any]:
        """Generate evidence-based questions for one authorized candidate.

        Pass the candidate's result from CandidateRanker.rank_candidates as
        ``ranked_candidate`` to include job-specific strengths and gaps.
        Without it, questions are based on the registry profile only.
        """

        if not isinstance(candidate_id, str) or not candidate_id.strip():
            return self._error(
                "INVALID_CANDIDATE_ID",
                "Provide a non-empty candidate ID.",
            )
        candidate_id = candidate_id.strip()

        if not isinstance(access_context, dict):
            return self._error(
                "INVALID_ACCESS_CONTEXT",
                "Authenticated access context must be a dictionary.",
            )

        user_id = access_context.get("user_id")
        user_role = access_context.get("role")
        if (
            not isinstance(user_id, str) or not user_id.strip()
            or not isinstance(user_role, str) or not user_role.strip()
        ):
            return self._error(
                "INVALID_ACCESS_CONTEXT",
                "Access context must contain authenticated user_id and role.",
            )

        if (
            not isinstance(max_questions, int)
            or isinstance(max_questions, bool)
            or max_questions < 1
            or max_questions > 20
        ):
            return self._error(
                "INVALID_MAX_QUESTIONS",
                "max_questions must be an integer between 1 and 20.",
            )

        # Authorize before retrieving the candidate profile.
        authorized_ids = set(
            self.registry.get_authorized_candidate_ids(
                user_id=user_id,
                user_role=user_role,
                requisition_id=requisition_id,
            )
        )
        if candidate_id not in authorized_ids:
            return self._error(
                "CANDIDATE_ACCESS_DENIED",
                "You are not authorized to access this candidate.",
            )

        profile = self.registry.get_candidate(candidate_id)
        if not profile:
            return self._error(
                "CANDIDATE_NOT_FOUND",
                "The requested candidate profile could not be retrieved.",
            )

        if ranked_candidate is not None and not isinstance(ranked_candidate, dict):
            return self._error(
                "INVALID_RANKING_DATA",
                "ranked_candidate must be a dictionary when provided.",
            )
        if (
            isinstance(ranked_candidate, dict)
            and ranked_candidate.get("candidate_id") != candidate_id
        ):
            return self._error(
                "RANKING_CANDIDATE_MISMATCH",
                "Ranking data must belong to the requested candidate.",
            )

        skills = self._as_list(profile.get("skills"))
        projects = self._as_list(profile.get("projects"))
        employment = self._as_list(profile.get("employment_history"))
        education = self._as_list(profile.get("education"))
        ranking = ranked_candidate or {}
        gaps = self._as_list(ranking.get("gaps"))
        strengths = self._as_list(ranking.get("strengths"))

        questions: list[dict[str, str]] = []

        def add(category: str, question: str, basis: str, focus: str) -> None:
            if len(questions) < max_questions:
                questions.append({
                    "category": category,
                    "question": question,
                    "basis": basis,
                    "evaluation_focus": focus,
                })

        # Ask about skills actually listed in the candidate profile.
        for skill in skills[:3]:
            if isinstance(skill, str) and skill.strip():
                add(
                    "Technical skills",
                    f"Can you describe a practical task where you used {skill.strip()}? "
                    "What was your contribution and what trade-offs did you consider?",
                    f"The candidate profile lists {skill.strip()}.",
                    "Hands-on experience, individual contribution, and technical reasoning.",
                )

        # Project questions are based only on project descriptions in the profile.
        for project in projects[:2]:
            if isinstance(project, str) and project.strip():
                add(
                    "Project deep dive",
                    "Please walk me through this project: "
                    f"{project.strip()} What problem were you solving, what did you own, "
                    "and how did you measure the outcome?",
                    "The question refers to a project recorded in the candidate profile.",
                    "Problem understanding, ownership, implementation details, and outcomes.",
                )

        # Use the ranking output to investigate job-specific gaps.
        for gap in gaps[:3]:
            if isinstance(gap, str) and gap.strip():
                add(
                    "Role-specific gap",
                    f"The screening analysis identified this potential gap: {gap.strip()} "
                    "Can you share relevant experience or explain how you would approach "
                    "this area?",
                    f"Potential gap from the supplied candidate ranking: {gap.strip()}",
                    "Validate the gap fairly and distinguish missing resume evidence from missing ability.",
                )

        # Experience questions use the stored experience values without conflating them.
        stated_years = profile.get("total_experience_years")
        calculated_years = profile.get("calculated_experience_years")
        if stated_years is not None:
            experience_basis = f"The profile states {stated_years} years of experience."
            if calculated_years is not None:
                experience_basis += (
                    f" Date-based calculation is {calculated_years} years; "
                    "treat this as an estimate, not a replacement for stated experience."
                )
            add(
                "Experience",
                "Could you walk me through the roles most relevant to this position, "
                "including your responsibilities and the work you personally delivered?",
                experience_basis,
                "Role relevance, timeline clarity, responsibilities, and depth of contribution.",
            )

        if employment:
            first_role = employment[0]
            if isinstance(first_role, dict):
                role = first_role.get("job_title") or first_role.get("title")
                company = first_role.get("company")
                if role or company:
                    role_detail = " at ".join(
                        str(part) for part in (role, company) if part
                    )
                    add(
                        "Employment history",
                        f"Your profile includes {role_detail}. What were your main "
                        "responsibilities, and which achievement best demonstrates your impact?",
                        f"Employment history recorded in the candidate profile: {role_detail}.",
                        "Specific responsibilities, measurable impact, and consistency with the profile.",
                    )

        if education:
            first_education = education[0]
            if isinstance(first_education, str) and first_education.strip():
                add(
                    "Education",
                    "Which knowledge or skills from your education have you applied "
                    "most directly in your professional work?",
                    f"Education recorded in the candidate profile: {first_education.strip()}.",
                    "Ability to connect foundational learning with practical work.",
                )

        if not questions:
            add(
                "Profile clarification",
                "Could you describe your most relevant professional experience, "
                "the work you personally delivered, and the skills you used?",
                "The available candidate profile contains insufficient detail for more specific questions.",
                "Clarify experience and gather evidence without assuming unrecorded skills.",
            )

        questions = questions[:max_questions]

        return {
            "success": True,
            "data": {
                "candidate_id": candidate_id,
                "candidate_name": profile.get("candidate_name"),
                "question_count": len(questions),
                "ranking_data_available": bool(ranking),
                "strengths_to_validate": strengths,
                "gaps_to_probe": gaps,
                "questions": questions,
            },
            "error": None,
        }


def generate_interview_questions(
    candidate_id: str,
    access_context: dict[str, Any],
    ranked_candidate: dict[str, Any] | None = None,
    requisition_id: str | None = None,
    max_questions: int = 8,
    registry: CandidateRegistry | None = None,
) -> dict[str, Any]:
    """Convenience function exposing the assignment's interview-question tool."""
    tool = InterviewQuestionGenerator(registry=registry)
    return tool.generate_interview_questions(
        candidate_id=candidate_id,
        access_context=access_context,
        ranked_candidate=ranked_candidate,
        requisition_id=requisition_id,
        max_questions=max_questions,
    )
