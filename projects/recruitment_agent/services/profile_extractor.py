import calendar
import hashlib
import re
from datetime import date
from pathlib import Path

from projects.recruitment_agent.models.candidate import (
    CandidateProfile,
    EmploymentRecord,
)
from projects.recruitment_agent.services.resume_chunker import ResumeChunker

from projects.recruitment_agent.services.skill_normalizer import (
    normalize_skill_text,
)


# ============================================================
# CONTACT INFORMATION
# ============================================================

def extract_email(text: str) -> str | None:
    """Extract the first email address found in resume text."""

    match = re.search(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        text,
    )

    return match.group(0) if match else None


def extract_phone(text: str) -> str | None:
    """Extract a likely phone number while preserving formatting."""

    matches = re.findall(
        r"(?<!\w)(\+?\(?\d[\d\s().-]{7,}\d)(?!\w)",
        text,
    )

    for value in matches:
        value = value.strip()
        digits = re.sub(r"\D", "", value)

        if 10 <= len(digits) <= 13:
            return value

    return None


def extract_location(text: str) -> str | None:
    """Extract location from the resume header."""

    labelled_match = re.search(
        r"(?im)^\s*(?:location|address)\s*:\s*(.+?)\s*$",
        text,
    )

    if labelled_match:
        value = labelled_match.group(1).strip()

        if len(value) <= 100:
            return value

    header_lines = text.splitlines()[:10]

    for line in header_lines:
        line = line.strip()

        if not line:
            continue

        parts = re.split(r"\s*[|â€¢]\s*", line)

        for part in parts:
            candidate = part.strip()

            if not candidate:
                continue

            if "@" in candidate:
                continue

            if re.search(
                r"https?://|www\.|linkedin\.com|github\.com",
                candidate,
                re.IGNORECASE,
            ):
                continue

            if re.search(r"\d{7,}", candidate):
                continue

            if "," not in candidate or len(candidate) > 70:
                continue

            if re.search(
                r"\b(and|or|with|across|including|experience|"
                r"working|building|developing|managing|"
                r"collaborating|debugging|supporting)\b",
                candidate,
                re.IGNORECASE,
            ):
                continue

            location_parts = [
                item.strip()
                for item in candidate.split(",")
                if item.strip()
            ]

            if 2 <= len(location_parts) <= 4:
                return candidate

    return None


# ============================================================
# CANDIDATE IDENTITY
# ============================================================

def extract_candidate_name(text: str, filename: str) -> str | None:
    """Extract a likely candidate name from the resume header."""

    ignored_headings = {
        "professional summary",
        "summary",
        "objective",
        "skills",
        "technical skills",
        "experience",
        "work experience",
        "education",
        "certifications",
        "projects",
        "contact details",
        "contact information",
        "profile",
        "resume",
        "curriculum vitae",
    }

    for line in text.splitlines()[:5]:
        candidate = line.strip()
        candidate = re.sub(r"^[â€¢*\-â€“â€”\s]+", "", candidate)
        candidate = re.sub(r"\s+", " ", candidate)

        if not candidate:
            continue

        if candidate.lower() in ignored_headings:
            continue

        if "@" in candidate or re.search(r"\d", candidate):
            continue

        if re.search(
            r"https?://|www\.|linkedin|github",
            candidate,
            re.IGNORECASE,
        ):
            continue

        if re.fullmatch(
            r"[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){1,3}",
            candidate,
        ):
            return candidate

    fallback = Path(filename).stem
    fallback = re.sub(r"(?i)_?resume$", "", fallback)
    fallback = re.sub(r"[_\-]+", " ", fallback)
    fallback = re.sub(r"\s+", " ", fallback).strip()

    return fallback.title() if fallback else None


def generate_candidate_id(filename: str) -> str:
    """Generate a stable candidate ID from the resume filename."""

    normalized_name = Path(filename).name.lower()

    file_digest = hashlib.sha256(
        normalized_name.encode("utf-8")
    ).hexdigest()

    return f"CAND-{file_digest[:12].upper()}"


def calculate_file_hash(text: str) -> str:
    """Generate a hash of resume content."""

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


# ============================================================
# RESUME SECTION EXTRACTION
# ============================================================

def extract_resume_sections(resume_text: str) -> dict[str, str]:
    """
    Extract complete sections from resume text.

    Uses a large chunk size because profile extraction needs
    complete section text. The regular chunker can still use its
    normal chunk size when preparing RAG documents.
    """

    chunker = ResumeChunker(
        max_chunk_size=100000,
        overlap=0,
    )

    chunks = chunker.chunk_resume(resume_text)

    sections: dict[str, list[str]] = {}

    for chunk in chunks:
        section_name = chunk["section"]
        content = chunk["content"].strip()

        if content:
            sections.setdefault(section_name, []).append(content)

    return {
        section_name: "\n".join(section_chunks).strip()
        for section_name, section_chunks in sections.items()
    }


# ============================================================
# SKILLS EXTRACTION
# ============================================================

def extract_skills(sections: dict[str, str]) -> list[str]:
    """
    Extract individual skills while handling PDF line-break issues.

    Preserves commas inside parentheses and removes category labels.
    """

    skills_text = sections.get("skills", "")

    if not skills_text:
        return []

    skills_text = normalize_skill_text(skills_text)

    skills = []
    seen = set()

    for line in skills_text.splitlines():
        line = line.strip()

        if not line:
            continue

        line = re.sub(
            r"^[â€¢â—â–ªâ—¦*\-â€“â€”]+\s*",
            "",
            line,
        ).strip()

        if not line:
            continue

        # Remove category labels such as:
        # HR Strategy: Workforce Planning
        if ":" in line:
            label, content = line.split(":", 1)

            if len(label.split()) <= 6 and len(label) <= 60:
                line = content.strip()

        if not line:
            continue

        # Split commas only when they are outside parentheses.
        items = re.split(
            r",(?=(?:[^()]*\([^()]*\))*[^()]*$)|;",
            line,
        )

        for item in items:
            skill = item.strip()

            skill = re.sub(
                r"^[â€¢â—â–ªâ—¦*\-â€“â€”\s]+",
                "",
                skill,
            )

            skill = re.sub(
                r"\s+",
                " ",
                skill,
            ).strip()

            if not skill:
                continue

            normalized = skill.casefold()

            if normalized not in seen:
                skills.append(skill)
                seen.add(normalized)

    return skills


# ============================================================
# EXPERIENCE EXTRACTION
# ============================================================

MONTH_PATTERN = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|"
    r"May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|"
    r"Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)

DATE_TOKEN_PATTERN = (
    rf"(?:"
    rf"(?:{MONTH_PATTERN})\.?\s+\d{{4}}"
    rf"|\d{{1,2}}[/-]\d{{4}}"
    rf"|\d{{4}}"
    rf")"
)

DATE_RANGE_PATTERN = re.compile(
    rf"(?P<start>{DATE_TOKEN_PATTERN})"
    rf"\s*(?:-|\u2013|\u2014|to|through)\s*"
    rf"(?P<end>Present|Current|Now|{DATE_TOKEN_PATTERN})",
    re.IGNORECASE,
)


def _parse_date_token(value: str) -> date | None:
    """
    Convert a resume date token into a date.

    Month/year and year-only dates are normalized to the first
    day of the stated month or year. This is an approximation
    because resumes generally do not provide exact start days.
    """

    value = value.strip().rstrip(".")
    lowered = value.casefold()

    if lowered in {"present", "current", "now"}:
        today = date.today()
        return date(today.year, today.month, 1)

    month_lookup = {
        name.casefold(): number
        for number, name in enumerate(calendar.month_name)
        if name
    }

    month_lookup.update({
        name.casefold(): number
        for number, name in enumerate(calendar.month_abbr)
        if name
    })

    month_match = re.fullmatch(
        rf"({MONTH_PATTERN})\.?\s+(\d{{4}})",
        value,
        re.IGNORECASE,
    )

    if month_match:
        month_name = month_match.group(1).casefold()
        month_name = month_name.rstrip(".")
        month_number = month_lookup.get(month_name)

        if month_number:
            return date(
                int(month_match.group(2)),
                month_number,
                1,
            )

    numeric_match = re.fullmatch(
        r"(\d{1,2})[/-](\d{4})",
        value,
    )

    if numeric_match:
        month = int(numeric_match.group(1))
        year = int(numeric_match.group(2))

        if 1 <= month <= 12:
            return date(year, month, 1)

    year_match = re.fullmatch(r"\d{4}", value)

    if year_match:
        return date(int(value), 1, 1)

    return None


def _clean_employment_line(line: str) -> str:
    """Clean a line while preserving its employment information."""

    line = line.strip()

    line = re.sub(
        r"^[â€¢â—â–ªâ—¦*\-â€“â€”]+\s*",
        "",
        line,
    )

    line = re.sub(r"\s+", " ", line)

    return line.strip()


def _split_title_company(header: str) -> tuple[str | None, str | None]:
    """Parse a compact employment heading without using achievement text."""
    header = _clean_employment_line(header)
    header = re.sub(r"\s*[|]\s*$", "", header).strip(" |,;:-")
    if not header:
        return None, None

    # Title | Company (optionally followed by a location field).
    pipe_parts = [p.strip(" ,;:-") for p in re.split(r"\s*\|\s*", header) if p.strip()]
    if len(pipe_parts) >= 2:
        left, right = pipe_parts[0], pipe_parts[1]
        # A frequent compact layout has title and company in the first field,
        # with location in the second. Split only at a recognizable role end.
        if len(pipe_parts) >= 2 and re.search(r"\b(?:Pvt\.?\s*Ltd\.?|Inc\.?|LLC|Ltd\.?|Limited|Technologies|Systems|Solutions|Group|Digital|Services|Analytics|Logistics|Consulting|Health|Retail|Security|Cloud|Labs|Company|Corp\.?|Corporation|Consumer Goods)\b", left, re.I):
            combined = left
            role_match = re.search(r"\b(?:Engineer|Developer|Analyst|Manager|Designer|Administrator|Architect|Consultant|Specialist|Tester|Officer|Scientist|Lead|Director|Coordinator|Partner)\b", combined, re.I)
            if role_match and role_match.end() < len(combined):
                return combined[:role_match.end()].strip(), combined[role_match.end():].strip(" ,|-")
        return left or None, right or None

    # Title — Company (Location), common in senior/lead resumes.
    dash_match = re.match(r"^(.*?)\s+[—–-]\s+(.+?)(?:\s*\([^)]*\))?$", header)
    if dash_match:
        return dash_match.group(1).strip() or None, dash_match.group(2).strip() or None

    # No separator: identify a likely title boundary before a company name.
    role_match = re.search(
        r"\b(?:Software Engineer|Senior Engineer|Lead Engineer|DevOps Engineer|Site Reliability Engineer|Cybersecurity Analyst|Data Analyst|Senior Data Analyst|Business Analyst|Product Manager|Senior Product Manager|Project Manager|Marketing Manager|Growth Marketing Manager|Brand & Growth Marketing Manager|Product Designer|Senior Product Designer|Full Stack Developer|Frontend Developer|Backend Developer|Java Developer|QA Engineer|Associate QA Tester|Salesforce Administrator|CRM Support Analyst|Senior HR Business Partner|HR Business Partner|Engineer|Developer|Analyst|Manager|Designer|Administrator|Consultant|Specialist|Tester|Officer|Architect|Director)\b",
        header,
        re.I,
    )
    if role_match and role_match.end() < len(header):
        title = header[:role_match.end()].strip(" ,|-")
        company = header[role_match.end():].strip(" ,|-")
        # Avoid assigning a location-only suffix as the employer.
        if company and not re.fullmatch(r"(?i)(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,?\s*){1,3}(?:ON|WA|IL|TX|India|Canada|USA)?", company):
            return title or None, company or None

    # A lone, short phrase may be a title; do not guess an employer.
    if len(header) <= 70 and not re.search(r"[.!?]", header):
        return header, None
    return None, None


def _looks_like_job_title(value: str) -> bool:
    """Return True for a short, role-like heading rather than prose."""
    value = _clean_employment_line(value)
    if not value or len(value.split()) > 12 or re.search(r"[.!?]", value):
        return False
    role_words = re.compile(
        r"\b(?:engineer|developer|analyst|manager|designer|administrator|"
        r"architect|consultant|specialist|tester|officer|scientist|lead|"
        r"director|coordinator|partner|recruiter|executive|technician|"
        r"associate|intern|advisor|representative)\b",
        re.IGNORECASE,
    )
    return bool(role_words.search(value))


def _parse_employment_header_lines(lines: list[str]) -> tuple[str | None, str | None]:
    """Parse one employment heading from its final one or two lines."""
    cleaned = [_clean_employment_line(line) for line in lines]
    cleaned = [line for line in cleaned if line]
    if not cleaned:
        return None, None

    # The common two-line layout is:
    #   Job title
    #   Company | City, Region
    # The company line may also have a trailing date separator removed.
    last = cleaned[-1].strip(" |,;:-")
    previous = cleaned[-2].strip() if len(cleaned) >= 2 else ""
    pipe_parts = [part.strip(" ,;:-") for part in last.split("|") if part.strip(" |")]

    if len(pipe_parts) >= 2 and _looks_like_job_title(previous):
        # In this layout the first pipe field is the employer; later fields
        # are location information, not the job title.
        company = pipe_parts[0]
        return previous, company

    # Single-line format: Job title | Company, Location.
    if len(pipe_parts) >= 2:
        return pipe_parts[0] or None, pipe_parts[1] or None

    # Dash format: Job title — Company (Location).
    dash_match = re.match(r"^(.*?)\s+[\u2014\u2013-]\s+(.+?)\s*(?:\([^)]*\))?$", last)
    if dash_match:
        return dash_match.group(1).strip() or None, dash_match.group(2).strip() or None

    # Flattened format without a separator: split after the first complete
    # role phrase. Do not use generic achievement text as a field.
    role_pattern = re.compile(
        r"\b(?:Senior HR Business Partner|HR Business Partner|"
        r"Brand & Growth Marketing Manager|Growth Marketing Manager|"
        r"Marketing Manager|Senior Cybersecurity Analyst|"
        r"Cybersecurity Analyst|Site Reliability Engineer|"
        r"Lead DevOps Engineer|DevOps Engineer|Senior Product Manager|"
        r"Product Manager|Senior Product Designer|Product Designer|"
        r"Senior Data Analyst|Data Analyst|Business Analyst|"
        r"Full Stack Developer|Frontend Developer|Backend Developer|"
        r"Java Developer|QA Engineer|Associate QA Tester|"
        r"Salesforce Administrator|CRM Support Analyst|"
        r"Software Engineer|Associate Software Developer|"
        r"Information Security Analyst|Talent Acquisition & HR Specialist|"
        r"Digital Marketing Specialist|Information Security Analyst|"
        r"Engineer|Developer|Analyst|Manager|Designer|Administrator|"
        r"Consultant|Specialist|Tester|Officer|Architect|Director)\b",
        re.IGNORECASE,
    )
    role_match = role_pattern.search(last)
    if role_match and role_match.end() < len(last):
        title = last[:role_match.end()].strip(" ,|-")
        company = last[role_match.end():].strip(" ,|-")
        if company:
            return title, company

    # If the final line itself is a role title, leave company unknown.
    if _looks_like_job_title(last):
        return last, None
    return None, None


def _extract_employment_details(lines: list[str]) -> tuple[str | None, str | None]:
    """Extract employment title/company from the heading lines only."""
    candidates = [
        _clean_employment_line(line)
        for line in lines
        if _clean_employment_line(line)
        and not DATE_RANGE_PATTERN.search(line)
    ]
    candidates = [
        line for line in candidates
        if not re.fullmatch(r"(?i)(experience|work experience|employment history)", line)
    ]
    return _parse_employment_header_lines(candidates[-2:])


def extract_employment_history(sections: dict[str, str]) -> list[EmploymentRecord]:
    """Extract employment periods using each date range as the entry anchor.

    The parser considers only the final heading lines before each date range.
    Achievement bullets and descriptions after a date are never interpreted
    as employer or job-title fields.
    """
    experience_text = (
        sections.get("experience", "")
        or sections.get("work_experience", "")
        or sections.get("employment", "")
    )
    if not experience_text.strip():
        return []

    records: list[EmploymentRecord] = []
    previous_end = 0
    for match in DATE_RANGE_PATTERN.finditer(experience_text):
        start_date = _parse_date_token(match.group("start"))
        end_text = match.group("end")
        end_date = _parse_date_token(end_text)
        if not start_date or not end_date or start_date > date.today() or end_date < start_date:
            previous_end = match.end()
            continue

        prefix = experience_text[previous_end:match.start()]
        lines = [line for line in prefix.splitlines() if line.strip()]
        # Keep only the final two physical lines before the date. This captures
        # title/company layouts while excluding earlier achievement paragraphs.
        heading_lines = lines[-2:]
        job_title, company = _parse_employment_header_lines(heading_lines)

        records.append(EmploymentRecord(
            company=company,
            job_title=job_title,
            start_date=start_date,
            end_date=end_date,
            is_current=end_text.casefold() in {"present", "current", "now"},
            date_text=match.group(0),
        ))
        previous_end = match.end()

    return records

def calculate_experience_from_employment(
    employment_history: list[EmploymentRecord],
) -> float | None:
    """
    Calculate total experience from employment periods.

    Overlapping periods are merged so simultaneous jobs are not
    counted twice. Month-level dates are approximate.
    """

    if not employment_history:
        return None

    intervals = []

    for record in employment_history:
        start_date = record.start_date
        end_date = record.end_date

        if not start_date or not end_date:
            continue

        if start_date > date.today():
            continue

        if end_date < start_date:
            continue

        intervals.append((start_date, end_date))

    if not intervals:
        return None

    intervals.sort(key=lambda item: item[0])

    merged_intervals = []

    current_start, current_end = intervals[0]

    for start, end in intervals[1:]:
        if start <= current_end:
            current_end = max(current_end, end)
        else:
            merged_intervals.append(
                (current_start, current_end)
            )
            current_start, current_end = start, end

    merged_intervals.append((current_start, current_end))

    total_months = 0

    for start, end in merged_intervals:
        months = (
            (end.year - start.year) * 12
            + end.month
            - start.month
            + 1
        )

        total_months += max(0, months)

    if total_months == 0:
        return None

    return round(total_months / 12, 2)


def extract_total_experience(
    sections: dict[str, str],
    resume_text: str | None = None,
) -> float | None:
    """
    Extract explicitly mentioned total experience.

    Checks the summary first, then the complete resume.
    """

    summary = sections.get("summary", "")

    search_texts = [summary]

    if resume_text:
        search_texts.append(resume_text)

    patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+of\s+experience",
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+of\b"
        r".{0,100}?\bexperience",
        r"experience\s+of\s+(\d+(?:\.\d+)?)\s*\+?\s*years?",
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+experience",
    ]

    for search_text in search_texts:
        if not search_text:
            continue

        for pattern in patterns:
            match = re.search(
                pattern,
                search_text,
                re.IGNORECASE | re.DOTALL,
            )

            if match:
                return float(match.group(1))

    return None


# ============================================================
# TEXT CLEANING HELPERS
# ============================================================

def _clean_content_lines(text: str) -> list[str]:
    """Clean empty lines and common bullet characters."""

    cleaned_lines = []

    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        line = re.sub(
            r"^[â€¢â—â–ªâ—¦*\-â€“â€”]+\s*",
            "",
            line,
        )

        line = re.sub(
            r"\s+",
            " ",
            line,
        ).strip()

        if line:
            cleaned_lines.append(line)

    return cleaned_lines


def _remove_resume_boilerplate(text: str) -> str:
    """Remove common sample-resume disclaimer sentences."""

    patterns = [
        r"(?i)\s*sample fictional resume created for software testing"
        r"[^.]*\.?",
        r"(?i)\s*fictional sample resume created for"
        r"[^.]*\.?",
        r"(?i)\s*contact details are placeholders\.?",
    ]

    cleaned = text

    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned)

    return cleaned.strip()


# ============================================================
# EDUCATION EXTRACTION
# ============================================================

def extract_education(
    sections: dict[str, str],
) -> list[str]:
    """Extract education entries separately from certifications."""

    education_text = sections.get("education", "")

    if not education_text:
        return []

    education_text = _remove_resume_boilerplate(
        education_text
    )

    # Remove certification subsection from education.
    education_text = re.split(
        r"(?im)^\s*certifications?\s*:?\s*$",
        education_text,
        maxsplit=1,
    )[0]

    education_text = re.split(
        r"(?i)\bcertifications?\s*:",
        education_text,
        maxsplit=1,
    )[0]

    lines = _clean_content_lines(education_text)

    if not lines:
        return []

    degree_pattern = re.compile(
        r"(?i)\b("
        r"B\.?\s?E\.?|B\.?\s?Tech\.?|B\.?\s?Sc\.?|"
        r"B\.?\s?S\.?|B\.?\s?A\.?|B\.?\s?BA\.?|"
        r"B\.?\s?Com\.?|B\.?\s?Des\.?|"
        r"M\.?\s?E\.?|M\.?\s?Tech\.?|M\.?\s?Sc\.?|"
        r"M\.?\s?S\.?|M\.?\s?A\.?|M\.?\s?BA\.?|"
        r"M\.?\s?Com\.?|M\.?\s?CA\.?|Ph\.?\s?D\.?|"
        r"Bachelor(?:'s)?|Master(?:'s)?|Doctorate"
        r")\b"
    )

    education_entries = []
    current_entry = []

    for line in lines:
        if degree_pattern.search(line) and current_entry:
            education_entries.append(
                " | ".join(current_entry)
            )

            current_entry = [line]
        else:
            current_entry.append(line)

    if current_entry:
        education_entries.append(
            " | ".join(current_entry)
        )

    return education_entries


# ============================================================
# CERTIFICATIONS EXTRACTION
# ============================================================

def extract_certifications(
    sections: dict[str, str],
) -> list[str]:
    """Extract certifications from dedicated or embedded sections."""

    certification_texts = []

    dedicated_text = sections.get("certifications", "")

    if dedicated_text:
        certification_texts.append(dedicated_text)

    education_text = sections.get("education", "")

    if education_text:
        standalone_match = re.search(
            r"(?ims)^\s*certifications?\s*:?\s*$\s*(.*)$",
            education_text,
        )

        if standalone_match:
            certification_texts.append(
                standalone_match.group(1)
            )

        inline_match = re.search(
            r"(?i)\bcertifications?\s*:\s*(.+)$",
            education_text,
        )

        if inline_match:
            certification_texts.append(
                inline_match.group(1)
            )

    certifications = []
    seen = set()

    for certification_text in certification_texts:
        certification_text = _remove_resume_boilerplate(
            certification_text
        )

        lines = _clean_content_lines(certification_text)

        for line in lines:
            items = [
                item.strip()
                for item in line.split("|")
            ]

            for item in items:
                if not item:
                    continue

                normalized = item.casefold()

                if normalized not in seen:
                    certifications.append(item)
                    seen.add(normalized)

    return certifications


# ============================================================
# PROJECTS EXTRACTION
# ============================================================

def extract_projects(
    sections: dict[str, str],
) -> list[str]:
    """Preserve project descriptions from the project section."""

    projects_text = sections.get("projects", "")

    if not projects_text:
        return []

    projects_text = _remove_resume_boilerplate(
        projects_text
    )

    lines = _clean_content_lines(projects_text)

    if not lines:
        return []

    project_entry = " ".join(lines).strip()

    return [project_entry] if project_entry else []


# ============================================================
# MAIN PROFILE EXTRACTION
# ============================================================

def extract_basic_profile(
    filename: str,
    resume_text: str,
) -> CandidateProfile:
    """Extract structured candidate information from resume text."""

    if not resume_text or not resume_text.strip():
        raise ValueError(
            f"Cannot extract candidate profile from empty resume: {filename}"
        )

    file_type = Path(filename).suffix.lower().lstrip(".")

    sections = extract_resume_sections(resume_text)

    candidate_name = extract_candidate_name(
        resume_text,
        filename,
    )

    skills = extract_skills(sections)

    explicit_experience = extract_total_experience(
        sections,
        resume_text,
    )

    employment_history = extract_employment_history(
        sections
    )

    calculated_experience = calculate_experience_from_employment(
        employment_history
    )

    # Explicitly stated experience takes priority.
    # Employment dates are used only as a fallback.
    if explicit_experience is not None:
        total_experience = explicit_experience
        experience_source = "explicit"
    elif calculated_experience is not None:
        total_experience = calculated_experience
        experience_source = "employment_dates"
    else:
        total_experience = None
        experience_source = None

    education = extract_education(sections)

    certifications = extract_certifications(sections)

    projects = extract_projects(sections)

    summary = sections.get("summary", "").strip() or None

    return CandidateProfile(
        candidate_id=generate_candidate_id(filename),
        candidate_name=candidate_name,
        source_file=filename,
        file_type=file_type,
        email=extract_email(resume_text),
        phone=extract_phone(resume_text),
        location=extract_location(resume_text),
        skills=skills,
        total_experience_years=total_experience,
        calculated_experience_years=calculated_experience,
        relevant_experience_years=None,
        employment_history=employment_history,
        experience_source=experience_source,
        education=education,
        certifications=certifications,
        projects=projects,
        summary=summary,
        file_hash=calculate_file_hash(resume_text),
    )