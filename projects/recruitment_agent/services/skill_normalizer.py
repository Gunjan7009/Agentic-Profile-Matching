
"""Normalize skills split across resume lines during text extraction."""

import re


KNOWN_LINE_BREAKS = [
    (r"\bA\s*/\s*B\s+Testing\b", "A/B Testing"),
    (r"\bSmoke\s+Testing\b", "Smoke Testing"),
    (r"\bReact\s+Testing\s+Library\b", "React Testing Library"),
]


def _strip_bullet(line: str) -> str:
    """Remove leading bullet characters."""

    return re.sub(
        r"^[\s•●▪◦*\-–—]+",
        "",
        line,
    ).strip()


def normalize_skill_text(text: str) -> str:
    """
    Normalize skill text extracted from resumes.

    Handles:
    - Compound skills split across lines.
    - Skills split inside parentheses.
    - Duplicate commas and inconsistent whitespace.
    - Common bullet characters.
    """

    if not text or not text.strip():
        return ""

    lines = [
        _strip_bullet(line)
        for line in text.splitlines()
        if line.strip()
    ]

    normalized_lines = []
    current = ""

    for line in lines:

        if not current:
            current = line
            continue

        needs_continuation = (
            current.rstrip().endswith("/")
            or current.count("(") > current.count(")")
        )

        known_continuation = (
            current.casefold().endswith("smoke")
            and line.casefold() == "testing"
        ) or (
            current.casefold().endswith("react testing")
            and line.casefold() == "library"
        )

        if needs_continuation:

            separator = (
                " "
                if current.rstrip().endswith("/")
                else ", "
            )

            current = current.rstrip() + separator + line
            continue

        if known_continuation:
            current = current.rstrip() + " " + line
            continue

        normalized_lines.append(current)
        current = line

    if current:
        normalized_lines.append(current)

    result = "\n".join(normalized_lines)

    # Normalize A/B Testing.
    result = re.sub(
        r"\bA\s*/\s*B\s+Testing\b",
        "A/B Testing",
        result,
        flags=re.IGNORECASE,
    )

    # Normalize known compound skill names.
    for pattern, replacement in KNOWN_LINE_BREAKS:
        result = re.sub(
            pattern,
            replacement,
            result,
            flags=re.IGNORECASE,
        )

    # Remove duplicate commas, including commas separated by spaces.
    result = re.sub(r",\s*,+", ",", result)

    # Ensure one space after commas.
    result = re.sub(r",\s*", ", ", result)

    # Remove spaces before commas.
    result = re.sub(r"\s+,", ",", result)

    # Normalize repeated whitespace.
    result = re.sub(r"[ \t]+", " ", result)

    return result.strip()
