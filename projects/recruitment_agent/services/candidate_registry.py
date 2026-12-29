
"""SQLite candidate registry and access-control service."""

import json
import sqlite3
from pathlib import Path


class CandidateRegistry:
    """Manages candidate records, documents and recruiter permissions."""

    def __init__(self, db_path=None):
        default_path = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "candidate_registry"
            / "candidate_registry.db"
        )

        self.db_path = Path(db_path or default_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize_database(self):
        """Create tables and safely migrate existing databases."""

        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS candidates (
                    candidate_id TEXT PRIMARY KEY,
                    candidate_name TEXT,
                    summary TEXT,
                    total_experience_years REAL,
                    calculated_experience_years REAL,
                    relevant_experience_years REAL,
                    skills TEXT DEFAULT '[]',
                    education TEXT DEFAULT '[]',
                    certifications TEXT DEFAULT '[]',
                    projects TEXT DEFAULT '[]',
                    employment_history TEXT DEFAULT '[]',
                    experience_source TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS candidate_documents (
                    document_id TEXT PRIMARY KEY,
                    candidate_id TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    file_type TEXT,
                    file_hash TEXT,
                    index_version INTEGER DEFAULT 1,
                    indexed_at TEXT,
                    FOREIGN KEY (candidate_id)
                        REFERENCES candidates(candidate_id)
                );

                CREATE TABLE IF NOT EXISTS requisitions (
                    requisition_id TEXT PRIMARY KEY,
                    job_title TEXT NOT NULL,
                    job_description TEXT,
                    status TEXT DEFAULT 'open',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS candidate_evaluations (
                    evaluation_id TEXT PRIMARY KEY,
                    candidate_id TEXT NOT NULL,
                    requisition_id TEXT NOT NULL,
                    score REAL,
                    evaluation_data TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (candidate_id)
                        REFERENCES candidates(candidate_id),
                    FOREIGN KEY (requisition_id)
                        REFERENCES requisitions(requisition_id)
                );

                CREATE TABLE IF NOT EXISTS recruitment_reports (
                    report_id TEXT PRIMARY KEY,
                    requisition_id TEXT,
                    report_path TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (requisition_id)
                        REFERENCES requisitions(requisition_id)
                );

                CREATE TABLE IF NOT EXISTS candidate_access (
                    access_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_id TEXT NOT NULL,
                    user_id TEXT,
                    role TEXT,
                    requisition_id TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (candidate_id)
                        REFERENCES candidates(candidate_id),
                    FOREIGN KEY (requisition_id)
                        REFERENCES requisitions(requisition_id),
                    CHECK (user_id IS NOT NULL OR role IS NOT NULL),
                    UNIQUE (
                        candidate_id,
                        user_id,
                        role,
                        requisition_id
                    )
                );

                CREATE INDEX IF NOT EXISTS idx_candidate_access_user
                ON candidate_access(user_id);

                CREATE INDEX IF NOT EXISTS idx_candidate_access_role
                ON candidate_access(role);

                CREATE INDEX IF NOT EXISTS idx_candidate_access_requisition
                ON candidate_access(requisition_id);

                CREATE INDEX IF NOT EXISTS idx_candidate_documents_candidate
                ON candidate_documents(candidate_id);
            """)

            # Safely migrate databases created with older schemas.
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(candidates)"
                ).fetchall()
            }

            migrations = {
                "projects": "TEXT DEFAULT '[]'",
                "employment_history": "TEXT DEFAULT '[]'",
                "experience_source": "TEXT",
                "calculated_experience_years": "REAL",
            }

            for column_name, column_type in migrations.items():
                if column_name not in columns:
                    connection.execute(
                        f"ALTER TABLE candidates "
                        f"ADD COLUMN {column_name} {column_type}"
                    )

    def upsert_candidate(self, profile):
        """Insert or update a candidate profile."""

        employment_records = getattr(
            profile, "employment_history", None
        ) or []

        employment_history = []

        for record in employment_records:
            if hasattr(record, "model_dump"):
                record_data = record.model_dump(mode="json")
            elif hasattr(record, "dict"):
                record_data = record.dict()
            else:
                record_data = record

            employment_history.append(record_data)

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO candidates (
                    candidate_id,
                    candidate_name,
                    summary,
                    total_experience_years,
                    calculated_experience_years,
                    relevant_experience_years,
                    skills,
                    education,
                    certifications,
                    projects,
                    employment_history,
                    experience_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(candidate_id) DO UPDATE SET
                    candidate_name = excluded.candidate_name,
                    summary = excluded.summary,
                    total_experience_years =
                        excluded.total_experience_years,
                    calculated_experience_years =
                        excluded.calculated_experience_years,
                    relevant_experience_years =
                        excluded.relevant_experience_years,
                    skills = excluded.skills,
                    education = excluded.education,
                    certifications = excluded.certifications,
                    projects = excluded.projects,
                    employment_history = excluded.employment_history,
                    experience_source = excluded.experience_source,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    profile.candidate_id,
                    profile.candidate_name,
                    profile.summary,
                    profile.total_experience_years,
                    getattr(profile, "calculated_experience_years", None),
                    profile.relevant_experience_years,
                    json.dumps(profile.skills or []),
                    json.dumps(profile.education or []),
                    json.dumps(profile.certifications or []),
                    json.dumps(profile.projects or []),
                    json.dumps(employment_history),
                    getattr(profile, "experience_source", None),
                ),
            )

        return True

    def add_candidate(
        self,
        candidate_id,
        candidate_name=None,
        summary=None,
        total_experience_years=None,
        relevant_experience_years=None,
        calculated_experience_years=None,
    ):
        """Create a basic candidate record."""

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO candidates (
                    candidate_id,
                    candidate_name,
                    summary,
                    total_experience_years,
                    relevant_experience_years,
                    calculated_experience_years
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    candidate_id,
                    candidate_name,
                    summary,
                    total_experience_years,
                    relevant_experience_years,
                    calculated_experience_years,
                ),
            )

        return True

    def upsert_document(
        self,
        document_id,
        candidate_id,
        source_file,
        file_type,
        file_hash,
        index_version,
    ):
        """Insert or update indexed document metadata."""

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO candidate_documents (
                    document_id,
                    candidate_id,
                    source_file,
                    file_type,
                    file_hash,
                    index_version,
                    indexed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)

                ON CONFLICT(document_id) DO UPDATE SET
                    candidate_id = excluded.candidate_id,
                    source_file = excluded.source_file,
                    file_type = excluded.file_type,
                    file_hash = excluded.file_hash,
                    index_version = excluded.index_version,
                    indexed_at = CURRENT_TIMESTAMP
                """,
                (
                    document_id,
                    candidate_id,
                    source_file,
                    file_type,
                    file_hash,
                    index_version,
                ),
            )

        return True

    def get_document(self, document_id):
        """Return indexed document metadata."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM candidate_documents
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()

        return dict(row) if row else None

    def add_requisition(
        self,
        requisition_id,
        job_title,
        job_description=None,
    ):
        """Create a job requisition."""

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO requisitions (
                    requisition_id,
                    job_title,
                    job_description
                )
                VALUES (?, ?, ?)
                """,
                (requisition_id, job_title, job_description),
            )

        return True

    def grant_candidate_access(
        self,
        candidate_id,
        user_id=None,
        role=None,
        requisition_id=None,
    ):
        """Grant candidate access to a specific user or role."""

        if not user_id and not role:
            raise ValueError(
                "At least a user_id or role must be provided."
            )

        with self._connect() as connection:
            candidate = connection.execute(
                """
                SELECT candidate_id
                FROM candidates
                WHERE candidate_id = ?
                """,
                (candidate_id,),
            ).fetchone()

            if not candidate:
                raise ValueError(
                    f"Candidate does not exist: {candidate_id}"
                )

            if requisition_id:
                requisition = connection.execute(
                    """
                    SELECT requisition_id
                    FROM requisitions
                    WHERE requisition_id = ?
                    """,
                    (requisition_id,),
                ).fetchone()

                if not requisition:
                    raise ValueError(
                        f"Requisition does not exist: {requisition_id}"
                    )

            connection.execute(
                """
                INSERT OR IGNORE INTO candidate_access (
                    candidate_id,
                    user_id,
                    role,
                    requisition_id
                )
                VALUES (?, ?, ?, ?)
                """,
                (candidate_id, user_id, role, requisition_id),
            )

        return True

    def grant_user_access_to_candidates(
        self,
        user_id,
        candidate_ids,
        role=None,
        requisition_id=None,
    ):
        """Grant access to a specific list of candidates."""

        if not user_id and not role:
            raise ValueError(
                "At least a user_id or role must be provided."
            )

        if not candidate_ids:
            return 0

        granted_count = 0

        with self._connect() as connection:
            for candidate_id in dict.fromkeys(candidate_ids):
                candidate = connection.execute(
                    """
                    SELECT candidate_id
                    FROM candidates
                    WHERE candidate_id = ?
                    """,
                    (candidate_id,),
                ).fetchone()

                if not candidate:
                    continue

                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO candidate_access (
                        candidate_id,
                        user_id,
                        role,
                        requisition_id
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        candidate_id,
                        user_id,
                        role,
                        requisition_id,
                    ),
                )

                granted_count += cursor.rowcount

        return granted_count

    def list_candidate_ids(self):
        """Return IDs of all registered candidates."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT candidate_id
                FROM candidates
                ORDER BY candidate_id
                """
            ).fetchall()

        return [row["candidate_id"] for row in rows]

    def get_authorized_candidate_ids(
        self,
        user_id,
        user_role,
        requisition_id=None,
    ):
        """Return candidates accessible to the authenticated user."""

        if not user_id or not user_role:
            return []

        query = """
            SELECT DISTINCT ca.candidate_id
            FROM candidate_access AS ca
            INNER JOIN candidates AS c
                ON c.candidate_id = ca.candidate_id
            WHERE (
                ca.user_id = ?
                OR ca.role = ?
            )
        """

        parameters = [user_id, user_role]

        if requisition_id:
            query += """
                AND (
                    ca.requisition_id = ?
                    OR ca.requisition_id IS NULL
                )
            """
            parameters.append(requisition_id)

        with self._connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [row["candidate_id"] for row in rows]

    def get_candidate(self, candidate_id):
        """Fetch one candidate profile."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM candidates
                WHERE candidate_id = ?
                """,
                (candidate_id,),
            ).fetchone()

        if not row:
            return None

        result = dict(row)

        json_fields = (
            "skills",
            "education",
            "certifications",
            "projects",
            "employment_history",
        )

        for field in json_fields:
            try:
                value = json.loads(result.get(field) or "[]")
                result[field] = (
                    value if isinstance(value, list) else []
                )
            except (TypeError, json.JSONDecodeError):
                result[field] = []

        return result
