"""Database helpers for loading visits and managing human handoff tasks."""

from typing import Any

from app.agents import decision
from app.db.postgres import connect


def load_visit(visit_id: str) -> dict[str, Any]:
    """Load a visit with customer info and its active slot (or offered slot if waitlisted)."""
    with connect() as conn:
        row = conn.execute(
            "SELECT v.id, v.customer_id, v.appliance, v.visit_date, v.status, "
            "c.name AS customer_name, c.phone, c.language, c.do_not_call, "
            "b.slot_code "
            "FROM visits v "
            "JOIN customers c ON c.id = v.customer_id "
            "LEFT JOIN slot_bookings b ON b.visit_id = v.id AND b.status <> 'released' "
            "WHERE v.id = %s",
            (visit_id,),
        ).fetchone()
    if row is None:
        raise ValueError(f"Visit not found: {visit_id}")
    slot = row["slot_code"]
    if row["status"] == "waitlisted" and slot is None:
        slot = decision.offer_slot(visit_id)
        row["slot_code"] = slot
    row["slot"] = slot
    return row


def load_open_tasks(run_id: str | None = None) -> list[dict[str, Any]]:
    """Return open human review tasks sorted by priority, optionally filtered by run_id."""
    query = (
        "SELECT h.id, h.run_id, h.visit_id, h.reason, h.priority, h.note, h.status, "
        "h.resolution, c.name AS customer_name, c.phone "
        "FROM human_tasks h "
        "JOIN visits v ON v.id = h.visit_id "
        "JOIN customers c ON c.id = v.customer_id "
        "WHERE h.status = 'open' "
    )
    params: tuple[Any, ...] = ()
    if run_id is not None:
        query += "AND h.run_id = %s "
        params = (run_id,)
    query += "ORDER BY h.priority, h.id"
    with connect() as conn:
        return conn.execute(query, params).fetchall()


def save_urgent_note(run_id: str, visit_id: str, note: str) -> None:
    """Append an operator acknowledgement note to the open urgent_safety task."""
    with connect() as conn:
        conn.execute(
            "UPDATE human_tasks "
            "SET note = COALESCE(note, '') || %s "
            "WHERE run_id = %s AND visit_id = %s "
            "AND reason = 'urgent_safety' AND status = 'open'",
            (f" | Ack: {note}", run_id, visit_id),
        )


def resolve_tasks(resolutions: dict[Any, str]) -> None:
    """Mark the given task IDs as resolved with their operator notes."""
    with connect() as conn:
        for task_id, note in resolutions.items():
            conn.execute(
                "UPDATE human_tasks "
                "SET status = 'resolved', resolution = %s "
                "WHERE id = %s",
                (note, int(task_id)),
            )
