"""Transactional slot booking service guarded by PostgreSQL partial unique indexes."""

from datetime import date
from typing import Any

import psycopg
from psycopg.errors import UniqueViolation

from app.db.postgres import connect

SLOTS: tuple[str, ...] = ("S1", "S2", "S3", "S4")


class SlotFull(Exception):
    """Raised when no technician is free for the requested date and slot."""


def free_slots(visit_date: date) -> dict[str, list[str]]:
    """Return a mapping of each slot code to free technician IDs on visit_date."""
    with connect() as conn:
        tech_rows = conn.execute(
            "SELECT id FROM technicians ORDER BY id"
        ).fetchall()
        booked_rows = conn.execute(
            "SELECT slot_code, technician_id FROM slot_bookings "
            "WHERE visit_date = %s AND status <> 'released'",
            (visit_date,),
        ).fetchall()

    tech_ids = [row["id"] for row in tech_rows]
    booked: dict[str, set[str]] = {slot: set() for slot in SLOTS}
    for row in booked_rows:
        booked[row["slot_code"]].add(row["technician_id"])

    return {
        slot: [tech_id for tech_id in tech_ids if tech_id not in booked[slot]]
        for slot in SLOTS
    }


def _create_with_conn(
    conn: psycopg.Connection[dict[str, Any]],
    visit_id: str,
    slot: str,
    *,
    status: str = "held",
    reason: str = "created",
) -> str:
    visit = conn.execute(
        "SELECT visit_date FROM visits WHERE id = %s",
        (visit_id,),
    ).fetchone()
    if visit is None:
        raise ValueError(f"Visit not found: {visit_id}")
    visit_date = visit["visit_date"]

    tech_rows = conn.execute(
        "SELECT id FROM technicians ORDER BY id"
    ).fetchall()
    for row in tech_rows:
        tech_id = row["id"]
        try:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO slot_bookings "
                    "(visit_id, technician_id, visit_date, slot_code, status, reason) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (visit_id, tech_id, visit_date, slot, status, reason),
                )
            return tech_id
        except UniqueViolation as exc:
            if exc.diag.constraint_name == "ux_visit_active":
                raise
            continue

    raise SlotFull(f"Slot {slot} is full on {visit_date}")


def create(
    visit_id: str,
    slot: str,
    *,
    status: str = "held",
    reason: str = "created",
) -> str:
    """Book a free technician in slot for visit_id, relying on ux_tech_slot."""
    with connect() as conn:
        return _create_with_conn(conn, visit_id, slot, status=status, reason=reason)


def move(visit_id: str, slot: str) -> str:
    """Atomically move an active booking to slot; keeps old booking on failure."""
    with connect() as conn:
        with conn.transaction():
            current = conn.execute(
                "SELECT id, technician_id, slot_code, status "
                "FROM slot_bookings "
                "WHERE visit_id = %s AND status <> 'released' "
                "FOR UPDATE",
                (visit_id,),
            ).fetchone()
            if current is None:
                raise ValueError(f"No active booking for visit {visit_id}")
            if current["slot_code"] == slot:
                return current["technician_id"]

            conn.execute(
                "UPDATE slot_bookings "
                "SET status = 'released', reason = 'moved', updated_at = now() "
                "WHERE id = %s",
                (current["id"],),
            )
            return _create_with_conn(
                conn,
                visit_id,
                slot,
                status=current["status"],
                reason="moved",
            )


def confirm(visit_id: str) -> str:
    """Mark a visit's active booking as confirmed and return its technician ID."""
    with connect() as conn:
        row = conn.execute(
            "UPDATE slot_bookings "
            "SET status = 'confirmed', reason = 'confirmed', updated_at = now() "
            "WHERE visit_id = %s AND status <> 'released' "
            "RETURNING technician_id",
            (visit_id,),
        ).fetchone()
    if row is None:
        raise ValueError(f"No active booking for visit {visit_id}")
    return row["technician_id"]


def release(visit_id: str, reason: str = "released") -> str:
    """Release a visit's active booking with a reason and return its technician ID."""
    with connect() as conn:
        row = conn.execute(
            "UPDATE slot_bookings "
            "SET status = 'released', reason = %s, updated_at = now() "
            "WHERE visit_id = %s AND status <> 'released' "
            "RETURNING technician_id",
            (reason, visit_id),
        ).fetchone()
    if row is None:
        raise ValueError(f"No active booking for visit {visit_id}")
    return row["technician_id"]
