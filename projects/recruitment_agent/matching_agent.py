
from pathlib import Path
from typing import Any

from projects.recruitment_agent.agent.graph import (
    build_recruitment_graph_with_sqlite,
)
from projects.recruitment_agent.agent.nodes import generate_report_node
from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry,
)
from projects.recruitment_agent.services.candidate_ranker import (
    CandidateRanker,
)
from projects.recruitment_agent.services.conversation_handler import (
    ConversationHandler,
)
from projects.recruitment_agent.tools.candidate_comparison import (
    CandidateComparisonTool,
)
from projects.recruitment_agent.tools.interview_question_generator import (
    InterviewQuestionGenerator,
)


class RecruitmentAgent:
    def __init__(self, checkpoint_path: str | None = None):
        project_root = Path(__file__).resolve().parent

        if checkpoint_path is None:
            checkpoint_path = str(
                project_root / "data" / "agent_state.db"
            )

        Path(checkpoint_path).parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.graph, self.connection_context = (
            build_recruitment_graph_with_sqlite(checkpoint_path)
        )

        self.registry = CandidateRegistry()
        self.ranker = CandidateRanker(registry=self.registry)

        self.comparison_tool = CandidateComparisonTool(
            registry=self.registry
        )

        self.interview_tool = InterviewQuestionGenerator(
            registry=self.registry
        )

        self.conversation_handler = ConversationHandler()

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

    def _get_session_state(self, thread_id: str) -> dict[str, Any]:
        config = {
            "configurable": {
                "thread_id": thread_id,
            }
        }

        snapshot = self.graph.get_state(config)

        return dict(snapshot.values) if snapshot.values else {}

    def _save_session_updates(
        self,
        thread_id: str,
        updates: dict[str, Any],
    ) -> None:
        config = {
            "configurable": {
                "thread_id": thread_id,
            }
        }

        self.graph.update_state(config, updates)

    @staticmethod
    def _resolve_candidate_ids(
        candidate_ids: list[str],
        candidate_names: list[str],
        ranked_candidates: list[dict[str, Any]],
        user_message: str = "",
    ) -> list[str]:
        """Resolve candidate IDs using the current screening results."""

        resolved_ids = []
        candidates = ranked_candidates or []

        # Resolve IDs supplied by the conversation handler.
        for candidate_id in candidate_ids or []:
            match = next(
                (
                    candidate
                    for candidate in candidates
                    if candidate.get("candidate_id") == candidate_id
                ),
                None,
            )

            if match and candidate_id not in resolved_ids:
                resolved_ids.append(candidate_id)

        # Collect names explicitly supplied by the conversation handler.
        names_to_resolve = list(candidate_names or [])

        # Also find exact candidate names mentioned in the user message.
        normalized_message = user_message.casefold()

        for candidate in candidates:
            candidate_name = candidate.get(
                "candidate_name", ""
            ).strip()

            if (
                candidate_name
                and candidate_name.casefold() in normalized_message
                and candidate_name not in names_to_resolve
            ):
                names_to_resolve.append(candidate_name)

        # Resolve candidate names against the current ranking.
        for name in names_to_resolve:
            if not isinstance(name, str):
                continue

            normalized_name = name.strip().casefold()

            if not normalized_name:
                continue

            match = next(
                (
                    candidate
                    for candidate in candidates
                    if candidate.get(
                        "candidate_name", ""
                    ).strip().casefold() == normalized_name
                ),
                None,
            )

            if match:
                candidate_id = match.get("candidate_id")

                if candidate_id and candidate_id not in resolved_ids:
                    resolved_ids.append(candidate_id)

        # Match a first or last name on its own, such as "Aarav".
        if not resolved_ids:
            import re

            message_words = set(re.findall(r"[a-z]+", normalized_message))

            for candidate in candidates:
                name_parts = [
                    part
                    for part in re.findall(
                        r"[a-z]+",
                        (candidate.get("candidate_name") or "").casefold(),
                    )
                    if len(part) >= 3
                ]

                if message_words.intersection(name_parts):
                    candidate_id = candidate.get("candidate_id")

                    if candidate_id and candidate_id not in resolved_ids:
                        resolved_ids.append(candidate_id)

        # Resolve rank references such as "top two" or "top 3 candidates".
        if not resolved_ids:
            import re

            words = {
                "two": 2, "three": 3, "four": 4, "five": 5,
                "2": 2, "3": 3, "4": 4, "5": 5,
            }
            top_match = re.search(
                r"\btop\s+(two|three|four|five|[2-5])\b",
                user_message.casefold(),
            )

            if top_match:
                count = words[top_match.group(1)]
                ordered = sorted(
                    candidates,
                    key=lambda item: item.get("rank") or 10**6,
                )

                for candidate in ordered[:count]:
                    candidate_id = candidate.get("candidate_id")

                    if candidate_id:
                        resolved_ids.append(candidate_id)

        return resolved_ids

    def screen_candidates(
        self,
        job_description: str,
        access_context: dict[str, Any],
        top_k: int = 10,
        thread_id: str = "recruitment-session-001",
        report_id: str | None = None,
    ) -> dict[str, Any]:

        # Retrieve existing conversation state before starting screening.
        existing_state = self._get_session_state(thread_id)

        initial_state = {
            "job_description": job_description,
            "access_context": access_context,
            "top_k": top_k,
            "report_id": report_id or existing_state.get("report_id"),
            "messages": existing_state.get("messages", []),
            "feedback_history": existing_state.get(
                "feedback_history", []
            ),
            "error": None,
        }

        config = {
            "configurable": {
                "thread_id": thread_id,
            }
        }

        return self.graph.invoke(initial_state, config=config)

    def compare_candidates(
        self,
        candidate_ids: list[str],
        access_context: dict[str, Any],
        screening_result: dict[str, Any] | None = None,
        requisition_id: str | None = None,
    ) -> dict[str, Any]:

        ranked_candidates = None

        if screening_result is not None:
            ranked_candidates = screening_result.get(
                "ranked_candidates", []
            )

        return self.comparison_tool.compare_candidates(
            candidate_ids=candidate_ids,
            access_context=access_context,
            ranked_candidates=ranked_candidates,
            requisition_id=requisition_id,
        )

    def generate_interview_questions(
        self,
        candidate_id: str,
        access_context: dict[str, Any],
        screening_result: dict[str, Any] | None = None,
        requisition_id: str | None = None,
        max_questions: int = 8,
    ) -> dict[str, Any]:

        ranked_candidate = None

        if screening_result is not None:
            ranked_candidates = screening_result.get(
                "ranked_candidates", []
            )

            ranked_candidate = next(
                (
                    candidate
                    for candidate in ranked_candidates
                    if candidate.get("candidate_id") == candidate_id
                ),
                None,
            )

        return self.interview_tool.generate_interview_questions(
            candidate_id=candidate_id,
            access_context=access_context,
            ranked_candidate=ranked_candidate,
            requisition_id=requisition_id,
            max_questions=max_questions,
        )

    def process_message(
        self,
        user_message: str,
        access_context: dict[str, Any],
        thread_id: str = "recruitment-session-001",
        top_k: int = 10,
        requisition_id: str | None = None,
    ) -> dict[str, Any]:
        """Interpret and execute a recruiter request in a conversation."""

        if not isinstance(access_context, dict):
            return self._error(
                "INVALID_ACCESS_CONTEXT",
                "Authenticated user context is required.",
            )

        if not access_context.get("user_id") or not access_context.get("role"):
            return self._error(
                "INVALID_ACCESS_CONTEXT",
                "Authenticated user_id and role are required.",
            )

        session = self._get_session_state(thread_id)

        

        # Do not allow a different identity to reuse another user's session.
        previous_access = session.get("access_context")

        if previous_access and previous_access != access_context:
            return self._error(
                "SESSION_ACCESS_MISMATCH",
                "This conversation belongs to a different authenticated user.",
            )

        history = session.get("messages", [])
        current_requirements = session.get("requirements", {})

        import time

        started = time.perf_counter()

        interpretation = self.conversation_handler.interpret_message(
            user_message=user_message,
            current_requirements=current_requirements,
            conversation_history=history,
        )

        print(
            f"[timing] interpret_message: "
            f"{time.perf_counter() - started:.1f}s",
            flush=True,
        )

        if not interpretation.get("success"):
            return interpretation

        action = interpretation["data"]
        intent = action["intent"]
        # Deterministic fallback for candidate ranking explanations.
        # This handles cases where the LLM classifies an explanation
        # request as a general question.
        if intent == "general_question":
            ranked_candidates = session.get("ranked_candidates", [])
            final_recommendations = session.get(
                "final_recommendations", []
            )

            candidate_records = ranked_candidates + final_recommendations
            normalized_message = user_message.casefold()

            explanation_keywords = (
                "why",
                "rank",
                "ranking",
                "score",
                "recommendation",
                "recommended",
                "reject",
                "rejected",
                "proceed",
                "strength",
                "gap",
                "eligible",
            )

            mentioned_candidate = next(
                (
                    candidate
                    for candidate in candidate_records
                    if candidate.get("candidate_name")
                    and candidate["candidate_name"].casefold()
                    in normalized_message
                ),
                None,
            )

            if (
                mentioned_candidate
                and any(
                    keyword in normalized_message
                    for keyword in explanation_keywords
                )
            ):
                intent = "explain_ranking"
                action["intent"] = intent
                action["candidate_name"] = mentioned_candidate[
                    "candidate_name"
                ]
        screening_result = None

        # A short message during an active screening is a question, not a
        # new job description. Re-screening would overwrite the requirements.
        if (
            intent == "new_screening"
            and current_requirements
            and len((action.get("job_description") or "").strip()) < 600
        ):
            intent = "general_question"
            action["intent"] = intent

        answer_prompt = user_message

        # Interview questions with no candidate named are role-level questions.
        if (
            intent == "generate_interview_questions"
            and current_requirements
            and not action.get("candidate_ids")
            and not action.get("candidate_name")
            and not self._resolve_candidate_ids(
                [], [], session.get("ranked_candidates", []), user_message
            )
        ):
            intent = "general_question"
            action["intent"] = intent
            answer_prompt = (
                "Draft interview questions for this role from the "
                "requirements. " + user_message
            )

        if intent == "new_screening":
            job_description = action.get("job_description")

            if not isinstance(job_description, str) or not job_description.strip():
                return self._error(
                    "MISSING_JOB_DESCRIPTION",
                    "A job description is required to start screening.",
                )

            screening_result = self.screen_candidates(
                job_description=job_description,
                access_context=access_context,
                top_k=top_k,
                thread_id=thread_id,
            )

            # Retrieve the latest graph checkpoint after screening.
            session = self._get_session_state(thread_id)

            if screening_result.get("error"):
                return {
                    "success": False,
                    "data": screening_result,
                    "error": screening_result["error"],
                }

            # Preserve the requirements from this initial screening.
            if session.get("requirements"):
                original_requirements = session["requirements"].copy()
                self._save_session_updates(
                    thread_id,
                    {
                        "original_requirements": original_requirements,
                    },
                )
                session["original_requirements"] = original_requirements

            response_text = (
                f"Screening completed. "
                f"{len(screening_result.get('ranked_candidates', []))} "
                "candidates were ranked."
            )

        elif intent == "refine_requirements":
            if not current_requirements:
                return self._error(
                    "NO_ACTIVE_SCREENING",
                    "Start a screening before refining its requirements.",
                )

            previous_requirements = current_requirements.copy()
            original_requirements = (
                session.get("original_requirements")
                or current_requirements.copy()
            )
            changes = action.get("requirement_changes", {})

            if not changes:
                return self._error(
                    "EMPTY_REQUIREMENT_CHANGES",
                    "No requirement changes were identified.",
                )

            updated_requirements = (
                self.conversation_handler.apply_requirement_changes(
                    current_requirements,
                    changes,
                )
            )

            evidence = session.get("candidate_evidence", [])

            if not evidence:
                return self._error(
                    "NO_CANDIDATE_EVIDENCE",
                    "No previous candidate evidence is available for reranking.",
                )

            ranking_result = self.ranker.rank_candidates(
                evidence=evidence,
                requirements=updated_requirements,
                top_k=top_k,
            )

            if not ranking_result.get("success"):
                return {
                    "success": False,
                    "data": None,
                    "error": ranking_result.get("error"),
                }

            ranked_candidates = ranking_result.get("data", [])

            shortlist = [
                candidate
                for candidate in ranked_candidates[:top_k]
                if candidate.get("eligibility") == "eligible"
            ]

            updated_state = {
                "original_requirements": original_requirements,
                "previous_requirements": previous_requirements,
                "requirements": updated_requirements,
                "requirement_changes": changes,
                "refinement_reason": user_message,
                "ranked_candidates": ranked_candidates,
                "shortlist": shortlist,
                "top_k": top_k,
                "current_step": "requirements_refined_and_reranked",
                "error": None,
                "access_context": access_context,
            }

            report_update = generate_report_node({
                **session,
                **updated_state,
                "feedback": session.get("feedback"),
                "feedback_history": session.get("feedback_history", []),
                "report_id": session.get("report_id"),
            })

            updated_state.update(report_update)

            screening_result = {
                **session,
                **updated_state,
            }

            response_text = (
                f"Requirements updated and {len(ranked_candidates)} "
                "candidates reranked using the existing resume evidence."
            )

            self._save_session_updates(thread_id, updated_state)

        elif intent == "submit_feedback":
            if not session.get("ranked_candidates"):
                return self._error(
                    "NO_ACTIVE_SCREENING",
                    "Start a screening before submitting recruiter feedback.",
                )

            feedback = action.get("feedback")

            if not isinstance(feedback, str) or not feedback.strip():
                return self._error(
                    "MISSING_FEEDBACK",
                    "Please provide recruiter feedback to record.",
                )

            feedback = feedback.strip()

            feedback_history = list(
                session.get("feedback_history", [])
            )
            feedback_history.append(feedback)

            changes = action.get("requirement_changes", {})

            if changes and not current_requirements:
                return self._error(
                    "NO_ACTIVE_SCREENING",
                    "There are no active requirements to update.",
                )

            updated_state = {
                "feedback": feedback,
                "feedback_history": feedback_history,
                "feedback_status": "recorded",
                "access_context": access_context,
                "current_step": "recruiter_feedback_recorded",
                "error": None,
            }

            if changes:
                # Explicit requirement changes trigger a fresh ranking.
                previous_requirements = current_requirements.copy()

                original_requirements = (
                        session.get("original_requirements")
                        or current_requirements.copy()
                    )

                updated_requirements = (
                    self.conversation_handler.apply_requirement_changes(
                        current_requirements,
                        changes,
                    )
                )

                evidence = session.get("candidate_evidence", [])

                if not evidence:
                    return self._error(
                        "NO_CANDIDATE_EVIDENCE",
                        "No previous candidate evidence is available for reranking.",
                    )

                ranking_result = self.ranker.rank_candidates(
                    evidence=evidence,
                    requirements=updated_requirements,
                    top_k=top_k,
                )

                if not ranking_result.get("success"):
                    return {
                        "success": False,
                        "data": None,
                        "error": ranking_result.get("error"),
                    }

                ranked_candidates = ranking_result.get("data", [])

                shortlist = [
                    candidate
                    for candidate in ranked_candidates[:top_k]
                    if candidate.get("eligibility") == "eligible"
                ]

                updated_state.update({
                    "original_requirements": original_requirements,
                    "previous_requirements": previous_requirements,
                    "requirements": updated_requirements,
                    "requirement_changes": changes,
                    "refinement_reason": user_message,
                    "ranked_candidates": ranked_candidates,
                    "shortlist": shortlist,
                    "top_k": top_k,
                    "current_step": "feedback_applied_and_reranked",
                    "feedback_status": "recorded_and_requirements_updated",
                })

                response_text = (
                    "Recruiter feedback recorded. Screening requirements "
                    f"were updated and {len(ranked_candidates)} candidates "
                    "were reranked using the existing resume evidence."
                )

            else:
                # Qualitative feedback is recorded without changing rankings.
                ranked_candidates = session.get("ranked_candidates", [])

                response_text = (
                    "Recruiter feedback recorded successfully. "
                    "Candidate rankings have not been changed."
                )

            # Include the feedback history in the report.
            report_feedback = "\n".join(
                f"{index}. {item}"
                for index, item in enumerate(feedback_history, start=1)
            )

            report_state = {
                **session,
                **updated_state,
                "feedback": report_feedback,
                "feedback_history": feedback_history,
                "report_id": session.get("report_id"),
            }

            report_update = generate_report_node(report_state)

            if report_update.get("error"):
                return {
                    "success": False,
                    "data": report_update,
                    "error": report_update["error"],
                }

            updated_state.update(report_update)

            screening_result = {
                **session,
                **updated_state,
            }

            # Preserve the actual latest feedback in session state.
            updated_state["feedback"] = feedback
            updated_state["feedback_history"] = feedback_history
            updated_state["feedback_status"] = (
                "recorded_and_requirements_updated"
                if changes
                else "recorded"
            )

            self._save_session_updates(thread_id, updated_state)

            action["feedback"] = feedback
            action["requirement_changes"] = changes
            action["feedback_history"] = feedback_history

        elif intent == "compare_candidates":
            screening_result = session

            ranked_candidates = session.get("ranked_candidates", [])

            if not ranked_candidates:
                return self._error(
                    "NO_RANKING_AVAILABLE",
                    "Run candidate screening before comparing candidates.",
                )

            # Resolve candidate IDs from the current screening.
            candidate_ids = self._resolve_candidate_ids(
                candidate_ids=action.get("candidate_ids", []),
                candidate_names=action.get("candidate_names", []),
                ranked_candidates=ranked_candidates,
                user_message=user_message,
            )

            if len(candidate_ids) < 2:
                return self._error(
                    "CANDIDATE_RESOLUTION_FAILED",
                    "I could not identify at least two candidates from "
                    "the current screening. Please mention their exact names.",
                )

            comparison = self.compare_candidates(
                candidate_ids=candidate_ids,
                access_context=access_context,
                screening_result=screening_result,
                requisition_id=requisition_id,
            )

            if not comparison.get("success"):
                return comparison

            response_text = (
                f"Compared {comparison['data']['candidate_count']} candidates."
            )

            action["candidate_ids"] = candidate_ids
            action["result"] = comparison["data"]

        elif intent == "generate_interview_questions":
            candidate_ids = action.get("candidate_ids", [])

            ranked_candidates = session.get("ranked_candidates", [])

            # Resolve a candidate name when the model does not return an ID.
            resolved_ids = self._resolve_candidate_ids(
                candidate_ids=candidate_ids,
                candidate_names=[
                    action.get("candidate_name")
                ] if action.get("candidate_name") else [],
                ranked_candidates=ranked_candidates,
                user_message=user_message,
            )

            if len(resolved_ids) > 1:
                matched_names = [
                    candidate.get("candidate_name")
                    for candidate in ranked_candidates
                    if candidate.get("candidate_id") in resolved_ids
                ]
                return self._error(
                    "AMBIGUOUS_CANDIDATE",
                    "More than one candidate matches: "
                    f"{', '.join(matched_names)}. Please use the full name.",
                )

            candidate_id = resolved_ids[0] if resolved_ids else None

            if not candidate_id:
                return self._error(
                    "MISSING_CANDIDATE_ID",
                    "I could not identify that candidate in the current "
                    "screening. Please check the name against the ranking.",
                )

            interview =self.generate_interview_questions(
                candidate_id=candidate_id,
                access_context=access_context,
                screening_result=session,
                requisition_id=requisition_id,
            )

            if not interview.get("success"):
                return interview

            response_text = (
                f"Generated {interview['data']['question_count']} "
                "interview questions."
            )

            action["candidate_id"] = candidate_id
            action["result"] = interview["data"]

        elif intent == "explain_ranking":
            ranked_candidates = session.get("ranked_candidates", [])
            final_recommendations = session.get(
                "final_recommendations", []
            )

            if not ranked_candidates:
                return self._error(
                    "NO_RANKING_AVAILABLE",
                    "Run candidate screening before requesting a ranking explanation.",
                )

            candidate_name = action.get("candidate_name")
            candidate_ids = action.get("candidate_ids", [])

            # Resolve the candidate using the current screening results.
            resolved_ids = self._resolve_candidate_ids(
                candidate_ids=candidate_ids,
                candidate_names=(
                    [candidate_name] if candidate_name else []
                ),
                ranked_candidates=ranked_candidates,
                user_message=user_message,
            )

            candidate_id = resolved_ids[0] if resolved_ids else None

            if not candidate_id:
                return self._error(
                    "CANDIDATE_NOT_IN_RANKING",
                    "I could not identify the candidate. Please mention "
                    "their exact name from the current screening.",
                )

            selected = next(
                (
                    candidate
                    for candidate in ranked_candidates
                    if candidate.get("candidate_id") == candidate_id
                ),
                None,
            )

            final_candidate = next(
                (
                    candidate
                    for candidate in final_recommendations
                    if candidate.get("candidate_id") == candidate_id
                ),
                {},
            )

            if not selected:
                return self._error(
                    "CANDIDATE_NOT_IN_RANKING",
                    "The requested candidate was not found in the ranking.",
                )

            # Use final evaluation details where available.
            strengths = final_candidate.get(
                "strengths",
                selected.get("strengths", []),
            )

            gaps = final_candidate.get(
                "gaps",
                selected.get("gaps", []),
            )

            reasons = final_candidate.get("reasons", [])

            recommendation = final_candidate.get(
                "recommendation",
                "not_available",
            )

            initial_score = selected.get("final_score")
            final_score = final_candidate.get(
                "final_score",
                initial_score,
            )

            response_text = (
                f"{selected.get('candidate_name')} ranked "
                f"{selected.get('rank')} in the initial ranking "
                f"with a score of {initial_score}. "
                f"The final evaluation score is {final_score}. "
                f"Final recommendation: {recommendation}. "
                f"Strengths: {', '.join(strengths) or 'None recorded'}. "
                f"Gaps: {', '.join(gaps) or 'None recorded'}. "
                f"Final decision reasons: "
                f"{'; '.join(reasons) or 'None recorded'}."
            )

            action["candidate_id"] = candidate_id

            action["result"] = {
                "candidate_id": candidate_id,
                "candidate_name": selected.get("candidate_name"),
                "rank": selected.get("rank"),
                "initial_ranking_score": initial_score,
                "final_score": final_score,
                "initial_eligibility": selected.get("eligibility"),
                "recommendation": recommendation,
                "experience_status": final_candidate.get(
                    "experience_status"
                ),
                "strengths": strengths,
                "gaps": gaps,
                "reasons": reasons,
            }
        else:
            answer = None

            if current_requirements:
                answer = self.conversation_handler.answer_general_question(
                    user_message=answer_prompt,
                    current_requirements=current_requirements,
                    ranked_candidates=session.get("ranked_candidates", []),
                    candidate_evidence=session.get("candidate_evidence", []),
                )

            response_text = answer or action.get("reason") or (
                "I can help with candidate screening, requirement refinement, "
                "candidate comparison, ranking explanations, interview "
                "preparation, and recruiter feedback."
            )

        # Save the conversation history for the next turn.
        updated_history = list(history)

        updated_history.extend([
            {
                "role": "user",
                "content": user_message,
            },
            {
                "role": "assistant",
                "content": response_text,
            },
        ])

        self._save_session_updates(
            thread_id,
            {
                "messages": updated_history,
                "access_context": access_context,
            },
        )

        return {
            "success": True,
            "data": {
                "intent": intent,
                "response": response_text,
                "action": action,
                "screening_result": screening_result,
            },
            "error": None,
        }

    def close(self):
        self.connection_context.__exit__(None, None, None)


if __name__ == "__main__":
    print("RecruitmentAgent module is ready.")
