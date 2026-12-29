"""Deterministic, evidence-based candidate ranking service."""

import re
from datetime import date
from collections import defaultdict


class CandidateRanker:
    """
    Ranks candidates against job requirements.

    Scoring weights:
        Required technical skills: 35%
        Relevant experience:       25%
        Project experience:        20%
        Preferred skills:          10%
        Education/certifications:  10%

    Required skills and minimum experience are eligibility checks.
    Missing evidence is distinguished from confirmed failure.
    """

    WEIGHTS = {
        "required_skills": 35,
        "experience": 25,
        "projects": 20,
        "preferred_skills": 10,
        "qualifications": 10,
    }

    def __init__(self, registry):
        self.registry = registry

    # ---------------------------------------------------------
    # Text normalization and matching
    # ---------------------------------------------------------

    @staticmethod
    def _normalize(value):
        if not value:
            return ""

        return re.sub(
            r"[^a-z0-9+#.]",
            " ",
            str(value).lower()
        ).strip()

    @classmethod
    def _contains_term(cls, text, term):
        normalized_text = cls._normalize(text)
        normalized_term = cls._normalize(term)

        if not normalized_text or not normalized_term:
            return False

        pattern = r"\b" + re.escape(normalized_term) + r"\b"
        return bool(re.search(pattern, normalized_text))

    @classmethod
    def _match_terms(cls, terms, text):
        matched = []

        for term in terms:
            if cls._contains_term(text, term):
                matched.append(term)

        return matched

    @classmethod
    def _match_requirement_terms(cls, terms, text):
        """
        Match a requirement when any explicitly stated OR alternative
        is found. The original requirement is returned as the match.
        """

        aliases = {
            "rest api": [
                "rest api", "rest apis", "restful api",
                "restful apis", "rest endpoint", "rest endpoints",
            ],
            "postgresql": ["postgresql", "postgres", "pgsql"],
            "mysql": ["mysql"],
            "fastapi": ["fastapi"],
            "django": ["django"],
            "unit tests and integration tests": [
                "unit test", "unit tests",
                "integration test", "integration tests",
                "pytest", "unittest",
            ],
        }

        matched = []

        for requirement in terms:
            alternatives = [
                part.strip()
                for part in re.split(
                    r"\s+(?:or|/)\s+",
                    requirement,
                    flags=re.IGNORECASE
                )
                if part.strip()
            ]

            for alternative in alternatives:
                normalized = cls._normalize(alternative)
                variations = aliases.get(normalized, [alternative])

                if any(
                    cls._contains_term(text, variation)
                    for variation in variations
                ):
                    matched.append(requirement)
                    break

        return matched

    @classmethod
    def _match_project_keywords(cls, project_keywords, project_text):
        """Match project requirements using controlled aliases."""

        aliases = {
            "rest api": [
                "rest api", "rest apis", "rest endpoint",
                "rest endpoints", "restful api", "restful apis",
                "restful service", "restful services",
            ],
            "microservices": [
                "microservice", "microservices",
                "microservice architecture",
                "microservices architecture",
            ],
            "backend development": [
                "backend development", "backend developer",
                "backend service", "backend services",
                "server side development", "server side application",
            ],
        }

        matched = []

        for keyword in project_keywords:
            variations = aliases.get(
                cls._normalize(keyword),
                [keyword]
            )

            if any(
                cls._contains_term(project_text, variation)
                for variation in variations
            ):
                matched.append(keyword)

        return matched

    @staticmethod
    def _get_list(requirements, *keys):
        for key in keys:
            value = requirements.get(key)

            if value is None:
                continue

            if isinstance(value, str):
                return [value] if value.strip() else []

            if isinstance(value, (list, tuple, set)):
                return [
                    item for item in value
                    if isinstance(item, str) and item.strip()
                ]

        return []

    @staticmethod
    def _score_fraction(matched, total):
        """Calculate a percentage from a match collection or count."""

        if total <= 0:
            return 0.0

        match_count = (
            matched if isinstance(matched, int) else len(matched)
        )

        return round((match_count / total) * 100, 2)

    # ---------------------------------------------------------
    # Required skills
    # ---------------------------------------------------------

    def _evaluate_required_skills(
        self,
        profile,
        evidence_text,
        required_skills
    ):
        candidate_skills = profile.get("skills") or []

        searchable_text = " ".join([
            evidence_text,
            " ".join(candidate_skills),
            profile.get("summary") or "",
        ])

        matched = self._match_requirement_terms(
            required_skills,
            searchable_text
        )

        missing = [
            skill for skill in required_skills
            if skill not in matched
        ]

        return {
            "score": self._score_fraction(
                matched,
                len(required_skills)
            ),
            "matched": matched,
            "missing": missing,
            "total_required": len(required_skills),
            "all_matched": len(missing) == 0,
        }

    # ---------------------------------------------------------
    # Relevant experience
    # ---------------------------------------------------------

    @staticmethod
    def _employment_month_number(value):
        """Convert an ISO date into a comparable calendar-month number."""

        if not value:
            return None

        try:
            parsed = (
                value
                if isinstance(value, date)
                else date.fromisoformat(str(value)[:10])
            )
            return parsed.year * 12 + parsed.month - 1
        except (TypeError, ValueError):
            return None

    @classmethod
    def _calculate_employment_months(cls, records):
        """Calculate employment months without double-counting overlaps."""

        intervals = []

        for record in records:
            if not isinstance(record, dict):
                continue

            start = cls._employment_month_number(
                record.get("start_date")
            )

            end_value = record.get("end_date")

            if not end_value and record.get("is_current"):
                end_value = date.today().isoformat()

            end = cls._employment_month_number(end_value)

            if start is None or end is None or end < start:
                continue

            intervals.append((start, end))

        if not intervals:
            return 0

        intervals.sort()
        merged = []

        for start, end in intervals:
            if not merged or start > merged[-1][1] + 1:
                merged.append([start, end])
            else:
                merged[-1][1] = max(merged[-1][1], end)

        return sum(
            end - start + 1
            for start, end in merged
        )

    def _evaluate_experience(
        self,
        profile,
        minimum_experience,
        role_keywords
    ):
        """
        Estimate relevant experience using direct and controlled
        related software-development job-title matches.
        """

        total_experience = profile.get("total_experience_years")
        employment_history = profile.get("employment_history") or []

        if not isinstance(employment_history, list):
            employment_history = []

        try:
            minimum_experience = (
                float(minimum_experience)
                if minimum_experience is not None
                else None
            )
        except (TypeError, ValueError):
            minimum_experience = None

        role_keywords = [
            keyword.strip()
            for keyword in role_keywords
            if isinstance(keyword, str) and keyword.strip()
        ]
        role_keywords = list(dict.fromkeys(role_keywords))

        role_text = " ".join(role_keywords).lower()

        is_software_development_role = any(
            term in role_text
            for term in (
                "software developer",
                "software engineer",
                "backend developer",
                "backend engineer",
                "python developer",
                "full stack developer",
                "full-stack developer",
            )
        )

        related_software_titles = [
            "software engineer",
            "software developer",
            "associate software developer",
            "application developer",
            "backend engineer",
            "backend developer",
            "full stack developer",
            "full-stack developer",
        ]

        matched_roles = []

        for record in employment_history:
            if not isinstance(record, dict):
                continue

            job_title = record.get("job_title") or ""
            direct_matches = self._match_terms(
                role_keywords,
                job_title
            )

            if direct_matches:
                matched_keywords = direct_matches
                match_type = "direct_title_match"

            elif (
                is_software_development_role
                and self._match_terms(
                    related_software_titles,
                    job_title
                )
            ):
                matched_keywords = [
                    "Related software development role"
                ]
                match_type = "related_software_role"

            else:
                continue

            matched_roles.append({
                "job_title": job_title,
                "company": record.get("company"),
                "start_date": record.get("start_date"),
                "end_date": record.get("end_date"),
                "is_current": record.get("is_current", False),
                "matched_keywords": matched_keywords,
                "match_type": match_type,
            })

        matching_months = self._calculate_employment_months(
            matched_roles
        )
        relevant_years = round(matching_months / 12, 2)

        has_direct_match = any(
            role["match_type"] == "direct_title_match"
            for role in matched_roles
        )

        has_related_match = any(
            role["match_type"] == "related_software_role"
            for role in matched_roles
        )

        if not role_keywords:
            status = "role_keywords_not_provided"

        elif not matched_roles or matching_months == 0:
            status = "not_evidenced"

        elif minimum_experience is None or minimum_experience <= 0:
            status = "requirement_not_specified"

        elif relevant_years >= minimum_experience:
            status = (
                "meets_requirement"
                if has_direct_match
                else "related_experience_meets_requirement"
            )

        else:
            status = (
                "below_requirement"
                if has_direct_match
                else "related_experience_below_requirement"
            )

        if minimum_experience is None or minimum_experience <= 0:
            score = 0.0

        elif not matched_roles or matching_months == 0:
            score = 0.0

        else:
            score = min(
                (relevant_years / minimum_experience) * 100,
                100.0
            )

        if has_direct_match and has_related_match:
            calculation_method = "direct_and_related_title_match"
        elif has_direct_match:
            calculation_method = "employment_title_match"
        elif has_related_match:
            calculation_method = "related_software_title_match"
        else:
            calculation_method = "no_matching_employment_title"

        return {
            "score": round(score, 2),
            "candidate_years": (
                relevant_years
                if matched_roles and matching_months > 0
                else None
            ),
            "total_experience_years": total_experience,
            "required_years": minimum_experience,
            "status": status,
            "role_keywords": role_keywords,
            "matched_roles": matched_roles,
            "matching_employment_months": matching_months,
            "calculation_method": calculation_method,
            "has_direct_title_match": has_direct_match,
            "has_related_title_match": has_related_match,
            "note": (
                "Direct matches are based on employment job titles. "
                "Related software-development matches represent transferable "
                "software experience only. Neither method independently "
                "verifies specific responsibilities, backend duties, or "
                "programming-language experience."
            ),
        }

    # ---------------------------------------------------------
    # Project experience
    # ---------------------------------------------------------

    def _evaluate_projects(
        self,
        profile,
        evidence_by_section,
        project_keywords
    ):
        """Evaluate projects from the profile and project evidence."""

        projects = profile.get("projects") or []

        if isinstance(projects, str):
            projects = [projects]

        project_evidence = evidence_by_section.get(
            "projects",
            []
        )

        project_text = " ".join(
            projects + project_evidence
        )

        if project_keywords:
            matched = self._match_project_keywords(
                project_keywords,
                project_text
            )

            missing = [
                keyword for keyword in project_keywords
                if keyword not in matched
            ]

            return {
                "score": self._score_fraction(
                    matched,
                    len(project_keywords)
                ),
                "matched": matched,
                "missing": missing,
                "profile_projects": projects,
                "has_project_evidence": bool(project_text.strip()),
            }

        has_project_evidence = bool(project_text.strip())

        return {
            "score": 100.0 if has_project_evidence else 0.0,
            "matched": [],
            "missing": [],
            "profile_projects": projects,
            "has_project_evidence": has_project_evidence,
        }

        # ---------------------------------------------------------
    # Preferred skills
    # ---------------------------------------------------------

    def _evaluate_preferred_skills(
        self,
        profile,
        evidence_text,
        preferred_skills
    ):
        candidate_skills = profile.get("skills") or []

        searchable_text = " ".join([
            evidence_text,
            " ".join(candidate_skills),
            profile.get("summary") or "",
        ])

        matched = self._match_requirement_terms(
            preferred_skills,
            searchable_text
        )

        missing = [
            skill for skill in preferred_skills
            if skill not in matched
        ]

        return {
            "score": self._score_fraction(
                matched,
                len(preferred_skills)
            ),
            "matched": matched,
            "missing": missing,
        }

    # ---------------------------------------------------------
    # Education and certifications
    # ---------------------------------------------------------

    def _evaluate_qualifications(
        self,
        profile,
        required_education,
        preferred_certifications
    ):
        education = profile.get("education") or []
        certifications = profile.get("certifications") or []

        if isinstance(education, str):
            education = [education]

        if isinstance(certifications, str):
            certifications = [certifications]

        education_text = " ".join(education)
        certification_text = " ".join(certifications)

        education_matches = self._match_terms(
            required_education,
            education_text
        )

        certification_matches = self._match_terms(
            preferred_certifications,
            certification_text
        )

        total_requirements = (
            len(required_education)
            + len(preferred_certifications)
        )

        total_matches = (
            len(education_matches)
            + len(certification_matches)
        )

        return {
            "score": self._score_fraction(
                total_matches,
                total_requirements
            ),
            "matched_education": education_matches,
            "matched_certifications": certification_matches,
            "missing_education": [
                item for item in required_education
                if item not in education_matches
            ],
            "missing_certifications": [
                item for item in preferred_certifications
                if item not in certification_matches
            ],
        }

    # ---------------------------------------------------------
    # Group evidence by candidate
    # ---------------------------------------------------------

    @staticmethod
    def _group_evidence(evidence):
        grouped = defaultdict(list)

        for item in evidence:
            if not isinstance(item, dict):
                continue

            candidate_id = item.get("candidate_id")

            if candidate_id:
                grouped[candidate_id].append(item)

        return grouped

    # ---------------------------------------------------------
    # Evaluate an individual candidate
    # ---------------------------------------------------------

    def _evaluate_candidate(
        self,
        candidate_id,
        candidate_evidence,
        requirements
    ):
        profile = self.registry.get_candidate(
            candidate_id
        ) or {}

        evidence_by_section = defaultdict(list)

        for item in candidate_evidence:
            section = (
                item.get("section") or "general"
            ).lower()

            content = item.get("content") or ""

            evidence_by_section[section].append(content)

        all_evidence = " ".join(
            item.get("content") or ""
            for item in candidate_evidence
        )

        required_skills = self._get_list(
            requirements,
            "required_skills"
        )

        preferred_skills = self._get_list(
            requirements,
            "preferred_skills"
        )

        project_keywords = self._get_list(
            requirements,
            "project_keywords",
            "required_project_experience"
        )

        required_education = self._get_list(
            requirements,
            "required_education"
        )

        preferred_certifications = self._get_list(
            requirements,
            "preferred_certifications",
            "required_certifications"
        )

        minimum_experience = requirements.get(
            "minimum_experience_years",
            requirements.get("min_experience_years")
        )

        try:
            minimum_experience = (
                float(minimum_experience)
                if minimum_experience is not None
                else None
            )
        except (TypeError, ValueError):
            minimum_experience = None

        role_keywords = self._get_list(
            requirements,
            "role_keywords",
            "related_job_titles"
        )

        job_title = requirements.get("job_title")

        if isinstance(job_title, str) and job_title.strip():
            role_keywords.append(job_title.strip())

        # Evaluate every category.

        skill_result = self._evaluate_required_skills(
            profile,
            all_evidence,
            required_skills
        )

        experience_result = self._evaluate_experience(
            profile,
            minimum_experience,
            role_keywords
        )

        project_result = self._evaluate_projects(
            profile,
            evidence_by_section,
            project_keywords
        )

        preferred_result = self._evaluate_preferred_skills(
            profile,
            all_evidence,
            preferred_skills
        )

        qualification_result = self._evaluate_qualifications(
            profile,
            required_education,
            preferred_certifications
        )

        category_results = {
            "required_skills": skill_result,
            "experience": experience_result,
            "projects": project_result,
            "preferred_skills": preferred_result,
            "qualifications": qualification_result,
        }

        # Exclude categories not specified in the JD.

        active_weights = {
            "required_skills": (
                self.WEIGHTS["required_skills"]
                if required_skills else 0
            ),
            "experience": (
                self.WEIGHTS["experience"]
                if minimum_experience is not None else 0
            ),
            "projects": (
                self.WEIGHTS["projects"]
                if project_keywords else 0
            ),
            "preferred_skills": (
                self.WEIGHTS["preferred_skills"]
                if preferred_skills else 0
            ),
            "qualifications": (
                self.WEIGHTS["qualifications"]
                if (
                    required_education
                    or preferred_certifications
                ) else 0
            ),
        }

        total_active_weight = sum(
            active_weights.values()
        )

        if total_active_weight:
            final_score = sum(
                category_results[key]["score"] * weight
                for key, weight in active_weights.items()
            ) / total_active_weight
        else:
            final_score = 0.0

        # -----------------------------------------------------
        # Eligibility evaluation
        # -----------------------------------------------------

        missing_required_skills = skill_result["missing"]

        meets_required_skills = (
            len(missing_required_skills) == 0
        )

        experience_status = experience_result["status"]

        experience_gate_applies = (
            minimum_experience is not None
            and minimum_experience > 0
        )

        meets_experience_requirement = (
            experience_status in (
                "meets_requirement",
                "related_experience_meets_requirement",
                "requirement_not_specified",
            )
            or not experience_gate_applies
        )

        if not meets_required_skills:
            eligibility = "not_meeting_required_skills"

        elif (
            experience_gate_applies
            and experience_status in (
                "below_requirement",
                "related_experience_below_requirement",
            )
        ):
            eligibility = "not_meeting_experience_requirement"

        elif (
            experience_gate_applies
            and experience_status in (
                "not_evidenced",
                "role_keywords_not_provided",
            )
        ):
            eligibility = "needs_verification"

        else:
            eligibility = "eligible"

        # -----------------------------------------------------
        # Strengths and gaps
        # -----------------------------------------------------

        strengths = []
        gaps = []

        for skill in skill_result["matched"]:
            strengths.append(
                f"Required skill evidenced: {skill}"
            )

        for skill in skill_result["missing"]:
            gaps.append(
                f"Required skill not evidenced: {skill}"
            )

        for skill in preferred_result["matched"]:
            strengths.append(
                f"Preferred skill evidenced: {skill}"
            )

        for skill in preferred_result["missing"]:
            gaps.append(
                f"Preferred skill not evidenced: {skill}"
            )

        if experience_status == "meets_requirement":
            strengths.append(
                "Meets the stated experience requirement based on "
                "direct employment-title matches."
            )

        elif experience_status == "related_experience_meets_requirement":
            strengths.append(
                "Meets the experience duration based on related "
                "software-development job titles. Backend responsibilities "
                "and Python experience require separate verification."
            )

        elif experience_status in (
            "below_requirement",
            "related_experience_below_requirement",
        ):
            gaps.append(
                "Verified or related job-title experience is below "
                "the stated experience requirement."
            )

        elif experience_status in (
            "not_evidenced",
            "role_keywords_not_provided",
        ):
            gaps.append(
                "Relevant experience could not be verified. "
                "Total experience is shown separately."
            )

        for keyword in project_result["matched"]:
            strengths.append(
                f"Relevant project evidence: {keyword}"
            )

        for keyword in project_result["missing"]:
            gaps.append(
                f"Project experience not evidenced: {keyword}"
            )

        for item in qualification_result["matched_education"]:
            strengths.append(
                f"Education match: {item}"
            )

        for item in qualification_result["matched_certifications"]:
            strengths.append(
                f"Certification match: {item}"
            )

        for item in qualification_result["missing_education"]:
            gaps.append(
                f"Required education not evidenced: {item}"
            )

        for item in qualification_result["missing_certifications"]:
            gaps.append(
                f"Certification not evidenced: {item}"
            )

        # -----------------------------------------------------
        # Final candidate result
        # -----------------------------------------------------

        return {
            "candidate_id": candidate_id,
            "candidate_name": profile.get("candidate_name"),

            "source_file": (
                candidate_evidence[0].get("source_file")
                if candidate_evidence else None
            ),

            "total_experience_years": profile.get(
                "total_experience_years"
            ),

            "relevant_experience_years": experience_result[
                "candidate_years"
            ],

            "eligibility": eligibility,
            "meets_required_skills": meets_required_skills,
            "meets_experience_requirement": (
                meets_experience_requirement
            ),

            "final_score": round(final_score, 2),

            "category_scores": {
                key: {
                    "weight": self.WEIGHTS[key],
                    "active_weight": active_weights[key],
                    "score": result["score"],
                    "weighted_contribution": round(
                        (
                            result["score"]
                            * active_weights[key]
                            / total_active_weight
                        ),
                        2
                    ) if total_active_weight else 0.0,
                }
                for key, result in category_results.items()
            },

            "skill_analysis": {
                "required": skill_result,
                "preferred": preferred_result,
            },

            "experience_analysis": experience_result,
            "project_analysis": project_result,
            "qualification_analysis": qualification_result,

            "strengths": strengths,
            "gaps": gaps,

            "evidence": [
                {
                    "chunk_id": item.get("chunk_id"),
                    "section": item.get("section"),
                    "source_file": item.get("source_file"),
                    "content": item.get("content"),
                }
                for item in candidate_evidence
            ],
        }

    # ---------------------------------------------------------
    # Public ranking method
    # ---------------------------------------------------------

    def rank_candidates(
        self,
        evidence,
        requirements,
        top_k=None
    ):
        """
        Rank candidates against job requirements.

        Returns:
            Standard success/data/error response.
        """

        if not isinstance(evidence, list):
            return self._error(
                "INVALID_EVIDENCE",
                "Evidence must be a list."
            )

        if not isinstance(requirements, dict):
            return self._error(
                "INVALID_REQUIREMENTS",
                "Requirements must be a dictionary."
            )

        if top_k is not None:
            if (
                not isinstance(top_k, int)
                or isinstance(top_k, bool)
                or top_k <= 0
            ):
                return self._error(
                    "INVALID_TOP_K",
                    "top_k must be a positive integer."
                )

        grouped = self._group_evidence(evidence)

        ranked_candidates = []

        for candidate_id, candidate_evidence in grouped.items():
            result = self._evaluate_candidate(
                candidate_id,
                candidate_evidence,
                requirements
            )

            ranked_candidates.append(result)

        # Eligible candidates first, followed by candidates
        # needing verification, then candidates failing gates.

        eligibility_order = {
            "eligible": 3,
            "needs_verification": 2,
            "not_meeting_experience_requirement": 1,
            "not_meeting_required_skills": 0,
        }

        ranked_candidates.sort(
            key=lambda item: (
                eligibility_order.get(
                    item["eligibility"], 0
                ),
                item["final_score"],
                len(item["strengths"]),
            ),
            reverse=True
        )

        if top_k is not None:
            ranked_candidates = ranked_candidates[:top_k]

        for index, candidate in enumerate(
            ranked_candidates,
            start=1
        ):
            candidate["rank"] = index

        return {
            "success": True,
            "data": ranked_candidates,
            "error": None,
        }

    # ---------------------------------------------------------
    # Standard error response
    # ---------------------------------------------------------

    @staticmethod
    def _error(code, message):
        return {
            "success": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
                "retryable": False,
            },
        }