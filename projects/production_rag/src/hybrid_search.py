
try:
    from .vector_store import VectorStore
except ImportError:
    from src.vector_store import VectorStore


class HybridSearch:
    """
    Combines semantic and BM25 keyword retrieval
    using Reciprocal Rank Fusion (RRF).
    """

    def __init__(
        self,
        collection_name=None,
        chunks_path=None,
        vector_store=None
    ):
        self.vector_store = vector_store or VectorStore(
            collection_name=collection_name,
            chunks_path=chunks_path
        )

    def search(
        self,
        query,
        user_role,
        top_k=5,
        rrf_constant=60,
        candidate_ids=None,
        requisition_id=None,
        sections=None
    ):
        """
        Perform hybrid search using semantic and
        keyword retrieval followed by RRF ranking.

        Optional sections restrict retrieval to selected
        resume sections. None means all sections.
        """

        semantic_results = self.vector_store.semantic_search(
            query=query,
            user_role=user_role,
            top_k=top_k,
            candidate_ids=candidate_ids,
            requisition_id=requisition_id,
            sections=sections
        )

        keyword_results = self.vector_store.keyword_search(
            query=query,
            user_role=user_role,
            top_k=top_k,
            candidate_ids=candidate_ids,
            requisition_id=requisition_id,
            sections=sections
        )

        combined_results = {}

        # Add semantic rankings.
        for rank, result in enumerate(semantic_results, start=1):
            chunk_id = result["chunk_id"]

            combined_results[chunk_id] = {
                **result,
                "semantic_rank": rank,
                "keyword_rank": None,
                "rrf_score": 1 / (rrf_constant + rank)
            }

        # Add keyword rankings.
        for rank, result in enumerate(keyword_results, start=1):
            chunk_id = result["chunk_id"]

            if chunk_id in combined_results:
                combined_results[chunk_id]["keyword_rank"] = rank
                combined_results[chunk_id]["rrf_score"] += (
                    1 / (rrf_constant + rank)
                )
                combined_results[chunk_id]["bm25_score"] = (
                    result["bm25_score"]
                )
            else:
                combined_results[chunk_id] = {
                    **result,
                    "semantic_rank": None,
                    "keyword_rank": rank,
                    "rrf_score": 1 / (rrf_constant + rank)
                }

        ranked_results = sorted(
            combined_results.values(),
            key=lambda item: item["rrf_score"],
            reverse=True
        )

        return ranked_results[:top_k]
