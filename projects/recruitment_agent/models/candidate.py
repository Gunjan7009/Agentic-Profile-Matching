
from datetime import date, datetime

from pydantic import BaseModel, Field


class EmploymentRecord(BaseModel):
    """One employment period extracted from a candidate resume."""

    company: str | None = None
    job_title: str | None = None

    start_date: date | None = None
    end_date: date | None = None

    is_current: bool = False

    # Preserve the original date text for verification.
    date_text: str | None = None


class CandidateProfile(BaseModel):
    """Structured candidate profile extracted from a resume."""

    candidate_id: str
    candidate_name: str | None = None

    source_file: str
    file_type: str

    email: str | None = None
    phone: str | None = None
    location: str | None = None

    skills: list[str] = Field(default_factory=list)

    # Overall experience, calculated or explicitly stated.
    total_experience_years: float | None = None

    calculated_experience_years: float | None = None

    # Kept for compatibility. Job-specific relevance is calculated
    # later by the ranking engine.
    relevant_experience_years: float | None = None

    # Individual employment periods.
    employment_history: list[EmploymentRecord] = Field(
        default_factory=list
    )

    # Indicates where total experience came from.
    experience_source: str | None = None

    education: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)

    summary: str | None = None

    file_hash: str
    indexed_at: datetime | None = None
    index_version: int = 1
