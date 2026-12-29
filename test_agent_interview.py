from projects.recruitment_agent.matching_agent import RecruitmentAgent

agent = RecruitmentAgent()

try:
    result = agent.generate_interview_questions(
        candidate_id="CAND-103D4CEDDE10",
        access_context={
            "user_id": "recruiter_001",
            "role": "admin",
        },
    )

    print("Success:", result["success"])
    print("Error:", result["error"])

    if result["data"]:
        print("Candidate:", result["data"]["candidate_name"])
        print("Question count:", result["data"]["question_count"])

        for index, question in enumerate(
            result["data"]["questions"], start=1
        ):
            print(f'{index}. [{question["category"]}] {question["question"]}')

finally:
    agent.close()
