from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone


def append_event(conn, *, event_type: str, entity_id: str | None = None,
                 plan_id: str | None = None, plan_version: int | None = None,
                 dataset_id: str | None = None, payload: dict | None = None) -> dict:
    previous = conn.execute("SELECT event_hash FROM events ORDER BY sequence DESC LIMIT 1").fetchone()
    previous_hash = previous[0] if previous else "GENESIS"
    timestamp = datetime.now(timezone.utc).isoformat()
    body = {
        "event_type": event_type, "entity_id": entity_id, "plan_id": plan_id,
        "plan_version": plan_version, "dataset_id": dataset_id,
        "payload": payload or {}, "timestamp": timestamp, "previous_hash": previous_hash,
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    event_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    conn.execute(
        "INSERT INTO events (timestamp, event_type, entity_id, plan_id, plan_version, dataset_id, payload_json, previous_hash, event_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (timestamp, event_type, entity_id, plan_id, plan_version, dataset_id,
         json.dumps(payload or {}, sort_keys=True, default=str), previous_hash, event_hash),
    )
    return {**body, "event_hash": event_hash}


def verify_event_chain(conn) -> tuple[bool, str | None]:
    rows = conn.execute("SELECT * FROM events ORDER BY sequence").fetchall()
    previous = "GENESIS"
    for row in rows:
        body = {
            "event_type": row["event_type"], "entity_id": row["entity_id"],
            "plan_id": row["plan_id"], "plan_version": row["plan_version"],
            "dataset_id": row["dataset_id"], "payload": json.loads(row["payload_json"]),
            "timestamp": row["timestamp"], "previous_hash": previous,
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if row["previous_hash"] != previous or row["event_hash"] != expected:
            return False, f"Event-chain integrity failure at sequence {row['sequence']}"
        previous = expected
    return True, None
