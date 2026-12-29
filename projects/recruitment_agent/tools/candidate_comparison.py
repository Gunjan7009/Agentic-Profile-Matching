"""Permission-aware comparison of ranked candidate profiles."""

from typing import Any

from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry,
)


class CandidateComparisonTool:
    """Compare candidate profiles using registry and existing ranking data."""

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

    def compare_candidates(
        self,
        candidate_ids: list[str],
        access_context: dict[str, Any],
        ranked_candidates: list[dict[str, Any]] | None = None,
        requisition_id: str | None = None,
    ) -> dict[str, Any]:
        """Compare two or more candidates the authenticated user may access.

        ``ranked_candidates`` should be the ``data`` list returned by
        CandidateRanker.rank_candidates for the same job requirements.
        If it is omitted, profile comparison is still provided, but ranking
        scores and eligibility are reported as unavailable.
        """

        if (
            not isinstance(candidate_ids, list)
            or len(candidate_ids) < 2
            or any(not isinstance(item, str) or not item.strip()
                   for item in candidate_ids)
        ):
            return self._error(
                "INVALID_CANDIDATE_IDS",
                "Provide a list containing at least two non-empty candidate IDs.",
            )

        normalized_ids = [item.strip() for item in candidate_ids]

        if len(set(normalized_ids)) != len(normalized_ids):
            return self._error(
                "DUPLICATE_CANDIDATE_IDS",
                "Candidate IDs must be unique.",
            )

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

        authorized_ids = set(
            self.registry.get_authorized_candidate_ids(
                user_id=user_id,
                user_role=user_role,
                requisition_id=requisition_id,
            )
        )

        # Check the entire request before fetching any candidate profile.
        unauthorized_ids = [
            candidate_id for candidate_id in normalized_ids
            if candidate_id not in authorized_ids
        ]
        if unauthorized_ids:
            # Do not reveal whether an inaccessible ID exists.
            return self._error(
                "CANDIDATE_ACCESS_DENIED",
                "You are not authorized to compare one or more requested candidates.",
            )

        ranking_by_id: dict[str, dict[str, Any]] = {}
        if ranked_candidates is not None:
            if not isinstance(ranked_candidates, list):
                return self._error(
                    "INVALID_RANKING_DATA",
                    "ranked_candidates must be a list.",
                )
            for item in ranked_candidates:
                if isinstance(item, dict) and item.get("candidate_id"):
                    ranking_by_id[item["candidate_id"]] = item

        comparisons = []
        for candidate_id in normalized_ids:
            profile = self.registry.get_candidate(candidate_id)
            if not profile:
                # Normally impossible after authorization because the
                # authorization query joins to the candidates table.
                return self._error(
                    "CANDIDATE_NOT_FOUND",
                    "A requested candidate profile could not be retrieved.",
                )

            ranking = ranking_by_id.get(candidate_id, {})
            experience_analysis = ranking.get("experience_analysis") or {}
            skill_analysis = ranking.get("skill_analysis") or {}
            project_analysis = ranking.get("project_analysis") or {}
            qualification_analysis = (
                ranking.get("qualification_analysis") or {}
            )

            comparisons.append({
                "candidate_id": candidate_id,
                "candidate_name": profile.get("candidate_name"),
                "source_file": ranking.get("source_file"),
                "ranking": {
                    "rank": ranking.get("rank"),
                    "final_score": ranking.get("final_score"),
                    "eligibility": ranking.get("eligibility"),
                    "available": bool(ranking),
                },
                "experience": {
                    "stated_years": profile.get("total_experience_years"),
                    "calculated_years": profile.get(
                        "calculated_experience_years"
                    ),
                    "relevant_years": ranking.get(
                        "relevant_experience_years"
                    ),
                    "source": profile.get("experience_source"),
                    "analysis": experience_analysis,
                },
                "skills": {
                    "profile_skills": self._as_list(profile.get("skills")),
                    "required": skill_analysis.get("required", {}),
                    "preferred": skill_analysis.get("preferred", {}),
                },
                "projects": {
                    "profile_projects": self._as_list(
                        profile.get("projects")
                    ),
                    "analysis": project_analysis,
                },
                "education": {
                    "profile_education": self._as_list(
                        profile.get("education")
                    ),
                    "analysis": qualification_analysis,
                },
                "strengths": self._as_list(ranking.get("strengths")),
                "gaps": self._as_list(ranking.get("gaps")),
                "evidence": self._as_list(ranking.get("evidence")),
            })

        scored = [
            item for item in comparisons
            if isinstance(item["ranking"]["final_score"], (int, float))
        ]
        highest_scoring = None
        if scored:
            highest_scoring = max(
                scored,
                key=lambda item: item["ranking"]["final_score"],
            )["candidate_id"]

        return {
            "success": True,
            "data": {
                "candidate_count": len(comparisons),
                "ranking_data_available": bool(ranking_by_id),
                "highest_scoring_candidate_id": highest_scoring,
                "comparison_basis": (
                    "Existing ranking results and registry profiles."
                    if ranking_by_id
                    else "Registry profiles only; no ranking scores supplied."
                ),
                "candidates": comparisons,
            },
            "error": None,
        }


def compare_candidates(
    candidate_ids: list[str],
    access_context: dict[str, Any],
    ranked_candidates: list[dict[str, Any]] | None = None,
    requisition_id: str | None = None,
    registry: CandidateRegistry | None = None,
) -> dict[str, Any]:
    """Convenience function exposing the assignment's compare_candidates tool."""
    tool = CandidateComparisonTool(registry=registry)
    return tool.compare_candidates(
        candidate_ids=candidate_ids,
        access_context=access_context,
        ranked_candidates=ranked_candidates,
        requisition_id=requisition_id,
    )
