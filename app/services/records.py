"""Persistence helpers for call responses, transcripts, extractions, logs, and tasks."""

from datetime import datetime, timezone

from app.db.mongo import DECISIONS, EXTRACTIONS, TRANSCRIPTS, get_db
from app.db.postgres import connect
from app.models import DetailResult, HumanTask, Turn


def save_response(
    run_id: str,
    visit_id: str,
    attempt: int,
    response_type: str,
    raw_input: str | None = None,
) -> int:
    """Insert a call_responses row into PostgreSQL and return its ID."""
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO call_responses "
            "(run_id, visit_id, attempt, response_type, raw_input) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (run_id, visit_id, attempt, response_type, raw_input),
        ).fetchone()
    assert row is not None
    return int(row["id"])


def save_transcript(run_id: str, visit_id: str, turns: list[Turn]) -> str:
    """Store a call transcript document in MongoDB."""
    doc = {
        "run_id": run_id,
        "visit_id": visit_id,
        "turns": [turn.model_dump() for turn in turns],
        "created_at": datetime.now(timezone.utc),
    }
    result = get_db()[TRANSCRIPTS].insert_one(doc)
    return str(result.inserted_id)


def save_extraction(run_id: str, detail: DetailResult) -> str:
    """Store an extracted detail result document in MongoDB."""
    doc = {
        "run_id": run_id,
        **detail.model_dump(),
        "created_at": datetime.now(timezone.utc),
    }
    result = get_db()[EXTRACTIONS].insert_one(doc)
    return str(result.inserted_id)


def log_decision(
    run_id: str,
    agent: str,
    visit_id: str,
    decision: str,
    reason: str,
    sent_to_human: bool = False,
    priority: int | None = None,
) -> str:
    """Append an agent decision log document to MongoDB."""
    doc = {
        "run_id": run_id,
        "agent": agent,
        "visit_id": visit_id,
        "decision": decision,
        "reason": reason,
        "sent_to_human": sent_to_human,
        "priority": priority,
        "created_at": datetime.now(timezone.utc),
    }
    result = get_db()[DECISIONS].insert_one(doc)
    return str(result.inserted_id)


def create_task(run_id: str, task: HumanTask) -> int:
    """Insert a human review task into PostgreSQL and return its ID."""
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO human_tasks (run_id, visit_id, reason, priority, note) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (run_id, task.visit_id, task.reason, task.priority, task.note),
        ).fetchone()
    assert row is not None
    return int(row["id"])
