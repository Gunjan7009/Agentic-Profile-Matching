from datetime import datetime, timezone
from typing import Any

from projects.recruitment_agent.services.requirement_extractor import (
    RequirementExtractor,
)
from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry,
)
from projects.recruitment_agent.services.candidate_ranker import (
    CandidateRanker,
)
from projects.recruitment_agent.integrations.rag_adapter import RAGAdapter
from projects.recruitment_agent.integrations.filesystem_adapter import (
    FileSystemAdapter,
)


def extract_requirements_node(state: dict[str, Any]) -> dict[str, Any]:
    """Extract structured requirements from the job description."""

    try:
        extractor = RequirementExtractor()
        result = extractor.extract_requirements(state["job_description"])

        if not result.get("success"):
            return {
                "error": result.get("error"),
                "current_step": "requirement_extraction_failed",
            }

        requirements = result["data"]

        # Pydantic models are converted into dictionaries.
        if hasattr(requirements, "model_dump"):
            requirements = requirements.model_dump()
        elif not isinstance(requirements, dict):
            requirements = dict(requirements)

        return {
            "requirements": requirements,
            "current_step": "requirements_extracted",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "REQUIREMENT_EXTRACTION_ERROR",
                "message": str(exc),
            },
            "current_step": "requirement_extraction_failed",
        }


def search_candidates_node(state: dict[str, Any]) -> dict[str, Any]:
    """Retrieve resume evidence for candidates the user is authorized to access."""

    try:
        access_context = state.get("access_context")

        if not access_context:
            return {
                "error": {
                    "code": "MISSING_ACCESS_CONTEXT",
                    "message": "Authenticated user context is required.",
                },
                "current_step": "candidate_search_failed",
            }

        registry = CandidateRegistry()
        rag_adapter = RAGAdapter(registry=registry)

        result = rag_adapter.get_all_candidate_evidence(
            access_context=access_context,
            filters=state.get("filters"),
            sections=["summary", "skills", "general"],
        )

        if not result.get("success"):
            return {
                "error": result.get("error"),
                "current_step": "candidate_search_failed",
            }

        evidence = result.get("data", [])

        if isinstance(evidence, dict):
            evidence = evidence.get("evidence", [])

        return {
            "candidate_evidence": evidence,
            "current_step": "candidates_retrieved",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "CANDIDATE_SEARCH_ERROR",
                "message": str(exc),
            },
            "current_step": "candidate_search_failed",
        }


def rank_candidates_node(state: dict[str, Any]) -> dict[str, Any]:
    """Score and rank retrieved candidates against the extracted requirements."""

    try:
        registry = CandidateRegistry()
        ranker = CandidateRanker(registry=registry)

        result = ranker.rank_candidates(
            evidence=state.get("candidate_evidence", []),
            requirements=state["requirements"],
            top_k=state.get("top_k", 10),
        )

        if not result.get("success"):
            return {
                "error": result.get("error"),
                "current_step": "candidate_ranking_failed",
            }


        ranked_candidates = result.get("data", [])

        # Keep the top-ranked candidates for recruiter review.
        top_candidates = ranked_candidates[:state.get("top_k", 10)]

        # Only candidates meeting the eligibility criteria enter the shortlist.
        shortlist = [
            candidate
            for candidate in top_candidates
            if candidate.get("eligibility") == "eligible"
        ]

        return {
            "ranked_candidates": ranked_candidates,
            "shortlist": shortlist,
            "current_step": "candidates_ranked",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "CANDIDATE_RANKING_ERROR",
                "message": str(exc),
            },
            "current_step": "candidate_ranking_failed",
        }



def _build_round2_query(requirements: dict[str, Any]) -> str:
    """Build a focused search query from the extracted job requirements."""

    def clean_list(key):
        value = requirements.get(key, [])

        if isinstance(value, str):
            return [value.strip()] if value.strip() else []

        if isinstance(value, (list, tuple, set)):
            return [
                item.strip()
                for item in value
                if isinstance(item, str) and item.strip()
            ]

        return []

    query_parts = []

    job_title = requirements.get("job_title")
    if isinstance(job_title, str) and job_title.strip():
        query_parts.append(f"Job role: {job_title.strip()}")

    for key, label in [
        ("role_keywords", "Relevant experience"),
        ("required_skills", "Required technical skills"),
        ("preferred_skills", "Preferred skills"),
        ("project_keywords", "Relevant project experience"),
    ]:
        values = clean_list(key)

        if values:
            query_parts.append(f"{label}: {', '.join(values)}")

    minimum_experience = requirements.get("minimum_experience_years")

    if minimum_experience is not None:
        query_parts.append(
            f"Minimum experience requirement: {minimum_experience} years"
        )

    return ". ".join(query_parts)


def round2_targeted_retrieval_node(
    state: dict[str, Any]
) -> dict[str, Any]:
    """
    Retrieve additional resume evidence for the top Round 1 candidates.

    Every search is restricted to one candidate ID and still passes
    through the RAG adapter's authorization checks.
    """

    try:
        ranked_candidates = state.get("ranked_candidates", [])
        top_k = state.get("top_k", 10)

        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
            return {
                "error": {
                    "code": "INVALID_TOP_K",
                    "message": "top_k must be a positive integer.",
                },
                "current_step": "round2_retrieval_failed",
            }

        # Select the top-ranked candidates from Round 1.
        selected_candidates = ranked_candidates[:top_k]

        candidate_ids = list(dict.fromkeys(
            candidate.get("candidate_id")
            for candidate in selected_candidates
            if isinstance(candidate.get("candidate_id"), str)
            and candidate.get("candidate_id").strip()
        ))

        if not candidate_ids:
            return {
                "round2_candidate_ids": [],
                "round2_evidence": [],
                "current_step": "round2_no_candidates",
                "error": None,
            }

        access_context = state.get("access_context")

        if not access_context:
            return {
                "error": {
                    "code": "MISSING_ACCESS_CONTEXT",
                    "message": "Authenticated user context is required.",
                },
                "current_step": "round2_retrieval_failed",
            }

        requirements = state.get("requirements", {})

        if not isinstance(requirements, dict):
            return {
                "error": {
                    "code": "INVALID_REQUIREMENTS",
                    "message": "Requirements must be a dictionary.",
                },
                "current_step": "round2_retrieval_failed",
            }

        query = _build_round2_query(requirements)

        if not query.strip():
            return {
                "error": {
                    "code": "EMPTY_ROUND2_QUERY",
                    "message": "Could not build a targeted search query.",
                },
                "current_step": "round2_retrieval_failed",
            }

        registry = CandidateRegistry()
        rag_adapter = RAGAdapter(registry=registry)

        round2_evidence = []

        # Search each candidate separately to keep evidence isolated.
        for candidate_id in candidate_ids:
            result = rag_adapter.search_candidates(
                query=query,
                access_context=access_context,
                filters=state.get("filters"),
                top_k=8,
                candidate_ids=[candidate_id],
                sections=[
                    "experience",
                    "projects",
                    "education",
                    "certifications",
                ],
            )

            if not result.get("success"):
                return {
                    "error": {
                        "code": "ROUND2_CANDIDATE_SEARCH_FAILED",
                        "message": (
                            f"Targeted retrieval failed for candidate "
                            f"{candidate_id}: {result.get('error')}"
                        ),
                    },
                    "current_step": "round2_retrieval_failed",
                }

            evidence = result.get("data") or []

            # Defense in depth: retain only evidence belonging to
            # the candidate currently being searched.
            for item in evidence:
                if item.get("candidate_id") == candidate_id:
                    round2_evidence.append(item)

        return {
            "round2_candidate_ids": candidate_ids,
            "round2_evidence": round2_evidence,
            "current_step": "round2_evidence_retrieved",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "ROUND2_RETRIEVAL_ERROR",
                "message": str(exc),
            },
            "current_step": "round2_retrieval_failed",
        }

    
def deep_evaluate_candidates_node(
    state: dict[str, Any]
) -> dict[str, Any]:
    """
    Re-evaluate Round 2 candidates using combined Round 1 and
    Round 2 evidence, without double-counting duplicate chunks.
    """

    try:
        candidate_ids = state.get("round2_candidate_ids", [])

        if not candidate_ids:
            return {
                "deep_evaluations": [],
                "shortlist": [],
                "current_step": "deep_evaluation_completed",
                "error": None,
            }

        candidate_id_set = set(candidate_ids)

        round1_evidence = state.get("candidate_evidence", [])
        round2_evidence = state.get("round2_evidence", [])

        combined_evidence = []
        seen_chunks = set()

        for item in round1_evidence + round2_evidence:
            candidate_id = item.get("candidate_id")

            # Evaluate only candidates selected in Round 2.
            if candidate_id not in candidate_id_set:
                continue

            chunk_id = item.get("chunk_id")

            # Prefer chunk ID for deduplication.
            # Fall back to content and section if no ID exists.
            if chunk_id:
                dedup_key = (candidate_id, chunk_id)
            else:
                dedup_key = (
                    candidate_id,
                    item.get("section"),
                    item.get("source_file"),
                    item.get("content"),
                )

            if dedup_key in seen_chunks:
                continue

            seen_chunks.add(dedup_key)
            combined_evidence.append(item)

        if not combined_evidence:
            return {
                "error": {
                    "code": "NO_DEEP_EVALUATION_EVIDENCE",
                    "message": (
                        "No combined resume evidence was available "
                        "for the selected candidates."
                    ),
                },
                "current_step": "deep_evaluation_failed",
            }

        registry = CandidateRegistry()
        ranker = CandidateRanker(registry=registry)

        result = ranker.rank_candidates(
            evidence=combined_evidence,
            requirements=state.get("requirements", {}),
            top_k=len(candidate_ids),
        )

        if not result.get("success"):
            return {
                "error": result.get("error"),
                "current_step": "deep_evaluation_failed",
            }

        deep_evaluations = result.get("data", [])

        # Keep the original Round 1 ranking intact.
        # Update the shortlist using the deeper evaluation.
        shortlist = [
            candidate
            for candidate in deep_evaluations
            if candidate.get("eligibility") == "eligible"
        ]

        return {
            "deep_evaluations": deep_evaluations,
            "shortlist": shortlist,
            "current_step": "deep_evaluation_completed",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "DEEP_EVALUATION_ERROR",
                "message": str(exc),
            },
            "current_step": "deep_evaluation_failed",
        }


def generate_final_recommendations_node(
    state: dict[str, Any]
) -> dict[str, Any]:
    """
    Generate evidence-based recruiter recommendations.

    Missing resume evidence is treated as a verification gap,
    not as proof that a candidate lacks a skill.
    """

    try:
        evaluations = state.get("deep_evaluations", [])
        requirements = state.get("requirements", {})

        if not isinstance(requirements, dict):
            return {
                "error": {
                    "code": "INVALID_REQUIREMENTS",
                    "message": "Requirements must be a dictionary.",
                },
                "current_step": "recommendation_generation_failed",
            }

        minimum_experience = requirements.get(
            "minimum_experience_years"
        )

        recommendations = []

        for candidate in evaluations:
            skill_analysis = candidate.get("skill_analysis", {})
            required_skills = skill_analysis.get("required", {})

            missing_skills = required_skills.get("missing", [])
            experience = candidate.get("experience_analysis", {})
            experience_status = experience.get("status")

            project_analysis = candidate.get("project_analysis", {})
            qualification_analysis = candidate.get(
                "qualification_analysis", {}
            )

            missing_projects = project_analysis.get("missing", [])
            missing_education = qualification_analysis.get(
                "missing_education", []
            )

            reasons = []

            # A direct employment-title match below the stated
            # minimum is affirmative evidence of insufficient
            # relevant experience according to the ranker's model.
            if experience_status == "below_requirement":
                status = "do_not_proceed"
                reasons.append(
                    "Directly matched employment experience is below "
                    "the stated minimum requirement."
                )

            else:
                verification_gaps = []

                if missing_skills:
                    verification_gaps.append(
                        "Required skills not evidenced: "
                        + ", ".join(missing_skills)
                    )

                if experience_status in (
                    "not_evidenced",
                    "related_experience_below_requirement",
                ):
                    verification_gaps.append(
                        "Required relevant experience needs verification."
                    )

                if missing_projects:
                    verification_gaps.append(
                        "Project experience not evidenced: "
                        + ", ".join(missing_projects)
                    )

                if missing_education:
                    verification_gaps.append(
                        "Required education not evidenced: "
                        + ", ".join(missing_education)
                    )

                if verification_gaps:
                    status = "hold_for_verification"
                    reasons.extend(verification_gaps)

                else:
                    status = "proceed"
                    reasons.append(
                        "Available resume evidence supports the stated "
                        "mandatory requirements."
                    )

            recommendations.append({
                "candidate_id": candidate.get("candidate_id"),
                "candidate_name": candidate.get("candidate_name"),
                "rank": candidate.get("rank"),
                "final_score": candidate.get("final_score"),
                "recommendation": status,
                "reasons": reasons,
                "strengths": candidate.get("strengths", []),
                "gaps": candidate.get("gaps", []),
                "experience_status": experience_status,
                "missing_required_skills": missing_skills,
                "evidence": candidate.get("evidence", []),
            })

        summary = {
            "total_evaluated": len(recommendations),
            "proceed": sum(
                item["recommendation"] == "proceed"
                for item in recommendations
            ),
            "hold_for_verification": sum(
                item["recommendation"] == "hold_for_verification"
                for item in recommendations
            ),
            "do_not_proceed": sum(
                item["recommendation"] == "do_not_proceed"
                for item in recommendations
            ),
        }

        return {
            "final_recommendations": recommendations,
            "recommendation_summary": summary,
            "current_step": "recommendations_generated",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "FINAL_RECOMMENDATION_ERROR",
                "message": str(exc),
            },
            "current_step": "recommendation_generation_failed",
        }

    

def generate_report_node(state: dict[str, Any]) -> dict[str, Any]:
    """Generate and save a complete multi-round Markdown recruitment report."""

    try:
        shortlist = state.get("shortlist", [])
        ranked_candidates = state.get("ranked_candidates", [])
        round2_candidate_ids = state.get("round2_candidate_ids", [])
        round2_evidence = state.get("round2_evidence", [])
        deep_evaluations = state.get("deep_evaluations", [])
        recommendations = state.get("final_recommendations", [])
        recommendation_summary = state.get("recommendation_summary", {})
        requirements = state.get("requirements", {})
        round1_evidence = state.get("candidate_evidence", [])

        # Count Round 2 chunks that were not already present in Round 1.
        # Include candidate_id in the key to avoid cross-candidate collisions.
        round1_chunk_keys = {
            (item.get("candidate_id"), item.get("chunk_id"))
            for item in round1_evidence
            if item.get("chunk_id")
        }
        round2_chunk_keys = {
            (item.get("candidate_id"), item.get("chunk_id"))
            for item in round2_evidence
            if item.get("chunk_id")
        }
        new_round2_chunk_keys = round2_chunk_keys - round1_chunk_keys

        report_id = state.get("report_id") or (
            "recruitment_report_"
            + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        )

        lines = [
            "# Recruitment Screening Report",
            "",
            f"**Report ID:** {report_id}",
            f"**Generated (UTC):** {datetime.now(timezone.utc).isoformat()}",
            "",
            "## 1. Job Requirements",
            "",
            f"**Position:** {requirements.get('job_title') or 'Not specified'}",
            "",
            f"**Required Skills:** {', '.join(requirements.get('required_skills', [])) or 'Not specified'}",
            "",
            f"**Preferred Skills:** {', '.join(requirements.get('preferred_skills', [])) or 'Not specified'}",
            "",
            f"**Minimum Experience:** "
            f"{requirements.get('minimum_experience_years') if requirements.get('minimum_experience_years') is not None else 'Not specified'} years",
            "",
            "## 2. Screening Overview",
            "",
            f"- **Round 1 evidence chunks:** {len(state.get('candidate_evidence', []))}",
            f"- **Candidates ranked:** {len(ranked_candidates)}",
            f"- **Candidates selected for Round 2:** {len(round2_candidate_ids)}",
            f"- **Round 2 evidence chunks retrieved:** {len(round2_evidence)}",
            f"- **New unique Round 2 chunks:** {len(new_round2_chunk_keys)}",
            f"- **Candidates deeply evaluated:** {len(deep_evaluations)}",
            f"- **Eligible shortlist:** {len(shortlist)}",
            "",
            "## 3. Round 1 - Initial Candidate Ranking",
            "",
        ]

        if not ranked_candidates:
            lines.append("No candidates were found during initial screening.")
        else:
            for candidate in ranked_candidates[:10]:
                lines.extend([
                    f"### Rank {candidate.get('rank', '-')}: "
                    f"{candidate.get('candidate_name') or 'Unknown'}",
                    "",
                    f"- **Candidate ID:** {candidate.get('candidate_id', 'N/A')}",
                    f"- **Score:** {candidate.get('final_score', 'N/A')}",
                    f"- **Eligibility:** {candidate.get('eligibility', 'Not specified')}",
                    f"- **Relevant Experience:** {candidate.get('relevant_experience_years', 'N/A')} years",
                    f"- **Strengths:** {', '.join(candidate.get('strengths', [])) or 'Not specified'}",
                    f"- **Gaps:** {', '.join(candidate.get('gaps', [])) or 'None listed'}",
                    "",
                ])

        lines.extend([
            "## 4. Round 2 - Targeted Evidence Retrieval",
            "",
        ])

        if not round2_candidate_ids:
            lines.append("No candidates were selected for Round 2.")
        else:
            lines.append(
                f"Targeted retrieval was performed for "
                f"{len(round2_candidate_ids)} candidates."
            )
            lines.append("")

            for candidate_id in round2_candidate_ids:
                candidate_chunks = [
                    item for item in round2_evidence
                    if item.get("candidate_id") == candidate_id
                ]

                candidate = next(
                    (
                        item for item in ranked_candidates
                        if item.get("candidate_id") == candidate_id
                    ),
                    {},
                )

                lines.extend([
                    f"### {candidate.get('candidate_name') or 'Unknown'} "
                    f"({candidate_id})",
                    "",
                    f"- **Additional evidence chunks retrieved:** {len(candidate_chunks)}",
                    "",
                ])

        lines.extend([
            "## 5. Deep Candidate Evaluation",
            "",
        ])

        if not deep_evaluations:
            lines.append("No candidates completed deep evaluation.")
        else:
            for candidate in deep_evaluations:
                lines.extend([
                    f"### Rank {candidate.get('rank', '-')}: "
                    f"{candidate.get('candidate_name') or 'Unknown'}",
                    "",
                    f"- **Candidate ID:** {candidate.get('candidate_id', 'N/A')}",
                    f"- **Deep Evaluation Score:** {candidate.get('final_score', 'N/A')}",
                    f"- **Eligibility:** {candidate.get('eligibility', 'Not specified')}",
                    f"- **Relevant Experience:** {candidate.get('relevant_experience_years', 'N/A')} years",
                    f"- **Strengths:** {', '.join(candidate.get('strengths', [])) or 'Not specified'}",
                    f"- **Gaps:** {', '.join(candidate.get('gaps', [])) or 'None listed'}",
                    f"- **Combined evidence chunks:** {len(candidate.get('evidence', []))}",
                    "",
                ])

        lines.extend([
            "## 6. Final Candidate Recommendations",
            "",
            "### Recommendation Summary",
            "",
            f"- **Total evaluated:** {recommendation_summary.get('total_evaluated', len(recommendations))}",
            f"- **Proceed:** {recommendation_summary.get('proceed', 0)}",
            f"- **Hold for verification:** {recommendation_summary.get('hold_for_verification', 0)}",
            f"- **Do not proceed:** {recommendation_summary.get('do_not_proceed', 0)}",
            "",
        ])

        if not recommendations:
            lines.append("No final recommendations are available.")
        else:
            for recommendation in recommendations:
                lines.extend([
                    f"### {recommendation.get('rank', '-')}. "
                    f"{recommendation.get('candidate_name') or 'Unknown'}",
                    "",
                    f"- **Candidate ID:** {recommendation.get('candidate_id', 'N/A')}",
                    f"- **Recommendation:** {recommendation.get('recommendation', 'Not specified').replace('_', ' ').title()}",
                    f"- **Deep Evaluation Score:** {recommendation.get('final_score', 'N/A')}",
                    f"- **Experience Status:** {recommendation.get('experience_status', 'Not specified')}",
                    "",
                    "**Reasoning:**",
                    "",
                ])

                reasons = recommendation.get("reasons", [])

                if reasons:
                    for reason in reasons:
                        lines.append(f"- {reason}")
                else:
                    lines.append("- No additional reasoning available.")

                lines.extend([
                    "",
                    "**Strengths:**",
                    "",
                ])

                strengths = recommendation.get("strengths", [])

                if strengths:
                    for strength in strengths:
                        lines.append(f"- {strength}")
                else:
                    lines.append("- Not specified.")

                lines.extend([
                    "",
                    "**Gaps:**",
                    "",
                ])

                gaps = recommendation.get("gaps", [])

                if gaps:
                    for gap in gaps:
                        lines.append(f"- {gap}")
                else:
                    lines.append("- None listed.")

                lines.append("")

        # Final shortlist must agree with final recruiter recommendations.
        final_shortlist = [
            candidate
            for candidate in recommendations
            if candidate.get("recommendation") == "proceed"
        ]

        lines.extend([
            "## 7. Final Eligible Shortlist",
            "",
        ])

        if not final_shortlist:
            lines.append(
                "No candidates currently meet all final recommendation "
                "criteria based on the available resume evidence."
            )
        else:
            for candidate in final_shortlist:
                lines.append(
                    f"- **{candidate.get('candidate_name') or 'Unknown'}** "
                    f"(Rank: {candidate.get('rank', '-')}, "
                    f"Score: {candidate.get('final_score', 'N/A')})"
                )
        lines.extend([
            "",
            "## 8. Recruiter Feedback",
            "",
            state.get("feedback") or "No feedback provided yet.",
            "",
            "---",
            "**Important:** This report is based on resume evidence available "
            "to the authorized screening workflow. Missing resume evidence "
            "does not prove that a candidate lacks a skill or qualification. "
            "Recommendations are decision-support outputs and should be "
            "reviewed by the recruiter before any hiring decision.",
        ])

        report = "\n".join(lines)

        filesystem = FileSystemAdapter()
        save_result = filesystem.save_report(
            report_id=report_id,
            content=report,
        )

        if not save_result.get("success"):
            return {
                "report": report,
                "report_id": report_id,
                "saved_report": save_result,
                "error": save_result.get("error"),
                "current_step": "report_save_failed",
            }

        return {
            "report": report,
            "report_id": report_id,
            "saved_report": save_result,
            "current_step": "report_generated",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": {
                "code": "REPORT_GENERATION_ERROR",
                "message": str(exc),
            },
            "current_step": "report_generation_failed",
        }