
from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry
)
from projects.recruitment_agent.integrations.rag_adapter import (
    RAGAdapter
)


def main():
    registry = CandidateRegistry()
    adapter = RAGAdapter(registry)

    # These credentials must match grant_test_recruiter_access.py.
    access_context = {
        "user_id": "recruiter_001",
        "role": "admin"
    }

    print("\n========== ACCESS VALIDATION ==========")

    authorized_ids = registry.get_authorized_candidate_ids(
        user_id=access_context["user_id"],
        user_role=access_context["role"]
    )

    print("User ID:", access_context["user_id"])
    print("Role:", access_context["role"])
    print("Authorized candidates:", len(authorized_ids))

    # Never report success when no candidates are authorized.
    if not authorized_ids:
        raise RuntimeError(
            "No authorized candidates found. "
            "Check the registry database and access-grant script."
        )

    result = adapter.get_all_candidate_evidence(
        access_context=access_context
    )

    if not result["success"]:
        raise RuntimeError(
            f"Retrieval failed: {result['error']}"
        )

    evidence = result["data"]

    retrieved_candidate_ids = {
        item["candidate_id"]
        for item in evidence
    }

    missing_ids = set(authorized_ids) - retrieved_candidate_ids
    unauthorized_ids = retrieved_candidate_ids - set(authorized_ids)

    print("\n========== FULL CANDIDATE RETRIEVAL ==========")
    print("Authorized candidates :", len(authorized_ids))
    print("Retrieved candidates  :", len(retrieved_candidate_ids))
    print("Retrieved chunks      :", len(evidence))
    print("Authorized but missing:", len(missing_ids))
    print("Unauthorized returned :", len(unauthorized_ids))

    print("\nCandidate-wise chunk counts:")

    for candidate_id in sorted(retrieved_candidate_ids):
        count = sum(
            1
            for item in evidence
            if item["candidate_id"] == candidate_id
        )
        print(f"{candidate_id}: {count} chunks")

    print("\n========== FINAL VALIDATION ==========")

    if unauthorized_ids:
        raise AssertionError(
            f"Unauthorized candidates returned: {unauthorized_ids}"
        )

    if missing_ids:
        raise AssertionError(
            f"Authorized candidates missing from retrieval: {missing_ids}"
        )

    print("SUCCESS: All authorized candidates were retrieved.")
    print("SUCCESS: No unauthorized candidates were returned.")


if __name__ == "__main__":
    main()
