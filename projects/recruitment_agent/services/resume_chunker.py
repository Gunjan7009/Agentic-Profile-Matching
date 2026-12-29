
"""Section-aware resume chunking service."""

import re


class ResumeChunker:
    """Splits resume text into meaningful sections and chunks."""

    SECTION_HEADINGS = {
        "summary": [
            "professional summary",
            "summary",
            "profile",
            "career objective",
            "objective",
            "professional profile",
        ],
        "skills": [
            "technical skills & security tools",
            "core competencies & hr tech",
            "technical skills",
            "core competencies",
            "skills and tools",
            "skills & tools",
            "skills hr tech",
            "skills & hr tech",
            "skills security tools",
            "skills & security tools",
            "key skills",
            "skills",
            "technical stack",
            "technology stack",
            "technologies",
            "tools and technologies",
        ],
        "experience": [
            "professional experience",
            "work experience",
            "employment history",
            "professional background",
            "career history",
            "work history",
            "experience",
        ],
        "projects": [
            "key projects",
            "personal projects",
            "selected projects",
            "projects",
            "project",
        ],
        "education": [
            "academic qualifications",
            "educational background",
            "education qualifications",
            "education & certifications",
            "education certifications",
            "education",
        ],
        "certifications": [
            "professional certifications",
            "certifications",
            "certificates",
            "licenses",
        ],
    }

    def __init__(self, max_chunk_size=1000, overlap=150):

        if max_chunk_size <= 0:
            raise ValueError("max_chunk_size must be positive.")

        if overlap < 0 or overlap >= max_chunk_size:
            raise ValueError(
                "Overlap must be non-negative and smaller than chunk size."
            )

        self.max_chunk_size = max_chunk_size
        self.overlap = overlap

        self.heading_lookup = {}

        for section, headings in self.SECTION_HEADINGS.items():
            for heading in headings:
                normalized = self._normalize_heading(heading)
                self.heading_lookup[normalized] = section

        self.heading_patterns = sorted(
            [
                heading
                for headings in self.SECTION_HEADINGS.values()
                for heading in headings
            ],
            key=len,
            reverse=True,
        )

        self.split_heading_prefixes = {
            "skills",
            "education",
        }

    @staticmethod
    def _normalize_heading(text):
        """Normalize heading text for comparison."""

        cleaned = re.sub(r"[^a-zA-Z ]", " ", text)
        return " ".join(cleaned.lower().split())

    @staticmethod
    def _clean_line(line):
        """Remove decorative separators from the start of a line."""

        return re.sub(
            r"^[\s\-=_*#|•]+",
            "",
            line
        ).strip()

    def _merge_split_heading_lines(self, lines):
        """Combine headings split across adjacent lines."""

        merged_lines = []
        i = 0

        while i < len(lines):

            current = self._clean_line(lines[i])

            if not current:
                i += 1
                continue

            current_normalized = self._normalize_heading(current)

            if (
                current_normalized in self.split_heading_prefixes
                and i + 1 < len(lines)
            ):

                next_line = self._clean_line(lines[i + 1])

                if next_line.startswith("&"):

                    combined = current + " " + next_line
                    combined_normalized = self._normalize_heading(
                        combined
                    )

                    if combined_normalized in self.heading_lookup:
                        merged_lines.append(combined)
                        i += 2
                        continue

            merged_lines.append(lines[i])
            i += 1

        return merged_lines

    def _detect_heading(self, line):
        """
        Detect section headings.

        A heading must either occupy the entire line or be followed
        by an explicit separator such as :, -, or |.

        This prevents ordinary sentences beginning with words like
        'experience' from being incorrectly treated as headings.
        """

        cleaned_line = self._clean_line(line)

        if not cleaned_line:
            return None

        lower_line = cleaned_line.casefold()

        for heading in self.heading_patterns:

            heading_lower = heading.casefold()

            if not lower_line.startswith(heading_lower):
                continue

            remaining = cleaned_line[len(heading):]

            # Exact heading on its own line.
            if not remaining.strip():
                section = self.heading_lookup.get(
                    self._normalize_heading(heading)
                )

                if section:
                    return section, ""

                continue

            # Only accept explicit heading separators.
            if remaining[0] not in ":|-–—":
                continue

            section = self.heading_lookup.get(
                self._normalize_heading(heading)
            )

            if not section:
                continue

            remaining_content = remaining.lstrip(
                " \t:-–—|"
            )

            remaining_content = remaining_content.strip(
                " \t-=_*#|"
            )

            return section, remaining_content.strip()

        return None

    def _split_long_text(self, text):
        """Split long text into chunks with overlap."""

        chunks = []
        start = 0

        while start < len(text):

            end = min(
                start + self.max_chunk_size,
                len(text)
            )

            if end < len(text):

                boundary = text.rfind(
                    " ",
                    start,
                    end
                )

                if boundary > start:
                    end = boundary

            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= len(text):
                break

            start = max(0, end - self.overlap)

        return chunks

    def chunk_resume(self, text):
        """Convert resume text into section-based chunks."""

        if not text or not text.strip():
            return []

        lines = text.splitlines()
        lines = self._merge_split_heading_lines(lines)

        sections = []
        current_section = "general"
        current_lines = []

        for line in lines:

            stripped_line = line.strip()

            if not stripped_line:
                continue

            detected = self._detect_heading(stripped_line)

            if detected:

                content = "\n".join(current_lines).strip()

                if content:
                    sections.append((
                        current_section,
                        content
                    ))

                current_section, remaining_content = detected
                current_lines = []

                if remaining_content:
                    current_lines.append(remaining_content)

            else:
                current_lines.append(stripped_line)

        content = "\n".join(current_lines).strip()

        if content:
            sections.append((
                current_section,
                content
            ))

        results = []

        for section, content in sections:

            chunks = self._split_long_text(content)

            for chunk in chunks:
                results.append({
                    "section": section,
                    "content": chunk,
                })

        return results
