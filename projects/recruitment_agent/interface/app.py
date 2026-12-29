
import sys
from pathlib import Path
import uuid

import pandas as pd
import streamlit as st


# --------------------------------------------------
# PYTHON IMPORT PATH
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

from projects.recruitment_agent.matching_agent import RecruitmentAgent


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="AI Recruitment Agent",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 AI Recruitment Agent")
st.caption("Intelligent Resume Screening & Candidate Evaluation")


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "thread_id" not in st.session_state:
    st.session_state.thread_id = f"recruiter-{uuid.uuid4().hex[:10]}"

if "screening_result" not in st.session_state:
    st.session_state.screening_result = None

if "agent" not in st.session_state:
    st.session_state.agent = RecruitmentAgent()

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []


# Demo access context.
# Replace with authenticated recruiter identity in production.
access_context = {
    "user_id": "recruiter_001",
    "role": "admin",
}


# --------------------------------------------------
# HELPER: DISPLAY CANDIDATE COMPARISON
# --------------------------------------------------

def render_candidate_comparison(comparison):

    candidates = comparison.get("candidates", [])

    if not candidates:
        st.warning(
            "The backend did not return detailed candidate comparison records."
        )
        return

    st.divider()
    st.subheader("Candidate Comparison")

    st.caption(
        "Comparison based on existing ranking results and registry profiles."
    )

    columns = st.columns(min(len(candidates), 3))

    for index, candidate in enumerate(candidates):

        column = columns[index % len(columns)]

        ranking = candidate.get("ranking") or {}
        experience = candidate.get("experience") or {}
        skills = candidate.get("skills") or {}
        required_skills = skills.get("required") or {}

        candidate_name = candidate.get(
            "candidate_name",
            "Unknown Candidate",
        )

        score = ranking.get("final_score")
        rank = ranking.get("rank", "-")

        with column:

            st.markdown(f"### {candidate_name}")

            st.caption(
                candidate.get(
                    "source_file",
                    "Resume unavailable",
                )
            )

            st.metric(
                "Ranking Score",
                f"{float(score):.2f}" if score is not None else "N/A",
                f"Rank {rank}",
            )

            st.write("**Eligibility**")
            st.write(
                ranking.get("eligibility", "Not available")
            )

            st.divider()

            # EXPERIENCE
            st.write("**Experience**")

            stated_years = experience.get("stated_years")
            calculated_years = experience.get("calculated_years")
            relevant_years = experience.get("relevant_years")

            st.write(
                f"- Stated experience: "
                f"{stated_years if stated_years is not None else 'Not available'}"
                + (" years" if stated_years is not None else "")
            )

            st.write(
                f"- Calculated total experience: "
                f"{calculated_years if calculated_years is not None else 'Not available'}"
                + (" years" if calculated_years is not None else "")
            )

            st.write(
                f"- Relevant experience: "
                f"{relevant_years if relevant_years is not None else 'Not verified'}"
                + (" years" if relevant_years is not None else "")
            )

            experience_analysis = experience.get("analysis") or {}

            if experience_analysis.get("status"):
                st.caption(
                    f"Experience assessment: "
                    f"{experience_analysis.get('status')}"
                )

            st.divider()

            # REQUIRED SKILLS
            st.write("**Required Skills**")

            skill_score = required_skills.get("score", 0)

            st.progress(
                max(
                    0.0,
                    min(1.0, float(skill_score or 0) / 100),
                )
            )

            matched_skills = required_skills.get("matched", [])
            missing_skills = required_skills.get("missing", [])

            total_required = required_skills.get(
                "total_required",
                len(matched_skills) + len(missing_skills),
            )

            st.caption(
                f"{len(matched_skills)} of {total_required} "
                f"required skills matched"
            )

            st.write("**Matched Skills**")

            if matched_skills:
                for skill in matched_skills:
                    st.write(f"- {skill}")
            else:
                st.write("No matched skills.")

            st.write("**Missing Skills**")

            if missing_skills:
                for skill in missing_skills:
                    st.write(f"- {skill}")
            else:
                st.write("No missing required skills.")

            st.divider()

            # STRENGTHS
            st.write("**Strengths**")

            strengths = candidate.get("strengths", [])

            if strengths:
                for strength in strengths:
                    st.write(f"- {strength}")
            else:
                st.write("No strengths available.")

            # GAPS
            st.write("**Gaps**")

            gaps = candidate.get("gaps", [])

            if gaps:
                for gap in gaps:
                    st.write(f"- {gap}")
            else:
                st.write("No gaps reported.")

    # --------------------------------------------------
    # COMPARISON SUMMARY
    # --------------------------------------------------

    st.divider()
    st.subheader("Comparison Summary")

    highest_candidate_id = comparison.get(
        "highest_scoring_candidate_id"
    )

    highest_candidate = next(
        (
            candidate
            for candidate in candidates
            if candidate.get("candidate_id") == highest_candidate_id
        ),
        None,
    )

    if highest_candidate:

        st.info(
            f"Highest-scoring candidate: "
            f"**{highest_candidate.get('candidate_name', 'Unknown')}**. "
            "Ranking score and final hiring recommendation are "
            "different evaluation outcomes."
        )

    # Display comparison as a table too.
    summary_rows = []

    for candidate in candidates:

        ranking = candidate.get("ranking") or {}
        experience = candidate.get("experience") or {}
        skills = candidate.get("skills") or {}
        required_skills = skills.get("required") or {}

        summary_rows.append({
            "Candidate": candidate.get(
                "candidate_name",
                "Unknown",
            ),
            "Rank": ranking.get("rank"),
            "Score": ranking.get("final_score"),
            "Eligibility": ranking.get("eligibility"),
            "Total Experience": experience.get(
                "calculated_years"
            ),
            "Relevant Experience": experience.get(
                "relevant_years"
            ),
            "Skills Matched": (
                f"{len(required_skills.get('matched', []))}/"
                f"{required_skills.get('total_required', 0)}"
            ),
        })

    summary_df = pd.DataFrame(summary_rows)

    st.dataframe(
        summary_df,
        use_container_width=True,
        hide_index=True,
    )


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

with st.sidebar:

    st.header("Recruiter Workspace")

    st.write("**Session ID**")
    st.code(st.session_state.thread_id)

    top_k = st.slider(
        "Number of candidates",
        min_value=1,
        max_value=20,
        value=10,
    )

    st.divider()

    st.info(
        "Enter a job description to begin candidate screening."
    )


# --------------------------------------------------
# JOB DESCRIPTION
# --------------------------------------------------

st.subheader("1. Job Description")

job_description = st.text_area(
    "Paste the job description below",
    height=250,
    placeholder=(
        "Enter job title, experience requirements, "
        "required skills, preferred skills and responsibilities..."
    ),
)


# --------------------------------------------------
# SCREEN CANDIDATES
# --------------------------------------------------

if st.button(
    "🚀 Screen Candidates",
    type="primary",
):

    if not job_description.strip():

        st.warning("Please enter a job description first.")

    else:

        with st.spinner(
            "Analyzing job requirements and screening candidates..."
        ):

            try:

                result = st.session_state.agent.screen_candidates(
                    job_description=job_description,
                    access_context=access_context,
                    top_k=top_k,
                    thread_id=st.session_state.thread_id,
                )

                st.session_state.screening_result = result

                # Start a fresh visible conversation for the new screening.
                st.session_state.chat_messages = []

                st.success("Candidate screening completed!")

            except Exception as error:

                st.error(f"Screening failed: {error}")


# --------------------------------------------------
# SCREENING RESULTS
# --------------------------------------------------

result = st.session_state.screening_result

if result:

    st.divider()

    # --------------------------------------------------
    # SCREENING OVERVIEW
    # --------------------------------------------------

    st.subheader("2. Screening Overview")

    ranked_candidates = result.get(
        "ranked_candidates", []
    )

    final_recommendations = result.get(
        "final_recommendations", []
    )

    shortlist = result.get(
        "shortlist", []
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Candidates Ranked",
            len(ranked_candidates),
        )

    with col2:

        st.metric(
            "Deep Evaluated",
            len(final_recommendations),
        )

    with col3:

        st.metric(
            "Eligible Shortlist",
            len(shortlist),
        )

    st.divider()

    # --------------------------------------------------
    # CANDIDATE RANKINGS
    # --------------------------------------------------

    st.subheader("3. Candidate Rankings")

    if ranked_candidates:

        display_rows = []

        for candidate in ranked_candidates:

            score = candidate.get("final_score")

            display_rows.append({

                "Rank": candidate.get("rank"),

                "Candidate": candidate.get(
                    "candidate_name",
                    "Unknown",
                ),

                "Score": (
                    round(float(score), 2)
                    if score is not None
                    else None
                ),

                "Eligibility": candidate.get(
                    "eligibility",
                    "Unknown",
                ),

                "Total Experience": candidate.get(
                    "total_experience_years"
                ),

                "Relevant Experience": candidate.get(
                    "relevant_experience_years"
                ),
            })

        ranking_df = pd.DataFrame(display_rows)

        st.write(
            f"Showing {len(ranking_df)} ranked candidates"
        )

        st.dataframe(
            ranking_df,
            use_container_width=True,
            hide_index=True,

            column_config={

                "Rank": st.column_config.NumberColumn(
                    "Rank",
                    format="%d",
                ),

                "Score": st.column_config.NumberColumn(
                    "Score",
                    format="%.2f",
                ),

                "Total Experience": st.column_config.NumberColumn(
                    "Total Experience (Years)",
                    format="%.2f",
                ),

                "Relevant Experience": st.column_config.NumberColumn(
                    "Relevant Experience (Years)",
                    format="%.2f",
                ),
            },
        )

    else:

        st.warning("No ranked candidates found.")

    st.divider()

    # --------------------------------------------------
    # FINAL RECOMMENDATIONS
    # --------------------------------------------------

    st.subheader("4. Final Recommendations")

    if final_recommendations:

        for candidate in final_recommendations:

            name = candidate.get(
                "candidate_name",
                candidate.get(
                    "name",
                    "Unknown Candidate",
                ),
            )

            recommendation = candidate.get(
                "recommendation",
                "Not available",
            )

            score = candidate.get(
                "final_score",
                0,
            )

            with st.expander(
                f"{name} — {recommendation}"
            ):

                col1, col2 = st.columns(2)

                with col1:

                    st.metric(
                        "Final Score",
                        round(float(score or 0), 2),
                    )

                with col2:

                    st.write(
                        "**Experience Status:**",
                        candidate.get(
                            "experience_status",
                            "Not available",
                        ),
                    )

                st.write("**Reasons**")

                for reason in candidate.get("reasons", []):
                    st.write(f"- {reason}")

                st.write("**Strengths**")

                for strength in candidate.get("strengths", []):
                    st.write(f"- {strength}")

                st.write("**Gaps**")

                for gap in candidate.get("gaps", []):
                    st.write(f"- {gap}")

    else:

        st.info("No final recommendations available.")

    st.divider()

    # --------------------------------------------------
    # SCREENING REPORT
    # --------------------------------------------------

    st.subheader("5. Screening Report")

    report = result.get("report")

    if report:

        with st.expander(
            "View Complete Screening Report",
            expanded=True,
        ):

            st.markdown(report)

        st.download_button(
            label="📥 Download Screening Report",
            data=report,
            file_name="recruitment_screening_report.md",
            mime="text/markdown",
        )

    else:

        st.info("No report available yet.")

    st.divider()

    # --------------------------------------------------
    # CONVERSATIONAL RECRUITER ASSISTANT
    # --------------------------------------------------

    st.subheader("6. Conversational Recruiter Assistant")

    st.caption(
        "Ask questions about screening results, compare candidates, "
        "refine requirements, generate interview questions, "
        "or submit recruiter feedback."
    )

    # Display conversation history, including saved comparison details.
    for message in st.session_state.chat_messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

            # Re-render structured comparison after Streamlit reruns.
            if message.get("comparison"):

                render_candidate_comparison(
                    message["comparison"]
                )

    # Recruiter input.
    user_message = st.chat_input(
        "Ask something about your candidates or screening..."
    )

    if user_message:

        # Save and display recruiter message.
        st.session_state.chat_messages.append({
            "role": "user",
            "content": user_message,
        })

        with st.chat_message("user"):

            st.markdown(user_message)

        # Process recruiter message.
        with st.chat_message("assistant"):

            with st.spinner("Analyzing your request..."):

                try:

                    response = st.session_state.agent.process_message(
                        user_message=user_message,
                        access_context=access_context,
                        thread_id=st.session_state.thread_id,
                        top_k=top_k,
                    )

                    # Backend response is nested inside "data".
                    response_data = response.get("data") or {}

                    if not isinstance(response_data, dict):
                        response_data = {}

                    if response.get("success", False):

                        assistant_text = response_data.get(
                            "response",
                            "Your request was processed, but no explanation was returned.",
                        )

                    else:

                        assistant_text = (
                            response.get("error")
                            or response_data.get(
                                "response",
                                "Sorry, I could not process that request.",
                            )
                        )

                    # Check whether this is a comparison response.
                    comparison = None

                    if (
                        response.get("success", False)
                        and response_data.get("intent") == "compare_candidates"
                    ):

                        action = response_data.get("action") or {}

                        comparison = action.get("result") or {}

                        if not comparison.get("candidates"):
                            comparison = None

                    # Temporary debug for interview questions
                    if (
                        response.get("success", False)
                        and response_data.get("intent") == "generate_interview_questions"
                    ):
                        action = response_data.get("action") or {}

                        st.subheader("Interview Questions Debug")
                        st.json(action.get("result"))
                    # Display normal assistant response.
                    st.markdown(assistant_text)

                    # Display structured comparison.
                    if comparison:

                        render_candidate_comparison(comparison)

                    # Save assistant response and comparison data.
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": assistant_text,
                        "comparison": comparison,
                    })

                except Exception as error:

                    assistant_text = (
                        f"Something went wrong while processing your request: {error}"
                    )

                    st.error(assistant_text)

                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": assistant_text,
                    })

else:

    st.info(
        "Your screening results will appear here after "
        "you click Screen Candidates."
    )
