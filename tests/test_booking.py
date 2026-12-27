"""Double-booking protection tests for the PostgreSQL booking service."""

from datetime import date

import pytest
from psycopg.errors import UniqueViolation

from app.db.postgres import connect, init_db
from app.db.seed import seed
from app.services import booking


@pytest.fixture(autouse=True)
def reset_db() -> date:
    """Recreate schema and seed fresh mock data before each test."""
    init_db()
    return seed()


def test_raw_sql_rejects_duplicate_technician_slot(reset_db: date) -> None:
    """A second active booking for the same technician, date, and slot fails."""
    with connect() as conn:
        with pytest.raises(UniqueViolation):
            conn.execute(
                "INSERT INTO slot_bookings "
                "(visit_id, technician_id, visit_date, slot_code, status, reason) "
                "VALUES ('V011', 'T1', %s, 'S1', 'held', 'duplicate_test')",
                (reset_db,),
            )


def test_create_on_full_slot_raises_slot_full() -> None:
    """Booking a waitlisted visit into a fully booked slot raises SlotFull."""
    with pytest.raises(booking.SlotFull):
        booking.create("V011", "S1")


def test_failed_move_keeps_old_booking() -> None:
    """If moving to a full slot fails, the original active booking survives."""
    with pytest.raises(booking.SlotFull):
        booking.move("V007", "S1")

    with connect() as conn:
        row = conn.execute(
            "SELECT technician_id, slot_code, status "
            "FROM slot_bookings "
            "WHERE visit_id = 'V007' AND status <> 'released'"
        ).fetchone()
    assert row is not None
    assert row["technician_id"] == "T1"
    assert row["slot_code"] == "S3"
    assert row["status"] == "held"
