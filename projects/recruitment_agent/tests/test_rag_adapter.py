
from projects.recruitment_agent.integrations.rag_adapter import RAGAdapter


class MockRegistry:

    def get_authorized_candidate_ids(
        self,
        user_id,
        user_role,
        requisition_id=None
    ):
        return ["candidate_001", "candidate_002"]


class MockSearchEngine:

    def __init__(self, results=None):
        self.results = results or []
        self.last_search_args = None

    def search(self, **kwargs):
        self.last_search_args = kwargs
        return self.results


def test_empty_query_is_rejected():

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=MockSearchEngine()
    )

    result = adapter.search_candidates(
        query=" ",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        }
    )

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_QUERY"


def test_missing_access_context_is_rejected():

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=MockSearchEngine()
    )

    result = adapter.search_candidates(
        query="Python developer",
        access_context={}
    )

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_ACCESS_CONTEXT"


def test_only_authorized_candidates_are_returned():

    mock_results = [
        {
            "chunk_id": "chunk_001",
            "content": "Python and FastAPI experience",
            "metadata": {
                "candidate_id": "candidate_001",
                "section": "Experience",
                "source_file": "resume1.pdf"
            },
            "semantic_score": 0.91,
            "bm25_score": 2.5,
            "rrf_score": 0.032
        },
        {
            "chunk_id": "chunk_999",
            "content": "Unauthorized candidate evidence",
            "metadata": {
                "candidate_id": "candidate_999",
                "section": "Experience",
                "source_file": "resume999.pdf"
            }
        }
    ]

    mock_search = MockSearchEngine(mock_results)

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=mock_search
    )

    result = adapter.search_candidates(
        query="Python developer",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        }
    )

    assert result["success"] is True
    assert len(result["data"]) == 1
    assert result["data"][0]["candidate_id"] == "candidate_001"

    assert mock_search.last_search_args["candidate_ids"] == [
        "candidate_001",
        "candidate_002"
    ]


def test_no_authorized_candidates_returns_empty_result():

    class EmptyRegistry:

        def get_authorized_candidate_ids(self, **kwargs):
            return []

    adapter = RAGAdapter(
        registry=EmptyRegistry(),
        search_engine=MockSearchEngine()
    )

    result = adapter.search_candidates(
        query="Python developer",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        }
    )

    assert result["success"] is True
    assert result["data"] == []


def test_requisition_filter_is_passed_to_search():

    mock_search = MockSearchEngine()

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=mock_search
    )

    adapter.search_candidates(
        query="Backend developer",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        },
        filters={
            "requisition_id": "REQ-001"
        }
    )

    assert mock_search.last_search_args["requisition_id"] == "REQ-001"



def test_search_only_selected_authorized_candidates():

    mock_results = [
        {
            "chunk_id": "chunk_001",
            "content": "Python experience",
            "metadata": {
                "candidate_id": "candidate_001",
                "section": "Experience",
                "source_file": "resume1.pdf"
            }
        }
    ]

    mock_search = MockSearchEngine(mock_results)

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=mock_search
    )

    result = adapter.search_candidates(
        query="Python experience",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        },
        candidate_ids=["candidate_001", "candidate_999"]
    )

    assert result["success"] is True
    assert len(result["data"]) == 1

    # Unauthorized candidate must not reach the search engine.
    assert mock_search.last_search_args["candidate_ids"] == [
        "candidate_001"
    ]


def test_empty_candidate_selection_returns_empty_result():

    mock_search = MockSearchEngine()

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=mock_search
    )

    result = adapter.search_candidates(
        query="Python experience",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        },
        candidate_ids=[]
    )

    assert result["success"] is True
    assert result["data"] == []
    assert mock_search.last_search_args is None


def test_unauthorized_selected_candidates_return_empty_result():

    mock_search = MockSearchEngine()

    adapter = RAGAdapter(
        registry=MockRegistry(),
        search_engine=mock_search
    )

    result = adapter.search_candidates(
        query="Python experience",
        access_context={
            "user_id": "recruiter_001",
            "role": "recruiter"
        },
        candidate_ids=["candidate_999"]
    )

    assert result["success"] is True
    assert result["data"] == []
    assert mock_search.last_search_args is None
