import json

from projects.recruitment_agent.matching_agent import RecruitmentAgent

agent = RecruitmentAgent(
    checkpoint_path="projects/recruitment_agent/data/live_multiturn_test.db"
)

try:
    result = agent.process_message(
        user_message="Why did Kavya Nair rank first but receive a do not proceed recommendation? Explain the reasons.",
        access_context={
            "user_id": "recruiter_001",
            "role": "admin",
        },
        thread_id="qa-multiturn-session-001",
        top_k=5,
    )

    print("\n========== RANKING EXPLANATION ==========")
    print(json.dumps(result, indent=2, default=str))

finally:
    agent.close()
