import json
import re
from pathlib import Path

import chromadb
from rank_bm25 import BM25Okapi

try:
    from .config import (
        BASE_DIR,
        CHROMA_DB_PATH,
        CHROMA_COLLECTION_NAME
    )
    from .embedding_model import get_embedding_model

except ImportError:
    from src.config import (
        BASE_DIR,
        CHROMA_DB_PATH,
        CHROMA_COLLECTION_NAME
    )
    from src.embedding_model import get_embedding_model


CHUNKS_PATH = (
    BASE_DIR / "data" / "processed" / "document_chunks.json"
)


class VectorStore:

    def __init__(
        self,
        collection_name=None,
        chunks_path=None
    ):
        # Use existing company configuration by default.
        self.collection_name = (
            collection_name or CHROMA_COLLECTION_NAME
        )

        self.chunks_path = Path(
            chunks_path or CHUNKS_PATH
        )

        # Connect to persistent ChromaDB.
        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DB_PATH)
        )

        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )

        # Reuse the shared embedding model.
        self.embedding_model = get_embedding_model()

        # Load chunks for BM25 keyword search.
        self.chunks = []

        if self.chunks_path.exists():
            with open(
                self.chunks_path,
                "r",
                encoding="utf-8"
            ) as file:
                self.chunks = json.load(file)

        self.chunks_by_id = {
            chunk["chunk_id"]: chunk
            for chunk in self.chunks
        }

        # Cache BM25 indexes using their access filters.
        self._bm25_by_role = {}

    @staticmethod
    def tokenize(text):
        return re.findall(r"\b\w+\b", text.lower())

    def _build_bm25_index(self):
        tokenized_documents = [
            self.tokenize(chunk["content"])
            for chunk in self.chunks
        ]

        return BM25Okapi(tokenized_documents)

    
    def add_documents(self, chunks):

        if not chunks:
            print("No chunks provided. Nothing to store.")
            return

        texts = [
            chunk["content"]
            for chunk in chunks
        ]

        embeddings = self.embedding_model.generate_embeddings(
            texts
        )

        ids = [
            chunk["chunk_id"]
            for chunk in chunks
        ]

        metadatas = []

        for chunk in chunks:

            chunk_metadata = chunk.get("metadata", {})

            metadata = {
                "allowed_roles": chunk_metadata.get(
                    "allowed_roles",
                    ["admin"]
                )
            }

            if getattr(self, "collection_name", CHROMA_COLLECTION_NAME) == "candidate_resumes":

                metadata.update({
                    "candidate_id": chunk.get(
                        "candidate_id", ""
                    ),
                    "section": chunk.get(
                        "section", "general"
                    ),
                    "source_file": chunk.get(
                        "source_file", ""
                    ),
                    "chunk_index": int(
                        chunk.get("chunk_index", 0)
                    ),
                    "index_version": int(
                        chunk.get("index_version", 1)
                    )
                })

                # ChromaDB does not accept empty metadata lists.
                # Add optional authorization fields only when non-empty.

                allowed_user_ids = chunk_metadata.get(
                    "allowed_user_ids"
                )

                if allowed_user_ids:
                    metadata["allowed_user_ids"] = allowed_user_ids

                allowed_requisition_ids = chunk_metadata.get(
                    "allowed_requisition_ids"
                )

                if allowed_requisition_ids:
                    metadata["allowed_requisition_ids"] = (
                        allowed_requisition_ids
                    )

            else:

                metadata.update({
                    "doc_id": chunk["doc_id"],
                    "title": chunk["title"],
                    "heading_path": chunk["heading_path"],
                    "version": chunk_metadata.get(
                        "version", ""
                    ),
                    "status": chunk_metadata.get(
                        "status", ""
                    ),
                    "department": chunk_metadata.get(
                        "department", "Restricted"
                    ),
                    "sensitivity": chunk_metadata.get(
                        "sensitivity", "restricted"
                    ),
                    "last_updated": chunk_metadata.get(
                        "last_updated", "unknown"
                    )
                })

            metadatas.append(metadata)

        self.collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings.tolist(),
            metadatas=metadatas
        )

        # Clear cached keyword indexes after updating documents.
        self._bm25_by_role.clear()

        print(
            f"Successfully stored {len(chunks)} chunks "
            f"in '{self.collection_name}'!"
        )

    def get_collection_count(self):
        return self.collection.count()

    # --------------------------------------------------
    # SEMANTIC SEARCH
    # --------------------------------------------------

    def semantic_search(
        self,
        query,
        user_role,
        top_k=5,
        candidate_ids=None,
        requisition_id=None,
        sections=None
    ):

        # An explicitly empty section selection means no evidence is requested.
        if self.collection_name == "candidate_resumes" and sections is not None:
            if not sections:
                return []
            sections = list(sections)

        query_embedding = (
            self.embedding_model.generate_single_embedding(
                query
            )
        )

        candidate_k = min(
            top_k * 3,
            self.collection.count()
        )

        if candidate_k == 0:
            return []

        where_conditions = [
            {
                "allowed_roles": {
                    "$contains": user_role
                }
            }
        ]

        # Additional filters apply only to candidate resumes.
        if self.collection_name == "candidate_resumes":

            if candidate_ids:
                where_conditions.append({
                    "candidate_id": {
                        "$in": candidate_ids
                    }
                })

            if requisition_id:
                where_conditions.append({
                    "allowed_requisition_ids": {
                        "$contains": requisition_id
                    }
                })

            if sections is not None:
                where_conditions.append({
                    "section": {
                        "$in": sections
                    }
                })

        where_filter = (
            where_conditions[0]
            if len(where_conditions) == 1
            else {
                "$and": where_conditions
            }
        )

        results = self.collection.query(
            query_embeddings=query_embedding.tolist(),
            n_results=candidate_k,
            where=where_filter
        )

        search_results = []

        for i in range(len(results["ids"][0])):

            metadata = results["metadatas"][0][i]

            search_results.append({
                "chunk_id": results["ids"][0][i],
                "content": results["documents"][0][i],
                "metadata": metadata,
                "distance": results["distances"][0][i],
                "semantic_score": round(
                    1 - results["distances"][0][i],
                    4
                )
            })

        return search_results

    # --------------------------------------------------
    # KEYWORD SEARCH (BM25)
    # --------------------------------------------------

    def keyword_search(
        self,
        query,
        user_role,
        top_k=5,
        candidate_ids=None,
        requisition_id=None,
        sections=None
    ):

        # An explicitly empty section selection means no evidence is requested.
        if self.collection_name == "candidate_resumes" and sections is not None:
            if not sections:
                return []
            sections = list(sections)

        query_tokens = self.tokenize(query)

        if not query_tokens:
            return []

        authorized_indices = []

        # Apply authorization and candidate filters first.
        for index, chunk in enumerate(self.chunks):

            metadata = chunk.get("metadata", {})

            if user_role not in metadata.get(
                "allowed_roles",
                ["admin"]
            ):
                continue

            if self.collection_name == "candidate_resumes":

                candidate_id = chunk.get("candidate_id")

                if (
                    candidate_ids
                    and candidate_id not in candidate_ids
                ):
                    continue

                allowed_requisitions = metadata.get(
                    "allowed_requisition_ids",
                    []
                )

                if (
                    requisition_id
                    and requisition_id not in allowed_requisitions
                ):
                    continue

                if sections is not None:
                    chunk_section = chunk.get("section", "General")
                    allowed_sections = {
                        section.lower() for section in sections
                    }
                    if chunk_section.lower() not in allowed_sections:
                        continue

            authorized_indices.append(index)

        if not authorized_indices:
            return []

        # Cache key includes the complete retrieval scope.
        cache_key = (
            user_role,
            tuple(sorted(candidate_ids or [])),
            requisition_id,
            tuple(sorted(section.lower() for section in sections))
            if sections is not None else None
        )

        if cache_key not in self._bm25_by_role:

            authorized_corpus = [
                self.tokenize(
                    self.chunks[index]["content"]
                )
                for index in authorized_indices
            ]

            self._bm25_by_role[cache_key] = (
                authorized_indices,
                BM25Okapi(authorized_corpus)
            )

        cached_indices, authorized_bm25 = (
            self._bm25_by_role[cache_key]
        )

        scores = authorized_bm25.get_scores(
            query_tokens
        )

        ranked_results = sorted(
            zip(cached_indices, scores),
            key=lambda item: item[1],
            reverse=True
        )

        search_results = []

        for index, score in ranked_results:

            if score <= 0:
                continue

            chunk = self.chunks[index]

            if self.collection_name == "candidate_resumes":

                result_metadata = {
                    **chunk.get("metadata", {}),
                    "candidate_id": chunk.get(
                        "candidate_id"
                    ),
                    "section": chunk.get(
                        "section", "General"
                    ),
                    "source_file": chunk.get(
                        "source_file", ""
                    ),
                    "chunk_index": chunk.get(
                        "chunk_index", 0
                    )
                }

            else:

                result_metadata = {
                    **chunk["metadata"],
                    "heading_path": chunk["heading_path"]
                }

            search_results.append({
                "chunk_id": chunk["chunk_id"],
                "content": chunk["content"],
                "metadata": result_metadata,
                "bm25_score": round(
                    float(score),
                    4
                )
            })

            if len(search_results) >= top_k * 3:
                break

        return search_results

    # --------------------------------------------------
    # HYBRID SEARCH (RECIPROCAL RANK FUSION)
    # --------------------------------------------------

    def hybrid_search(
        self,
        query,
        user_role,
        top_k=5,
        candidate_ids=None,
        requisition_id=None,
        sections=None
    ):

        semantic_results = self.semantic_search(
            query=query,
            user_role=user_role,
            top_k=top_k,
            candidate_ids=candidate_ids,
            requisition_id=requisition_id,
            sections=sections
        )

        keyword_results = self.keyword_search(
            query=query,
            user_role=user_role,
            top_k=top_k,
            candidate_ids=candidate_ids,
            requisition_id=requisition_id,
            sections=sections
        )

        rrf_scores = {}
        result_lookup = {}

        rrf_constant = 60

        # Combine semantic rankings.
        for rank, result in enumerate(
            semantic_results,
            start=1
        ):

            chunk_id = result["chunk_id"]

            rrf_scores[chunk_id] = (
                rrf_scores.get(chunk_id, 0)
                + 1 / (rrf_constant + rank)
            )

            result_lookup[chunk_id] = {
                **result,
                "semantic_rank": rank
            }

        # Combine keyword rankings.
        for rank, result in enumerate(
            keyword_results,
            start=1
        ):

            chunk_id = result["chunk_id"]

            rrf_scores[chunk_id] = (
                rrf_scores.get(chunk_id, 0)
                + 1 / (rrf_constant + rank)
            )

            if chunk_id in result_lookup:

                result_lookup[chunk_id]["bm25_score"] = (
                    result["bm25_score"]
                )

                result_lookup[chunk_id]["keyword_rank"] = rank

            else:

                result_lookup[chunk_id] = {
                    **result,
                    "keyword_rank": rank
                }

        ranked_ids = sorted(
            rrf_scores,
            key=rrf_scores.get,
            reverse=True
        )

        hybrid_results = []

        for chunk_id in ranked_ids[:top_k]:

            result = result_lookup[chunk_id]

            hybrid_results.append({
                **result,
                "rrf_score": round(
                    rrf_scores[chunk_id],
                    6
                )
            })

        return hybrid_results
