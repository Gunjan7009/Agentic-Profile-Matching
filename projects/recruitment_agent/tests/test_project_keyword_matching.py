
import pytest

from projects.recruitment_agent.services.candidate_ranker import CandidateRanker


@pytest.mark.parametrize(
    "keyword, evidence, expected",
    [
        (
            "REST API",
            "Created REST endpoints for books and members.",
            True,
        ),
        (
            "REST API",
            "Developed RESTful services for an application.",
            True,
        ),
        (
            "Microservices",
            "Designed a microservice architecture.",
            True,
        ),
        (
            "Microservices",
            "Built multiple microservices.",
            True,
        ),
        (
            "Backend development",
            "Worked on backend services.",
            True,
        ),
        (
            "Backend development",
            "Performed server-side development.",
            True,
        ),
        (
            "REST API",
            "Created a responsive React user interface.",
            False,
        ),
        (
            "Microservices",
            "Created a customer churn dashboard.",
            False,
        ),
        (
            "Backend development",
            "Designed marketing campaigns.",
            False,
        ),
    ],
)
def test_project_keyword_alias_matching(
    keyword,
    evidence,
    expected,
):
    matched = CandidateRanker._match_project_keywords(
        [keyword],
        evidence,
    )

    assert (keyword in matched) is expected
