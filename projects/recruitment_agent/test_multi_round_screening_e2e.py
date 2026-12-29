
from projects.recruitment_agent.matching_agent import RecruitmentAgent


def main():
    print("\n========== MULTI-ROUND SCREENING E2E ==========\n")

    access_context = {
        "user_id": "recruiter_001",
        "role": "admin",
    }

    job_description = """
    Job Title: Python Backend Developer

    We are looking for a Python Backend Developer with at least
    3 years of software development experience.

    Required Skills:
    - Python
    - FastAPI
    - Django
    - PostgreSQL

    Preferred Experience:
    - Building REST APIs
    - Microservices
    - Backend application development

    Responsibilities:
    - Design and develop backend services.
    - Build and maintain REST APIs.
    - Work with relational databases.
    - Write maintainable and testable code.
    """

    agent = RecruitmentAgent()

    try:
        result = agent.screen_candidates(
            job_description=job_description,
            access_context=access_context,
            top_k=10,
            thread_id="multi-round-e2e-test",
            report_id="multi-round-e2e-report",
        )

        if result.get("error"):
            raise RuntimeError(
                f"Screening failed: {result['error']}"
            )

        print("\n========== ROUND 1 ==========")

        ranked = result.get("ranked_candidates", [])

        print("Candidates ranked:", len(ranked))

        for candidate in ranked:
            print(
                f"{candidate.get('rank')}. "
                f"{candidate.get('candidate_name')} | "
                f"Score: {candidate.get('final_score')} | "
                f"Eligibility: {candidate.get('eligibility')}"
            )

        print("\n========== ROUND 2 ==========")

        round2_ids = result.get("round2_candidate_ids", [])
        round2_evidence = result.get("round2_evidence", [])

        print("Candidates selected:", len(round2_ids))
        print("Targeted evidence chunks:", len(round2_evidence))

        for candidate_id in round2_ids:
            count = sum(
                1 for item in round2_evidence
                if item.get("candidate_id") == candidate_id
            )
            print(f"{candidate_id}: {count} targeted chunks")

        print("\n========== DEEP EVALUATION ==========")

        evaluations = result.get("deep_evaluations", [])

        print("Candidates deeply evaluated:", len(evaluations))

        for candidate in evaluations:
            print(
                f"{candidate.get('candidate_name')} | "
                f"Score: {candidate.get('final_score')} | "
                f"Eligibility: {candidate.get('eligibility')}"
            )

        print("\n========== FINAL RECOMMENDATIONS ==========")

        recommendations = result.get("final_recommendations", [])

        for candidate in recommendations:
            print(
                f"{candidate.get('candidate_name')} | "
                f"Recommendation: {candidate.get('recommendation')}"
            )
            for reason in candidate.get("reasons", []):
                print(f"  - {reason}")

        print("\n========== RECOMMENDATION SUMMARY ==========")
        print(result.get("recommendation_summary", {}))

        print("\n========== REPORT ==========")

        report = result.get("report", {})

        if isinstance(report, dict):
            print("Report details:", report)
        else:
            print("Report:", report)

        print("\n========== FINAL VALIDATION ==========")

        print("Current step:", result.get("current_step"))
        print("Error:", result.get("error"))

        print("\nEnd-to-end screening execution completed.")

    finally:
        agent.close()


if __name__ == "__main__":
    main()
