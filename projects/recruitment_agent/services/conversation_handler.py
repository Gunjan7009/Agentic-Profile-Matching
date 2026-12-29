
"""Interpret recruiter messages into structured recruitment actions."""

import json
from typing import Any

from openai import OpenAI

from projects.production_rag.src.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
)


ALLOWED_INTENTS = {
    "new_screening",
    "refine_requirements",
    "compare_candidates",
    "explain_ranking",
    "generate_interview_questions",
    "submit_feedback",
    "general_question",
}

REQUIREMENT_FIELDS = {
    "job_title",
    "role_keywords",
    "required_skills",
    "preferred_skills",
    "minimum_experience_years",
    "project_keywords",
    "required_education",
    "preferred_certifications",
}


class ConversationHandler:
    """Convert natural-language recruiter messages into structured actions."""

    def __init__(self, client=None, model=None):
        if client is None:
            if not OPENROUTER_API_KEY:
                raise ValueError(
                    "OPENROUTER_API_KEY is missing. "
                    "Check projects/production_rag/.env."
                )

            client = OpenAI(
                api_key=OPENROUTER_API_KEY,
                base_url=OPENROUTER_BASE_URL,
            )

        self.client = client
        self.model = model or OPENROUTER_MODEL

        if not self.model:
            raise ValueError("OPENROUTER_MODEL is not configured.")

    @staticmethod
    def _error(code: str, message: str) -> dict[str, Any]:
        return {
            "success": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
                "retryable": False,
            },
        }

    def interpret_message(
        self,
        user_message: str,
        current_requirements: dict[str, Any] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Interpret one recruiter message using existing conversation context."""

        if not isinstance(user_message, str) or not user_message.strip():
            return self._error(
                "INVALID_USER_MESSAGE",
                "Please provide a non-empty recruiter message.",
            )

        if current_requirements is not None and not isinstance(
            current_requirements, dict
        ):
            return self._error(
                "INVALID_REQUIREMENTS",
                "Current requirements must be a dictionary.",
            )

        history = conversation_history or []

        if not isinstance(history, list):
            return self._error(
                "INVALID_CONVERSATION_HISTORY",
                "Conversation history must be a list.",
            )

        # Keep only recent, well-formed messages to control prompt size.
        safe_history = []

        for message in history[-4:]:
            if (
                isinstance(message, dict)
                and message.get("role") in {"user", "assistant"}
                and isinstance(message.get("content"), str)
            ):
                safe_history.append({
                    "role": message["role"],
                    "content": message["content"][:600],
                })

        context = {
            "current_requirements": current_requirements or {},
            "conversation_history": safe_history,
            "latest_message": user_message,
        }

        prompt = f"""
Interpret the latest message from a technical recruiter.

Return one JSON object with exactly these fields:
{{
    "intent": "new_screening",
    "job_description": null,
    "requirement_changes": {{}},
    "candidate_ids": [],
    "candidate_name": null,
    "question": null,
    "reason": null,
    "feedback": null
}}

Allowed intent values:
- new_screening
- refine_requirements
- compare_candidates
- explain_ranking
- generate_interview_questions
- submit_feedback
- general_question

Rules:
1. Use the latest message and conversation history to understand context.
2. For a new screening, provide the job description in job_description.
3. For a refinement, return ONLY the fields explicitly being changed
   in requirement_changes.
4. Never repeat unchanged requirements in requirement_changes.
5. When changing a list field, return the COMPLETE updated list,
   preserving all existing values unless the recruiter explicitly
   asks to remove or replace them.
6. For example, if current required_skills are
   ["Python", "FastAPI"] and the recruiter says "Add Django",
   return ["Python", "FastAPI", "Django"].
7. If the recruiter explicitly says "replace the required skills
   with Django", return only ["Django"].
8. Valid requirement_changes keys are:
   job_title, role_keywords, required_skills, preferred_skills,
   minimum_experience_years, project_keywords, required_education,
   preferred_certifications.
9. For interview preparation, identify a candidate ID if available.
10. Questions about the job, its skills, responsibilities, priorities,
    checklists, or about candidates in general (for example "who has AWS
    experience") are general_question, not ambiguous. A request to build a
    checklist, summary, or priorities is also general_question. Use
    new_screening ONLY when the message itself contains a full job
    description, never to answer a question about the current one. Put the recruiter's
    question in the question field. Use explain_ranking only when a
    specific candidate is named. If the message is truly ambiguous, use
    general_question and explain the ambiguity in reason.
11. Do not make authorization decisions.
12. For recruiter feedback, use submit_feedback.
13. Put the recruiter's feedback in the feedback field.
14. If the recruiter explicitly requests changes to screening criteria,
    also return those changes in requirement_changes.
15. Do not convert general opinions or qualitative feedback into
    requirement changes.
16. Preserve the recruiter's feedback accurately. Do not invent details.
17. For feedback without requirement changes, return an empty
    requirement_changes object.
18. Return valid JSON only.

CONTEXT:
{json.dumps(context, ensure_ascii=False)}
"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You interpret recruiter instructions. "
                            "Return structured JSON and never invent facts."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
            )

            content = response.choices[0].message.content

            if not content:
                return self._error(
                    "EMPTY_LLM_RESPONSE",
                    "The model returned an empty response.",
                )

            parsed = json.loads(content)

            if not isinstance(parsed, dict):
                return self._error(
                    "INVALID_LLM_RESPONSE",
                    "The model did not return a JSON object.",
                )

            intent = parsed.get("intent")

            if intent not in ALLOWED_INTENTS:
                return self._error(
                    "INVALID_INTENT",
                    "The model returned an unsupported conversation intent.",
                )

            changes = parsed.get("requirement_changes", {})

            if not isinstance(changes, dict):
                return self._error(
                    "INVALID_REQUIREMENT_CHANGES",
                    "Requirement changes must be a dictionary.",
                )

            unknown_fields = set(changes) - REQUIREMENT_FIELDS

            if unknown_fields:
                return self._error(
                    "INVALID_REQUIREMENT_FIELDS",
                    "The model returned unsupported requirement fields.",
                )

            if (
                "minimum_experience_years" in changes
                and changes["minimum_experience_years"] is not None
            ):
                experience = changes["minimum_experience_years"]

                if (
                    isinstance(experience, bool)
                    or not isinstance(experience, (int, float))
                    or experience < 0
                ):
                    return self._error(
                        "INVALID_EXPERIENCE",
                        "Minimum experience must be a non-negative number.",
                    )

            list_fields = {
                "role_keywords",
                "required_skills",
                "preferred_skills",
                "project_keywords",
                "required_education",
                "preferred_certifications",
            }

            for field in list_fields.intersection(changes):
                if not isinstance(changes[field], list) or any(
                    not isinstance(item, str) or not item.strip()
                    for item in changes[field]
                ):
                    return self._error(
                        "INVALID_REQUIREMENT_VALUE",
                        f"{field} must contain a list of non-empty strings.",
                    )

            if (
                "job_title" in changes
                and changes["job_title"] is not None
                and not isinstance(changes["job_title"], str)
            ):
                return self._error(
                    "INVALID_REQUIREMENT_VALUE",
                    "job_title must be a string or null.",
                )

            candidate_ids = parsed.get("candidate_ids", [])

            if (
                not isinstance(candidate_ids, list)
                or any(
                    not isinstance(item, str) or not item.strip()
                    for item in candidate_ids
                )
            ):
                return self._error(
                    "INVALID_CANDIDATE_IDS",
                    "Candidate IDs must be a list of non-empty strings.",
                )

            feedback = parsed.get("feedback")

            if feedback is not None and not isinstance(feedback, str):
                return self._error(
                    "INVALID_FEEDBACK",
                    "Recruiter feedback must be a string or null.",
                )

            data = {
                "intent": intent,
                "job_description": parsed.get("job_description"),
                "requirement_changes": changes,
                "candidate_ids": candidate_ids,
                "candidate_name": parsed.get("candidate_name"),
                "question": parsed.get("question"),
                "reason": parsed.get("reason"),
                "feedback": feedback,
            }

            return {
                "success": True,
                "data": data,
                "error": None,
            }

        except json.JSONDecodeError:
            return self._error(
                "INVALID_JSON_RESPONSE",
                "The model returned invalid JSON.",
            )

        except Exception as exc:
            return self._error(
                "CONVERSATION_INTERPRETATION_FAILED",
                str(exc),
            )

    def answer_general_question(
        self,
        user_message: str,
        current_requirements: dict[str, Any] | None,
        ranked_candidates: list[dict[str, Any]] | None = None,
        candidate_evidence: list[dict[str, Any]] | None = None,
    ) -> str | None:
        """Answer a question using only the current requirements and ranking."""

        import re
        import time

        # Keyword search over the retrieved resume text, so questions about
        # skills outside the JD (for example "who knows SAP") can be answered.
        stopwords = {
            "who", "which", "what", "has", "have", "with", "skilled",
            "skills", "skill", "experience", "candidate", "candidates",
            "knows", "know", "the", "and", "for", "are", "any", "show",
            "list", "give", "tell", "about", "does", "did", "in", "is",
            "me", "of", "to", "a", "an", "on", "their", "there", "from",
        }
        tokens = {
            token
            for token in re.findall(r"[a-z0-9+#.]{2,}", user_message.casefold())
            if token not in stopwords
        }
        names = {
            item.get("candidate_id"): item.get("candidate_name")
            for item in (ranked_candidates or [])
        }
        resume_hits: dict[str, list[str]] = {}

        for chunk in candidate_evidence or []:
            text = chunk.get("content") or ""
            lowered = text.casefold()

            for token in tokens:
                position = lowered.find(token)

                if position == -1:
                    continue

                name = names.get(chunk.get("candidate_id")) or chunk.get(
                    "candidate_id"
                )
                snippet = text[max(0, position - 80): position + 120]
                snippets = resume_hits.setdefault(str(name), [])

                if len(snippets) < 3:
                    snippets.append(" ".join(snippet.split()))

                break

        candidates = []

        for candidate in (ranked_candidates or [])[:25]:
            skills = candidate.get("skill_analysis") or {}
            required = skills.get("required") or {}
            preferred = skills.get("preferred") or {}

            summary = {
                key: candidate.get(key)
                for key in (
                    "rank",
                    "candidate_name",
                    "final_score",
                    "eligibility",
                    "total_experience_years",
                    "relevant_experience_years",
                    "strengths",
                    "gaps",
                )
                if candidate.get(key) is not None
            }
            summary["required_skills_matched"] = required.get("matched", [])
            summary["required_skills_missing"] = required.get("missing", [])
            summary["preferred_skills_matched"] = preferred.get("matched", [])
            summary["preferred_skills_missing"] = preferred.get("missing", [])
            candidates.append(summary)

        context = {
            "screening_requirements": current_requirements or {},
            "ranked_candidates": candidates,
            "resume_keyword_matches": resume_hits,
        }

        started = time.perf_counter()

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a recruiting assistant. Answer the "
                            "recruiter's question using ONLY the screening "
                            "requirements and ranked candidates in CONTEXT. "
                            "Required skills are mandatory; preferred skills "
                            "are good-to-have. resume_keyword_matches lists "
                            "resume excerpts that mention words from the "
                            "question, by candidate; use it to say who has a "
                            "skill, and say if nobody does. You may also "
                            "draft checklists, summaries and generic "
                            "interview questions from the requirements. If "
                            "the answer is not in the context, say what is "
                            "missing. Be concise and use lists."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"CONTEXT:\n{json.dumps(context, ensure_ascii=False)}"
                            f"\n\nQUESTION:\n{user_message}"
                        ),
                    },
                ],
                temperature=0.2,
            )
            print(
                f"[timing] answer_general_question: "
                f"{time.perf_counter() - started:.1f}s",
                flush=True,
            )
            return (response.choices[0].message.content or "").strip() or None
        except Exception:
            return None

    @staticmethod
    def apply_requirement_changes(
        current_requirements: dict[str, Any],
        requirement_changes: dict[str, Any],
    ) -> dict[str, Any]:
        """Apply partial changes while preserving all unchanged fields."""

        if not isinstance(current_requirements, dict):
            raise ValueError("Current requirements must be a dictionary.")

        if not isinstance(requirement_changes, dict):
            raise ValueError("Requirement changes must be a dictionary.")

        unknown_fields = set(requirement_changes) - REQUIREMENT_FIELDS

        if unknown_fields:
            raise ValueError("Unsupported requirement fields were supplied.")

        updated = current_requirements.copy()
        updated.update(requirement_changes)

        return updated
