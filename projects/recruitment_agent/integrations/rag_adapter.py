
"""Adapter connecting Recruitment Agent to Production RAG."""

from pathlib import Path

from projects.production_rag.src.hybrid_search import HybridSearch


CANDIDATE_CHUNKS_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "processed"
    / "candidate_chunks.json"
)


class RAGAdapter:
    """Provides authorized candidate resume retrieval."""

    def __init__(self, registry, search_engine=None):
        self.registry = registry

        # Use the candidate-specific chunk dataset for BM25.
        # Do not use the company-document chunks file here.
        self.search_engine = search_engine or HybridSearch(
            collection_name="candidate_resumes",
            chunks_path=CANDIDATE_CHUNKS_PATH
        )

    def _get_authorized_ids(self, access_context, filters=None):
        """Validate access context and return authorized candidate IDs."""

        if not isinstance(access_context, dict):
            return None, self._error(
                "INVALID_ACCESS_CONTEXT",
                "A valid authenticated access context is required."
            )

        user_id = access_context.get("user_id")
        user_role = access_context.get("role")

        if not user_id or not user_role:
            return None, self._error(
                "INVALID_ACCESS_CONTEXT",
                "Authenticated user ID and role are required."
            )

        if filters is not None and not isinstance(filters, dict):
            return None, self._error(
                "INVALID_FILTERS",
                "Filters must be provided as a dictionary."
            )

        filters = filters or {}

        authorized_ids = self.registry.get_authorized_candidate_ids(
            user_id=user_id,
            user_role=user_role,
            requisition_id=filters.get("requisition_id")
        )

        return set(authorized_ids or []), None

    @staticmethod
    def _validate_candidate_ids(candidate_ids):
        """Validate an optional candidate ID selection."""

        if candidate_ids is None:
            return None

        if (
            not isinstance(candidate_ids, (list, tuple, set))
            or any(
                not isinstance(cid, str) or not cid.strip()
                for cid in candidate_ids
            )
        ):
            return "candidate_ids must be a list, tuple, or set of non-empty strings."

        return None

    @staticmethod
    def _validate_sections(sections):
        """Validate an optional list of resume sections."""

        if sections is None:
            return None

        if (
            not isinstance(sections, (list, tuple, set))
            or any(
                not isinstance(section, str) or not section.strip()
                for section in sections
            )
        ):
            return (
                "sections must be a list, tuple, or set "
                "of non-empty strings."
            )

        return None

    def search_candidates(
        self,
        query,
        access_context,
        filters=None,
        top_k=10,
        candidate_ids=None,
        sections=None
    ):
        """
        Perform query-specific hybrid search.

        Retrieval is restricted to candidates who:
        1. Are authorized for the current user.
        2. Are included in candidate_ids, when supplied.
        3. Have evidence in the requested sections, when supplied.
        """

        if not isinstance(query, str) or not query.strip():
            return self._error(
                "INVALID_QUERY",
                "Search query cannot be empty."
            )

        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
            return self._error(
                "INVALID_TOP_K",
                "top_k must be a positive integer."
            )

        candidate_error = self._validate_candidate_ids(candidate_ids)

        if candidate_error:
            return self._error(
                "INVALID_CANDIDATE_IDS",
                candidate_error
            )

        sections_error = self._validate_sections(sections)

        if sections_error:
            return self._error(
                "INVALID_SECTIONS",
                sections_error
            )

        # An explicitly empty selection means no candidates.
        if candidate_ids is not None and not candidate_ids:
            return self._success([])

        # An explicitly empty section selection means no evidence.
        if sections is not None and not sections:
            return self._success([])

        authorized_ids, error = self._get_authorized_ids(
            access_context,
            filters
        )

        if error:
            return error

        if not authorized_ids:
            return self._success([])

        # Intersect selected IDs with authorized IDs.
        # This prevents Round 2 from bypassing permissions.
        scoped_ids = authorized_ids

        if candidate_ids is not None:
            scoped_ids = authorized_ids.intersection(candidate_ids)

        if not scoped_ids:
            return self._success([])

        filters = filters or {}
        user_role = access_context["role"]

        results = self.search_engine.search(
            query=query,
            user_role=user_role,
            top_k=top_k,
            candidate_ids=sorted(scoped_ids),
            requisition_id=filters.get("requisition_id"),
            sections=list(sections) if sections is not None else None
        )

        evidence = []

        for result in results:
            metadata = result.get("metadata", {})
            candidate_id = metadata.get("candidate_id")

            # Defense-in-depth authorization and selection check.
            if candidate_id not in scoped_ids:
                continue

            section = metadata.get("section", "general")

            # Defense-in-depth section check.
            if sections is not None:
                allowed_sections = {
                    item.lower() for item in sections
                }

                if section.lower() not in allowed_sections:
                    continue

            evidence.append(
                self._format_evidence(result, metadata)
            )

        return self._success(evidence)

    def get_all_candidate_evidence(
        self,
        access_context,
        filters=None,
        candidate_ids=None,
        sections=None
    ):
        """
        Retrieve all indexed resume chunks within the requested scope.

        Optional candidate_ids restrict retrieval to selected candidates.
        Optional sections restrict retrieval to selected resume sections.

        Authorization is applied:
        1. Before querying ChromaDB using authorized candidate IDs.
        2. In ChromaDB using allowed_roles.
        3. Again after retrieval in Python.
        """

        candidate_error = self._validate_candidate_ids(candidate_ids)

        if candidate_error:
            return self._error(
                "INVALID_CANDIDATE_IDS",
                candidate_error
            )

        sections_error = self._validate_sections(sections)

        if sections_error:
            return self._error(
                "INVALID_SECTIONS",
                sections_error
            )

        if candidate_ids is not None and not candidate_ids:
            return self._success([])

        if sections is not None and not sections:
            return self._success([])

        authorized_ids, error = self._get_authorized_ids(
            access_context,
            filters
        )

        if error:
            return error

        if not authorized_ids:
            return self._success([])

        # Intersect requested IDs with authorized IDs.
        scoped_ids = authorized_ids

        if candidate_ids is not None:
            scoped_ids = authorized_ids.intersection(candidate_ids)

        if not scoped_ids:
            return self._success([])

        filters = filters or {}
        user_role = access_context["role"]
        requisition_id = filters.get("requisition_id")

        # ChromaDB metadata filters.
        where_conditions = [
            {
                "candidate_id": {
                    "$in": sorted(scoped_ids)
                }
            },
            {
                "allowed_roles": {
                    "$contains": user_role
                }
            }
        ]

        if requisition_id:
            where_conditions.append({
                "allowed_requisition_ids": {
                    "$contains": requisition_id
                }
            })

        if sections is not None:
            normalized_sections = sorted({
                section.lower() for section in sections
            })

            where_conditions.append({
                "section": {
                    "$in": normalized_sections
                }
            })

        where_filter = (
            where_conditions[0]
            if len(where_conditions) == 1
            else {"$and": where_conditions}
        )

        collection = self.search_engine.vector_store.collection

        results = collection.get(
            where=where_filter,
            include=["documents", "metadatas"]
        )

        evidence = []

        ids = results.get("ids", [])
        documents = results.get("documents") or []
        metadatas = results.get("metadatas") or []

        allowed_sections = (
            {section.lower() for section in sections}
            if sections is not None
            else None
        )

        for index, chunk_id in enumerate(ids):
            metadata = metadatas[index] or {}
            candidate_id = metadata.get("candidate_id")

            # Verify candidate-level authorization again.
            if candidate_id not in scoped_ids:
                continue

            # Verify role authorization again.
            allowed_roles = metadata.get("allowed_roles", [])

            if user_role not in allowed_roles:
                continue

            # Verify requisition restriction again.
            if requisition_id:
                allowed_requisitions = metadata.get(
                    "allowed_requisition_ids",
                    []
                )

                if requisition_id not in allowed_requisitions:
                    continue

            section = metadata.get("section", "general")

            # Verify section restriction again.
            if (
                allowed_sections is not None
                and section.lower() not in allowed_sections
            ):
                continue

            evidence.append({
                "candidate_id": candidate_id,
                "chunk_id": chunk_id,
                "content": documents[index] or "",
                "section": section,
                "source_file": metadata.get("source_file"),
                "semantic_score": None,
                "bm25_score": None,
                "rrf_score": None
            })

        return self._success(evidence)

    @staticmethod
    def _format_evidence(result, metadata):
        """Convert a hybrid search result into a standard evidence record."""

        return {
            "candidate_id": metadata.get("candidate_id"),
            "chunk_id": result.get("chunk_id"),
            "content": result.get("content", ""),
            "section": metadata.get("section", "general"),
            "source_file": metadata.get("source_file"),
            "semantic_score": result.get("semantic_score"),
            "bm25_score": result.get("bm25_score"),
            "rrf_score": result.get("rrf_score")
        }

    @staticmethod
    def _success(data):
        return {
            "success": True,
            "data": data,
            "error": None
        }

    @staticmethod
    def _error(code, message):
        return {
            "success": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
                "retryable": False
            }
        }
