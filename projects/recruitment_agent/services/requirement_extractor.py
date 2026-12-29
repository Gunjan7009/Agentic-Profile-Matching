
"""Extract structured recruitment requirements from a job description."""

import json

from openai import OpenAI
from pydantic import BaseModel, Field

from projects.production_rag.src.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
)


class JobRequirements(BaseModel):
    """Structured requirements consumed by CandidateRanker."""

    job_title: str | None = None
    role_keywords: list[str] = Field(default_factory=list)

    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)

    minimum_experience_years: float | None = None

    project_keywords: list[str] = Field(default_factory=list)

    required_education: list[str] = Field(default_factory=list)
    preferred_certifications: list[str] = Field(default_factory=list)


class RequirementExtractor:
    """Uses OpenRouter to extract structured requirements from a JD."""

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

    def extract_requirements(self, job_description):
        """
        Extract structured requirements from a job description.

        Returns a standard success/data/error response.
        """

        if (
            not isinstance(job_description, str)
            or not job_description.strip()
        ):
            return self._error(
                "INVALID_JOB_DESCRIPTION",
                "Please provide a non-empty job description.",
            )

        prompt = f"""
You are an expert technical recruitment analyst.

Extract structured recruitment requirements from the job description.

STRICT EXTRACTION RULES:

1. Extract only requirements explicitly supported by the JD.
   Never invent or assume skills, qualifications or experience.

2. REQUIRED SKILLS:
   - Include skills explicitly described as mandatory, required,
     essential, must-have or minimum qualifications.
   - Do not include skills described as preferred, desirable,
     good-to-have or an added advantage.
   - Preserve alternatives. For example, if the JD says
     "FastAPI or Django", return "FastAPI or Django" as
     one requirement. Do not make both independently mandatory.
   - Preserve database alternatives such as
     "PostgreSQL or MySQL".

3. PREFERRED SKILLS:
   - Include skills explicitly described as preferred,
     desirable, good-to-have or an added advantage.
   - Preserve alternatives where applicable.
   - Do not duplicate skills already classified as required.

4. EXPERIENCE:
   - Extract the minimum number of years required.
   - For "2+ years", return 2.
   - For "2-4 years", return 2.
   - For "minimum 3 years", return 3.
   - If experience is not explicitly stated, return null.
   - Do not infer experience from seniority or job title.

5. ROLE KEYWORDS:
   - Include the job title and clearly supported equivalent roles.
   - Do not add unrelated job titles.

6. PROJECT KEYWORDS:
   - Include explicitly requested project domains, responsibilities
     or relevant implementation experience.
   - Do not repeat generic skills unnecessarily.

7. EDUCATION AND CERTIFICATIONS:
   - Put mandatory education requirements in required_education.
   - Put explicitly preferred certifications in
     preferred_certifications.
   - Do not invent qualifications or certifications.

8. CLASSIFICATION:
   - Distinguish mandatory requirements from optional preferences.
   - Do not promote a preferred skill to required just because
     it appears multiple times in the JD.
   - If classification is unclear, do not automatically classify
     the requirement as mandatory.
   - Preserve the original meaning of the JD.

9. Keep technical terminology accurate and concise.
   Do not replace specific technologies with generic terms
   when the original alternatives can be preserved.

10. Return valid JSON only, following this exact structure:

{{
    "job_title": null,
    "role_keywords": [],
    "required_skills": [],
    "preferred_skills": [],
    "minimum_experience_years": null,
    "project_keywords": [],
    "required_education": [],
    "preferred_certifications": []
}}

JOB DESCRIPTION:
{job_description}
"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You extract factual recruitment requirements. "
                            "Never invent missing information. "
                            "Carefully distinguish mandatory requirements "
                            "from preferred qualifications."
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

            requirements = JobRequirements(**parsed)

            if (
                requirements.minimum_experience_years is not None
                and requirements.minimum_experience_years < 0
            ):
                return self._error(
                    "INVALID_EXPERIENCE",
                    "Minimum experience cannot be negative.",
                )

            # Include the extracted job title in role keywords.
            if requirements.job_title:
                if requirements.job_title not in requirements.role_keywords:
                    requirements.role_keywords.insert(
                        0,
                        requirements.job_title,
                    )

            data = (
                requirements.model_dump()
                if hasattr(requirements, "model_dump")
                else requirements.dict()
            )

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
                "REQUIREMENT_EXTRACTION_FAILED",
                str(exc),
            )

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
