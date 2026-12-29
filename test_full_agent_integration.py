from projects.recruitment_agent.matching_agent import RecruitmentAgent

agent = RecruitmentAgent()

access_context = {
    "user_id": "recruiter_001",
    "role": "admin",
}

job_description = """
We are hiring a Python Backend Developer with a minimum of 3 years
of experience.

Required skills:
- Python
- FastAPI or Django
- PostgreSQL
- REST APIs and microservices

Preferred skills:
- Docker
- AWS

Education:
- Bachelor's degree in Computer Science or a related field.
"""

try:
    # STEP 1: Screen candidates
    print("\n========== STEP 1: SCREENING ==========")

    screening_result = agent.screen_candidates(
        job_description=job_description,
        access_context=access_context,
        top_k=10,
        thread_id="integration-tools-test-20261226",
        report_id="integration_tools_test",
    )

    print("Current step:", screening_result.get("current_step"))
    print("Error:", screening_result.get("error"))

    ranked = screening_result.get("ranked_candidates", [])

    print("Candidates ranked:", len(ranked))

    for candidate in ranked[:3]:
        print(
            candidate.get("rank"),
            candidate.get("candidate_name"),
            "| Score:",
            candidate.get("final_score"),
            "| Eligibility:",
            candidate.get("eligibility"),
        )

    if len(ranked) < 2:
        print("Not enough ranked candidates for comparison.")
    else:
        # STEP 2: Compare the top two ranked candidates
        print("\n========== STEP 2: COMPARISON ==========")

        selected_ids = [
            ranked[0]["candidate_id"],
            ranked[1]["candidate_id"],
        ]

        comparison = agent.compare_candidates(
            candidate_ids=selected_ids,
            access_context=access_context,
            screening_result=screening_result,
        )

        print("Comparison success:", comparison["success"])
        print("Comparison error:", comparison["error"])

        if comparison["data"]:
            print(
                "Ranking data available:",
                comparison["data"]["ranking_data_available"],
            )

            for candidate in comparison["data"]["candidates"]:
                print(
                    candidate["candidate_name"],
                    "| Rank:",
                    candidate["ranking"]["rank"],
                    "| Score:",
                    candidate["ranking"]["final_score"],
                    "| Eligibility:",
                    candidate["ranking"]["eligibility"],
                )

        # STEP 3: Generate questions for the top-ranked candidate
        print("\n========== STEP 3: INTERVIEW QUESTIONS ==========")

        top_candidate = ranked[0]

        interview = agent.generate_interview_questions(
            candidate_id=top_candidate["candidate_id"],
            access_context=access_context,
            screening_result=screening_result,
        )

        print("Interview success:", interview["success"])
        print("Interview error:", interview["error"])

        if interview["data"]:
            print("Candidate:", interview["data"]["candidate_name"])
            print("Question count:", interview["data"]["question_count"])
            print("Ranking data available:", interview["data"]["ranking_data_available"])
            print("Gaps to probe:", interview["data"]["gaps_to_probe"])

            for index, question in enumerate(
                interview["data"]["questions"], start=1
            ):
                print(f'{index}. [{question["category"]}] {question["question"]}')

finally:
    agent.close()
