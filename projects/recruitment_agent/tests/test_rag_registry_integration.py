
from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry
)
from projects.recruitment_agent.integrations.rag_adapter import (
    RAGAdapter
)


class MockSearchEngine:

    def __init__(self):
        self.last_search_args = None

    def search(self, **kwargs):
        self.last_search_args = kwargs

        return [
            {
                "chunk_id": "chunk_001",
                "content": "Python, FastAPI and backend development.",
                "metadata": {
                    "candidate_id": "CAND-001",
                    "section": "Experience",
                    "source_file": "aarav.pdf"
                },
                "semantic_score": 0.91,
                "bm25_score": 2.5,
                "rrf_score": 0.032
            },
            {
                "chunk_id": "chunk_002",
                "content": "React and frontend development.",
                "metadata": {
                    "candidate_id": "CAND-002",
                    "section": "Experience",
                    "source_file": "priya.pdf"
                }
            }
        ]


def test_registry_and_rag_adapter_work_together(tmp_path):

    registry = CandidateRegistry(
        db_path=tmp_path / "integration_test.db"
    )

    registry.add_candidate(
        "CAND-001",
        "Aarav Mehta"
    )

    registry.add_candidate(
        "CAND-002",
        "Priya Sharma"
    )

    registry.grant_candidate_access(
        candidate_id="CAND-001",
        user_id="recruiter-001"
    )

    mock_search = MockSearchEngine()

    adapter = RAGAdapter(
        registry=registry,
        search_engine=mock_search
    )

    result = adapter.search_candidates(
        query="Python backend developer",
        access_context={
            "user_id": "recruiter-001",
            "role": "recruiter"
        }
    )

    # Only the authorized candidate should be returned.
    assert result["success"] is True
    assert len(result["data"]) == 1

    assert (
        result["data"][0]["candidate_id"]
        == "CAND-001"
    )

    # Only authorized candidate IDs reach the search engine.
    assert mock_search.last_search_args["candidate_ids"] == [
        "CAND-001"
    ]
