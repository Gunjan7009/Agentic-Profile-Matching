from projects.recruitment_agent.services.candidate_registry import CandidateRegistry
from projects.recruitment_agent.matching_agent import RecruitmentAgent
from projects.recruitment_agent.services.candidate_ranker import CandidateRanker


JOB_DESCRIPTION = """
We are looking for a Python Backend Developer.

Requirements:
- Minimum 3 years of relevant experience.
- Strong Python programming skills.
- Experience with FastAPI or Django.
- Knowledge of PostgreSQL.
- Experience building REST APIs and microservices.
- Docker and AWS are preferred.
- Bachelor's degree in Computer Science or a related field.
"""


def main():
    agent = RecruitmentAgent()

    try:
        result = agent.screen_candidates(
            job_description=JOB_DESCRIPTION,
            access_context={
                "user_id": "recruiter_001",
                "role": "admin",
            },
            top_k=10,
            thread_id="first-screening-test",
        )

        print("\n========== SCREENING RESULT ==========")
        print("Current step:", result.get("current_step"))

        if result.get("error"):
            print("\nWORKFLOW ERROR:")
            print(result["error"])
            return

        requirements = result.get("requirements", {})

        print("\nExtracted job title:", requirements.get("job_title"))
        print("ROLE KEYWORDS:", requirements.get("role_keywords"))
        print("REQUIRED SKILLS:", requirements.get("required_skills"))

        print("\n========== AARAV RANKING DEBUG ==========")

        aarav_found = False

        for candidate in result.get("ranked_candidates", []):
            if candidate.get("candidate_name", "").lower() == "aarav mehta":
                aarav_found = True

                print("Candidate ID:", candidate.get("candidate_id"))
                print("Relevant experience:", candidate.get("relevant_experience_years"))
                print("Total experience:", candidate.get("total_experience_years"))
                print("Experience analysis:", candidate.get("experience_analysis"))
                print("Skill analysis:", candidate.get("skill_analysis"))
                print("Project analysis:", candidate.get("project_analysis"))
                print("Qualification analysis:", candidate.get("qualification_analysis"))
                print("Evidence count:", len(candidate.get("evidence", [])))
                break

        if not aarav_found:
            print("Aarav Mehta was not found in the top-ranked candidates.")


        print("\n========== AARAV EMPLOYMENT HISTORY ==========")

        registry = CandidateRegistry()

        aarav = registry.get_candidate("CAND-E2D1AED976B0")

        if aarav:
            print("Candidate name:", aarav.get("name"))
            print("Employment history:")

            for job in aarav.get("employment_history", []):
                print(job)
        else:
            print("Aarav's registry record was not found.")


        print("\n========== AARAV EXPERIENCE PROFILE ==========")

        print("Registry total experience:",
            aarav.get("total_experience_years"))

        print("Employment records:")

        for job in aarav.get("employment_history", []):
            print(
                job.get("job_title"),
                job.get("start_date"),
                job.get("end_date"),
            )

        print(
            "Calculated months from all employment records:",
            CandidateRanker._calculate_employment_months(
                aarav.get("employment_history", [])
            )
        )

        print("\n========== OVERALL RESULTS ==========")

        print(
            "Resume evidence chunks:",
            len(result.get("candidate_evidence", [])),
        )

        print(
            "Candidates ranked:",
            len(result.get("ranked_candidates", [])),
        )

        print(
            "Candidates shortlisted:",
            len(result.get("shortlist", [])),
        )

        print("\nSHORTLIST:")

        for candidate in result.get("shortlist", []):
            print(
                candidate.get("rank"),
                candidate.get("candidate_name"),
                candidate.get("final_score"),
                candidate.get("eligibility"),
            )

        print("\nREPORT ID:", result.get("report_id"))

        print("\n========== GENERATED REPORT ==========")
        print(result.get("report", "No report content returned"))

        print("\nREPORT SAVE RESULT:", result.get("saved_report"))

        print("\n========== TEST COMPLETED ==========")

    finally:
        agent.close()


if __name__ == "__main__":
    main()
