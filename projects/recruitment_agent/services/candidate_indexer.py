
"""Index candidate resumes into SQLite and a dedicated ChromaDB collection."""

import hashlib
import json
from pathlib import Path

from projects.recruitment_agent.integrations.filesystem_adapter import (
    FileSystemAdapter,
)
from projects.recruitment_agent.services.candidate_registry import (
    CandidateRegistry,
)
from projects.recruitment_agent.services.profile_extractor import (
    extract_basic_profile,
)
from projects.recruitment_agent.services.resume_chunker import (
    ResumeChunker,
)
from projects.production_rag.src.vector_store import VectorStore


PROJECT_ROOT = Path(__file__).resolve().parents[3]

CANDIDATE_CHUNKS_PATH = (
    PROJECT_ROOT
    / "projects"
    / "recruitment_agent"
    / "data"
    / "processed"
    / "candidate_chunks.json"
)

CANDIDATE_COLLECTION = "candidate_resumes"


class CandidateIndexer:
    """Coordinates resume extraction, persistence and vector indexing."""

    def __init__(
        self,
        filesystem=None,
        registry=None,
        chunker=None,
        vector_store_class=None,
    ):
        self.filesystem = filesystem or FileSystemAdapter()
        self.registry = registry or CandidateRegistry()
        self.chunker = chunker or ResumeChunker()
        self.vector_store_class = vector_store_class or VectorStore

    @staticmethod
    def _make_document_id(candidate_id, filename):
        """Generate a stable document ID."""

        value = f"{candidate_id}:{filename.casefold()}"

        return "DOC-" + hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()[:16]

    @staticmethod
    def _make_chunk_id(candidate_id, file_hash, chunk_index):
        """Generate a deterministic chunk ID."""

        value = f"{candidate_id}:{file_hash}:{chunk_index}"

        return "CHUNK-" + hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()[:20]

    def _load_resume_names(self):
        """List available resume files."""

        result = self.filesystem.list_resumes()

        if not result.get("success"):
            raise RuntimeError(
                f"Could not list resumes: {result.get('error')}"
            )

        files = result.get("data") or []

        return [
            item["name"]
            for item in files
            if isinstance(item, dict) and item.get("name")
        ]

    def _read_resume(self, filename):
        """Read resume text."""

        result = self.filesystem.read_resume(filename)

        if not result.get("success"):
            raise RuntimeError(
                f"Could not read {filename}: {result.get('error')}"
            )

        data = result.get("data") or {}
        content = data.get("content")

        if not content or not content.strip():
            raise ValueError(
                f"Resume is empty or has no extractable text: {filename}"
            )

        return content

    def _prepare_chunks(self, profile, resume_text, index_version):
        """Create chunks with metadata required by ChromaDB."""

        section_chunks = self.chunker.chunk_resume(resume_text)

        prepared = []

        for index, item in enumerate(section_chunks):
            prepared.append({
                "chunk_id": self._make_chunk_id(
                    profile.candidate_id,
                    profile.file_hash,
                    index,
                ),
                "candidate_id": profile.candidate_id,
                "content": item["content"],
                "section": item["section"],
                "source_file": profile.source_file,
                "chunk_index": index,
                "index_version": index_version,
                "metadata": {
                    "allowed_roles": ["admin"],
                },
            })

        return prepared

    @staticmethod
    def _get_candidate_vector_ids(vector_store, candidate_id):
        """Return existing Chroma vector IDs for one candidate."""

        result = vector_store.collection.get(
            where={"candidate_id": candidate_id},
            include=[],
        )

        return result.get("ids") or []

    def _candidate_vectors_exist(self, vector_store, candidate_id):
        return bool(
            self._get_candidate_vector_ids(
                vector_store,
                candidate_id,
            )
        )

    def run(self):
        """Index resumes and repair incomplete indexing attempts."""

        filenames = self._load_resume_names()

        summary = {
            "total_resumes": len(filenames),
            "indexed": 0,
            "skipped": 0,
            "profiles_refreshed": 0,
            "failed": 0,
            "total_chunks": 0,
            "errors": [],
        }

        vector_store = self.vector_store_class(
            collection_name=CANDIDATE_COLLECTION,
            chunks_path=CANDIDATE_CHUNKS_PATH,
        )

        all_chunks = []
        pending_updates = []

        # STEP 1: Read resumes and prepare candidate profiles/chunks.

        for filename in filenames:
            try:
                resume_text = self._read_resume(filename)

                profile = extract_basic_profile(
                    filename=filename,
                    resume_text=resume_text,
                )

                document_id = self._make_document_id(
                    profile.candidate_id,
                    filename,
                )

                previous_document = self.registry.get_document(
                    document_id
                )

                previous_hash = (
                    previous_document.get("file_hash")
                    if previous_document
                    else None
                )

                previous_version = (
                    previous_document.get("index_version") or 1
                    if previous_document
                    else 0
                )

                content_unchanged = (
                    previous_hash == profile.file_hash
                )

                vectors_exist = self._candidate_vectors_exist(
                    vector_store,
                    profile.candidate_id,
                )

                if content_unchanged and vectors_exist:
                    print(
                        f"SKIPPED: {filename} - "
                        "resume and vectors already indexed"
                    )

                    # Refresh the SQLite profile even when vectors
                    # are unchanged. This updates newly added fields
                    # such as projects without rebuilding embeddings.
                    self.registry.upsert_candidate(profile)

                    summary["profiles_refreshed"] += 1

                    chunks = self._prepare_chunks(
                        profile,
                        resume_text,
                        previous_version,
                    )

                    all_chunks.extend(chunks)
                    summary["skipped"] += 1
                    continue

                if content_unchanged and not vectors_exist:
                    print(
                        f"REPAIRING: {filename} - "
                        "SQLite record exists but Chroma vectors are missing"
                    )
                else:
                    print(f"INDEXING: {filename}")

                index_version = (
                    previous_version + 1
                    if previous_document
                    else 1
                )

                chunks = self._prepare_chunks(
                    profile,
                    resume_text,
                    index_version,
                )

                all_chunks.extend(chunks)

                pending_updates.append({
                    "profile": profile,
                    "document_id": document_id,
                    "index_version": index_version,
                    "chunks": chunks,
                })

            except Exception as error:
                summary["failed"] += 1

                summary["errors"].append({
                    "filename": filename,
                    "error": str(error),
                })

                print(f"FAILED: {filename} - {error}")

        # STEP 2: Save complete candidate chunk JSON.

        CANDIDATE_CHUNKS_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with open(
            CANDIDATE_CHUNKS_PATH,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                all_chunks,
                file,
                indent=2,
                ensure_ascii=False,
            )

        summary["total_chunks"] = len(all_chunks)

        # STEP 3: Store pending vectors in ChromaDB.

        for item in pending_updates:
            profile = item["profile"]
            candidate_id = profile.candidate_id

            try:
                # Remove old vectors for this candidate.
                vector_store.collection.delete(
                    where={"candidate_id": candidate_id}
                )

                # Insert the new vectors.
                if item["chunks"]:
                    vector_store.add_documents(item["chunks"])

                # Verify storage before updating SQLite.
                stored_ids = self._get_candidate_vector_ids(
                    vector_store,
                    candidate_id,
                )

                if item["chunks"] and not stored_ids:
                    raise RuntimeError(
                        "ChromaDB returned no vectors after insertion."
                    )

                if len(stored_ids) != len(item["chunks"]):
                    raise RuntimeError(
                        "ChromaDB vector count does not match "
                        "the number of prepared chunks. "
                        f"Expected {len(item['chunks'])}, "
                        f"found {len(stored_ids)}."
                    )

                self.registry.upsert_candidate(profile)

                self.registry.upsert_document(
                    document_id=item["document_id"],
                    candidate_id=candidate_id,
                    source_file=profile.source_file,
                    file_type=profile.file_type,
                    file_hash=profile.file_hash,
                    index_version=item["index_version"],
                )

                summary["indexed"] += 1

                print(
                    f"SUCCESS: {profile.source_file} - "
                    f"{len(item['chunks'])} chunks stored"
                )

            except Exception as error:
                summary["failed"] += 1

                summary["errors"].append({
                    "filename": profile.source_file,
                    "error": str(error),
                })

                print(
                    f"INDEXING FAILED: {profile.source_file} - {error}"
                )

        # STEP 4: Final verification.

        summary["chroma_collection_count"] = (
            vector_store.collection.count()
        )

        summary["candidate_chunks_file"] = str(
            CANDIDATE_CHUNKS_PATH
        )

        return summary


def main():
    """Run candidate indexing from the command line."""

    indexer = CandidateIndexer()
    result = indexer.run()

    print("\n========== CANDIDATE INDEXING SUMMARY ==========")
    print(f"Total resumes     : {result['total_resumes']}")
    print(f"Indexed           : {result['indexed']}")
    print(f"Skipped           : {result['skipped']}")
    print(f"Profiles refreshed: {result['profiles_refreshed']}")
    print(f"Failed            : {result['failed']}")
    print(f"Total chunks      : {result['total_chunks']}")
    print(
        "Chroma vectors    : "
        f"{result.get('chroma_collection_count', 0)}"
    )

    if result["errors"]:
        print("\nErrors:")

        for item in result["errors"]:
            print(
                f"- {item['filename']}: {item['error']}"
            )

    print("\nCandidate chunk file:")
    print(result["candidate_chunks_file"])


if __name__ == "__main__":
    main()
