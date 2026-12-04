from __future__ import annotations
import json
import sqlite3
import uuid
from pathlib import Path
from datetime import datetime, timezone
from spec_tac_tool.config import settings
from .fingerprint import sha256_bytes
from .loader import read_csv_bytes
from .profiler import profile_dataframe


class DatasetRepository:
    def __init__(self, database_path: Path | None = None, upload_dir: Path | None = None):
        self.database_path = Path(database_path or settings.database_path)
        self.upload_dir = Path(upload_dir or settings.upload_dir)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS datasets (
                dataset_id TEXT PRIMARY KEY, file_name TEXT NOT NULL, file_path TEXT NOT NULL,
                sha256 TEXT NOT NULL, byte_size INTEGER NOT NULL, profile_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")

    def save_upload(self, file_name: str, content: bytes, max_bytes: int | None = None) -> dict:
        max_bytes = max_bytes or settings.max_upload_mb * 1024 * 1024
        frame = read_csv_bytes(content, max_bytes=max_bytes)
        profile = profile_dataframe(frame)
        digest = sha256_bytes(content)
        dataset_id = str(uuid.uuid4())
        safe_name = Path(file_name).name
        path = self.upload_dir / f"{dataset_id}_{safe_name}"
        path.write_bytes(content)
        created = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO datasets VALUES (?, ?, ?, ?, ?, ?, ?)",
                (dataset_id, safe_name, str(path), digest, len(content), json.dumps(profile), created),
            )
            # PlanStore creates the shared append-only event table on application startup.
            try:
                from spec_tac_tool.governance.event_ledger import append_event
                append_event(conn, event_type="DATASET_UPLOADED", entity_id=dataset_id,
                             dataset_id=dataset_id, payload={"file_name": safe_name,
                             "sha256": digest, "byte_size": len(content),
                             "row_count": profile["row_count"], "column_count": profile["column_count"]})
                append_event(conn, event_type="PROFILE_CREATED", entity_id=dataset_id,
                             dataset_id=dataset_id, payload={"scope": "metadata_only_no_inferential_tests"})
            except Exception:
                # A standalone DatasetRepository may be used before PlanStore initialises events.
                pass
        return self.get(dataset_id)

    def get(self, dataset_id: str) -> dict:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM datasets WHERE dataset_id = ?", (dataset_id,)).fetchone()
        if row is None:
            raise KeyError(f"Dataset not found: {dataset_id}")
        result = dict(row)
        result["profile"] = json.loads(result.pop("profile_json"))
        return result

    def list_datasets(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT dataset_id, file_name, sha256, byte_size, created_at FROM datasets ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]
