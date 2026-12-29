
"""Integration test for full-coverage candidate ranking."""

from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry,
)
from projects.recruitment_agent.integrations.rag_adapter import (
    RAGAdapter,
)
from projects.recruitment_agent.services.candidate_ranker import (
    CandidateRanker,
)


def print_list(title, items):
    print(f"\n{title}:")

    if items:
        for item in items:
            print(f"  - {item}")
    else:
        print("  None")


def main():
    print("\n========== CANDIDATE RANKING TEST ==========\n")

    # Step 1: Initialize components.
    registry = CandidateRegistry()
    rag = RAGAdapter(registry=registry)
    ranker = CandidateRanker(registry=registry)

    # Test recruiter context.
    # In production, this must come from the authenticated session.
    access_context = {
        "user_id": "recruiter_001",
        "role": "admin",
    }

    # Example job requirements.
    requirements = {
        "job_title": "Python Backend Developer",
        "role_keywords": [
            "Backend Developer",
            "Python Developer",
            "Software Engineer",
        ],

        "required_skills": [
            "Python",
            "FastAPI",
            "Django",
            "PostgreSQL",
        ],
        "minimum_experience_years": 3,
        "project_keywords": [
            "REST API",
            "microservices",
            "backend development",
        ],
        "required_education": [],
        "preferred_certifications": [],
    }

    # Step 2: Check recruiter authorization.
    authorized_ids = set(
        registry.get_authorized_candidate_ids(
            user_id=access_context["user_id"],
            user_role=access_context["role"],
        )
    )

    print("========== ACCESS SUMMARY ==========")
    print(f"Authorized candidates: {len(authorized_ids)}")

    if not authorized_ids:
        raise RuntimeError(
            "No candidates are authorized for this recruiter."
        )

    # Step 3: Retrieve ALL evidence for authorized candidates.
    # This is initial screening, not top-k semantic retrieval.
    print("\nRetrieving all authorized candidate resume chunks...")

    retrieval_result = rag.get_all_candidate_evidence(
        access_context=access_context,
    )

    if not retrieval_result["success"]:
        raise RuntimeError(
            f"Candidate retrieval failed: {retrieval_result['error']}"
        )

    evidence = retrieval_result["data"]

    retrieved_candidate_ids = {
        item["candidate_id"]
        for item in evidence
    }

    missing_ids = authorized_ids - retrieved_candidate_ids
    unauthorized_ids = retrieved_candidate_ids - authorized_ids

    print("\n========== RETRIEVAL SUMMARY ==========")
    print(f"Authorized candidates : {len(authorized_ids)}")
    print(f"Retrieved candidates  : {len(retrieved_candidate_ids)}")
    print(f"Retrieved chunks      : {len(evidence)}")
    print(f"Missing candidates    : {len(missing_ids)}")
    print(f"Unauthorized returned : {len(unauthorized_ids)}")

    if missing_ids:
        raise RuntimeError(
            f"Some authorized candidates have no retrieved evidence: "
            f"{sorted(missing_ids)}"
        )

    if unauthorized_ids:
        raise RuntimeError(
            f"Unauthorized candidates were retrieved: "
            f"{sorted(unauthorized_ids)}"
        )

    if not evidence:
        raise RuntimeError("No candidate evidence was retrieved.")

    print("\nSUCCESS: All authorized candidates have evidence.")

    # Step 4: Rank ALL retrieved candidates.
    print("\nRanking all authorized candidates...")

    ranking_result = ranker.rank_candidates(
        evidence=evidence,
        requirements=requirements,
        # None means do not truncate the candidate list.
        top_k=None,
    )

    if not ranking_result["success"]:
        raise RuntimeError(
            f"Ranking failed: {ranking_result['error']}"
        )

    ranked_candidates = ranking_result["data"]

    ranked_candidate_ids = {
        candidate["candidate_id"]
        for candidate in ranked_candidates
    }

    if ranked_candidate_ids != authorized_ids:
        missing_from_ranking = authorized_ids - ranked_candidate_ids
        unexpected_in_ranking = ranked_candidate_ids - authorized_ids

        raise AssertionError(
            "Ranking coverage mismatch. "
            f"Missing: {sorted(missing_from_ranking)}, "
            f"Unexpected: {sorted(unexpected_in_ranking)}"
        )

    # Step 5: Display results.
    print("\n========== RANKED CANDIDATES ==========\n")

    for candidate in ranked_candidates:
        print(f"Rank: {candidate['rank']}")
        print(f"Candidate ID: {candidate['candidate_id']}")
        print(f"Name: {candidate['candidate_name']}")

        print(
            f"Eligibility: "
            f"{candidate.get('eligibility', 'Not available')}"
        )

        print(
            "Meets required skills:",
            candidate.get("meets_required_skills")
        )

        print(f"Final Score: {candidate['final_score']} / 100")

        print("\nExperience:")
        print(
            "  Total experience:",
            candidate.get("total_experience_years"),
            "years"
        )
        print(
            "  Relevant experience:",
            candidate.get("relevant_experience_years"),
            "years"
        )

        experience = candidate["experience_analysis"]

        print("  Experience status:", experience["status"])

        print("\nCategory Scores:")

        for category, details in candidate["category_scores"].items():
            print(
                f"  {category}: {details['score']}%"
                f" | Active weight: {details['active_weight']}"
                f" | Contribution: "
                f"{details['weighted_contribution']}"
            )

        # Required skills.
        skill_analysis = candidate["skill_analysis"]["required"]

        print("\nRequired Skill Analysis:")
        print_list("Matched required skills", skill_analysis["matched"])
        print_list("Missing required skills", skill_analysis["missing"])

        # Project analysis.
        project_analysis = candidate["project_analysis"]

        print("\nProject Analysis:")
        print_list(
            "Saved candidate projects",
            project_analysis.get("profile_projects", [])
        )
        print_list(
            "Matched project keywords",
            project_analysis["matched"]
        )
        print_list(
            "Missing project keywords",
            project_analysis["missing"]
        )

        # Preferred skills.
        preferred_analysis = candidate["skill_analysis"]["preferred"]

        print("\nPreferred Skills:")
        print_list(
            "Matched preferred skills",
            preferred_analysis["matched"]
        )
        print_list(
            "Missing preferred skills",
            preferred_analysis["missing"]
        )

        # Strengths and gaps.
        print_list("Strengths", candidate["strengths"])
        print_list("Gaps", candidate["gaps"])

        print("\nEvidence chunks:", len(candidate["evidence"]))
        print("-" * 65)

    # Step 6: Summary.
    eligible = [
        candidate
        for candidate in ranked_candidates
        if candidate.get("eligibility") == "eligible"
    ]

    ineligible = [
        candidate
        for candidate in ranked_candidates
        if candidate.get("eligibility") != "eligible"
    ]

    print("\n========== RANKING SUMMARY ==========")
    print(f"Authorized candidates: {len(authorized_ids)}")
    print(f"Candidates ranked: {len(ranked_candidates)}")
    print(f"Eligible candidates: {len(eligible)}")
    print(f"Candidates missing required skills: {len(ineligible)}")

    print("\nTop 10 candidates:")

    for candidate in ranked_candidates[:10]:
        print(
            f"  {candidate['rank']}. "
            f"{candidate['candidate_name']} "
            f"({candidate['final_score']}/100) "
            f"- {candidate['eligibility']}"
        )

    print("\nTop eligible candidates:")

    if eligible:
        for candidate in eligible[:5]:
            print(
                f"  {candidate['rank']}. "
                f"{candidate['candidate_name']} "
                f"({candidate['final_score']}/100)"
            )
    else:
        print("  No candidates meet all required skills.")

    print("\n========== FINAL VALIDATION ==========")
    print("SUCCESS: All authorized candidates were ranked.")
    print("SUCCESS: No unauthorized candidates were ranked.")
    print("Candidate ranking integration test completed.")


if __name__ == "__main__":
    main()
