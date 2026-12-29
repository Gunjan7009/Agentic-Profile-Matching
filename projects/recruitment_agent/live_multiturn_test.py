from projects.recruitment_agent.matching_agent import RecruitmentAgent

agent = RecruitmentAgent(
    checkpoint_path="projects/recruitment_agent/data/live_multiturn_test.db"
)

access_context = {
    "user_id": "recruiter_001",
    "role": "admin",
}

thread_id = "qa-multiturn-session-001"

job_description = """
We are hiring a QA Engineer with at least 3 years of experience.

Required skills:
- Manual Testing
- Selenium with Java
- REST API Testing
- Postman
- SQL
- Regression Testing

The candidate should have practical experience in software testing,
test case preparation, defect tracking, and API validation.
"""

try:
    result = agent.process_message(
        user_message=f"Screen candidates for this job:\n{job_description}",
        access_context=access_context,
        thread_id=thread_id,
        top_k=5,
    )

    print("\n========== SCREENING RESULT ==========")
    print("Success:", result.get("success"))
    print("Error:", result.get("error"))

    data = result.get("data") or {}
    print("Response keys:", list(data.keys()))

    for key in [
        "intent",
        "message",
        "current_step",
        "report_id",
    ]:
        if key in data:
            print(f"{key}:", data[key])

finally:
    agent.close()
