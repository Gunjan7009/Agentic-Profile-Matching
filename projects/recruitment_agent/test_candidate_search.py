
from projects.recruitment_agent.services.candidate_registry import CandidateRegistry
from projects.recruitment_agent.integrations.rag_adapter import RAGAdapter


def main():
    registry = CandidateRegistry()

    rag = RAGAdapter(registry=registry)

    access_context = {
        "user_id": "recruiter_001",
        "role": "admin"
    }

    result = rag.search_candidates(
        query="Python backend developer with FastAPI and Django experience",
        access_context=access_context,
        top_k=5
    )

    print("\n========== CANDIDATE SEARCH TEST ==========")
    print("Success:", result.get("success"))

    data = result.get("data", [])

    print("Results:", len(data))

    for index, item in enumerate(data, start=1):
        print(f"\n--- Result {index} ---")
        print("Candidate ID:", item.get("candidate_id"))
        print("Section:", item.get("section"))
        print("Source:", item.get("source_file"))
        print("Content:", item.get("content", "")[:300])


if __name__ == "__main__":
    main()
