
from projects.recruitment_agent.services.profile_extractor import (
    extract_skills,
)

from projects.recruitment_agent.services.skill_normalizer import (
    normalize_skill_text,
)


def test_a_b_testing_split_across_lines():
    text = "Google Analytics 4\nA/\nB Testing\nBrand Positioning"

    result = normalize_skill_text(text)

    assert "A/B Testing" in result


def test_smoke_testing_split_across_lines():
    text = "Regression Testing\nSmoke\nTesting\nJira"

    result = extract_skills({"skills": text})

    assert "Smoke Testing" in result
    assert "Smoke" not in result


def test_react_testing_library_split_across_lines():
    text = "React Testing\nLibrary\nJest"

    result = extract_skills({"skills": text})

    assert "React Testing Library" in result
    assert "React Testing" not in result


def test_parenthesized_skills_remain_together():
    text = (
        "SQL (PostgreSQL, Snowflake, BigQuery)\n"
        "Python (Pandas\n"
        "NumPy\n"
        "scikit-learn)\n"
        "Tableau"
    )

    result = extract_skills({"skills": text})

    assert "SQL (PostgreSQL, Snowflake, BigQuery)" in result

    assert "Python (Pandas, NumPy, scikit-learn)" in result

    assert "Tableau" in result


def test_category_labels_are_removed():
    text = (
        "HR Strategy: Workforce Planning, Employee Relations\n"
        "Talent Ops: Full-Cycle Recruiting, Employer Branding"
    )

    result = extract_skills({"skills": text})

    assert "Workforce Planning" in result
    assert "Employee Relations" in result
    assert "Full-Cycle Recruiting" in result
    assert "Employer Branding" in result

    assert not any(
        skill.startswith("HR Strategy:")
        or skill.startswith("Talent Ops:")
        for skill in result
    )


def test_empty_skill_text():
    assert normalize_skill_text("") == ""
    assert extract_skills({"skills": ""}) == []



def test_duplicate_commas_are_removed():
    text = "Python (Pandas, NumPy,, scikit-learn)"

    result = extract_skills({"skills": text})

    assert result == [
        "Python (Pandas, NumPy, scikit-learn)"
    ]
