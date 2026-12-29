from projects.recruitment_agent.tools.interview_question_generator import (
    InterviewQuestionGenerator,
)

tool = InterviewQuestionGenerator()

result = tool.generate_interview_questions(
    candidate_id="CAND-103D4CEDDE10",
    access_context={
        "user_id": "unauthorized_user",
        "role": "guest",
    },
)

print("Success:", result["success"])
print("Error:", result["error"])
