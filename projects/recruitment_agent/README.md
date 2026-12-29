# AI-Powered Recruitment Agent

## Project Overview

The AI-Powered Recruitment Agent is a conversational AI system designed to assist recruiters with candidate screening and evaluation.

It uses LangGraph to orchestrate a multi-stage recruitment workflow. The agent processes job descriptions, extracts hiring requirements, searches candidate resumes, ranks candidates, performs deeper evaluations, and generates a final screening report.

## Key Features

- Job description requirement extraction.
- Candidate resume search using the RAG system.
- Candidate ranking based on job requirements.
- Targeted retrieval for additional candidate evidence.
- Deep candidate evaluation.
- Final candidate recommendations.
- Automated screening report generation.
- Conversational recruiter interface.
- Candidate comparison and ranking explanations.
- Interview question generation.
- Recruiter feedback handling.

## Agent Architecture and Workflow

The recruitment agent uses LangGraph to orchestrate the candidate screening process through a sequence of connected nodes.

### LangGraph State Machine

```mermaid
flowchart TD
    A([START]) --> B[Extract Requirements]
    B --> C[Search Candidates]
    C --> D[Rank Candidates]
    D --> E[Round 2 Targeted Retrieval]
    E --> F[Deep Candidate Evaluation]
    F --> G[Final Recommendations]
    G --> H[Generate Screening Report]
    H --> I([END])

    B -. Error .-> X([END - Error])
    C -. Error .-> X
    D -. Error .-> X
    E -. Error .-> X
    F -. Error .-> X
    G -. Error .-> X

    subgraph "Conversational Recruiter Interface"
        J[Recruiter Chat]
        J --> K[Compare Candidates]
        J --> L[Explain Ranking]
        J --> M[Refine Requirements]
        J --> N[Generate Interview Questions]
        J --> O[Submit Recruiter Feedback]
    end
```

### Workflow Description

1. **Extract Requirements:** Understands the job description and identifies required and preferred skills.
2. **Search Candidates:** Retrieves relevant candidate information from the resume database.
3. **Rank Candidates:** Ranks candidates according to the extracted job requirements.
4. **Round 2 Targeted Retrieval:** Retrieves additional evidence for shortlisted candidates.
5. **Deep Candidate Evaluation:** Performs a more detailed evaluation using retrieved resume evidence.
6. **Final Recommendations:** Produces candidate recommendations based on the evaluation.
7. **Generate Screening Report:** Creates the final screening report.

The recruiter chat interface provides additional conversational capabilities, including candidate comparison, ranking explanations, requirement refinement, interview question generation, and feedback submission. These are conversational features, not separate nodes in the LangGraph screening workflow.

## Conversation Test Scenarios

The conversational recruiter interface supports multiple interactions to help recruiters screen and evaluate candidates.

The following scenarios describe the key conversation flows supported by the application.

### Scenario 1: Start a New Candidate Screening

**Recruiter input:**

"Screen candidates for a Python Backend Developer role. Candidates should have at least 2 years of experience, FastAPI or Django, and PostgreSQL or MySQL."

**Expected behavior:**
- Understand the job description and extract requirements.
- Search the available candidate resumes.
- Rank candidates against the requirements.
- Perform targeted retrieval and deeper evaluation.
- Generate a screening report with candidate recommendations.

### Scenario 2: Refine Job Requirements

**Recruiter input:**

"Update the minimum experience requirement to 3 years and make Docker a mandatory skill."

**Expected behavior:**
- Identify the requested changes.
- Refine the existing job requirements.
- Use the updated criteria for candidate evaluation or screening.

### Scenario 3: Compare Candidates

**Recruiter input:**

"Compare Aarav Mehta and Ishita Verma for the Python Backend Developer position."

**Expected behavior:**
- Retrieve relevant information for both candidates.
- Compare their skills and experience against the job requirements.
- Present their strengths, gaps, and differences in a structured response.

### Scenario 4: Explain Candidate Ranking

**Recruiter input:**

"Why was Aarav Mehta ranked higher than Ishita Verma?"

**Expected behavior:**
- Explain the ranking using available resume evidence.
- Highlight relevant skills and experience.
- Identify strengths and missing or unverified requirements.

### Scenario 5: Generate Interview Questions

**Recruiter input:**

"Generate interview questions for Aarav Mehta for the Python Backend Developer role."

**Expected behavior:**
- Identify the candidate and target role.
- Generate relevant technical and role-specific interview questions.
- Focus on skills and experience relevant to the position.

### Scenario 6: Submit Recruiter Feedback

**Recruiter input:**

"Keep Aarav Mehta on hold until we verify his FastAPI experience."

**Expected behavior:**
- Understand and capture the recruiter's feedback.
- Associate the feedback with the relevant candidate.
- Make the feedback available through the application's feedback-handling functionality.

### Testing Note

These scenarios describe the intended conversation flows supported by the application. Actual execution results should be recorded separately after testing each scenario through the recruiter interface.