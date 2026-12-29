from projects.recruitment_agent.matching_agent import RecruitmentAgent

agent = RecruitmentAgent()

try:
    result = agent.compare_candidates(
        candidate_ids=[
            "CAND-103D4CEDDE10",
            "CAND-6645972838C1",
        ],
        access_context={
            "user_id": "recruiter_001",
            "role": "admin",
        },
    )

    print("Success:", result["success"])
    print("Error:", result["error"])

    if result["data"]:
        print("Candidate count:", result["data"]["candidate_count"])

        for candidate in result["data"]["candidates"]:
            print(
                candidate["candidate_name"],
                "| Experience:",
                candidate["experience"]["stated_years"],
                "| Ranking available:",
                candidate["ranking"]["available"],
            )

finally:
    agent.close()
