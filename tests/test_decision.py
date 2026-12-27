"""Integration tests for decision.apply, next_waitlist, and build_schedule."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from app.agents import decision
from app.db.postgres import connect, init_db
from app.db.seed import seed
from app.models import CaseDecision, HumanTask
from app.services import booking


@pytest.fixture(autouse=True)
def reset_db() -> None:
    """Recreate schema and seed fresh mock data before each test."""
    init_db()
    seed()


def test_apply_case5_move_frees_s3_and_books_s4() -> None:
    """Moving V007 from S3 to S4 books S4 and frees one technician in S3."""
    vdate = date.today() + timedelta(days=1)
    before_s3 = len(booking.free_slots(vdate)["S3"])
    applied = decision.apply(
        "r-c5",
        CaseDecision(
            visit_id="V007",
            visit_status="confirmed",
            booking_action="move",
            target_slot="S4",
            reason="Confirmed and moved: 14:00-16:00 to 16:00-18:00.",
        ),
    )
    assert applied.visit_status == "confirmed"
    after = booking.free_slots(vdate)
    assert len(after["S3"]) == before_s3 + 1
    with connect() as conn:
        row = conn.execute(
            "SELECT slot_code, status FROM slot_bookings "
            "WHERE visit_id = 'V007' AND status <> 'released'"
        ).fetchone()
    assert row == {"slot_code": "S4", "status": "confirmed"}


def test_apply_move_slot_full_falls_back_to_row10() -> None:
    """If move raises SlotFull, apply converts the decision to row 10."""
    applied = decision.apply(
        "r-full",
        CaseDecision(
            visit_id="V007",
            visit_status="confirmed",
            booking_action="move",
            target_slot="S1",
            reason="Attempt move to full slot.",
        ),
    )
    assert applied.visit_status == "needs_human"
    assert applied.booking_action == "keep"
    assert [(t.reason, t.priority) for t in applied.tasks] == [("slot_unavailable", 3)]


def test_apply_dnc_marks_customer_flag() -> None:
    """Applying a do_not_call decision sets customers.do_not_call = TRUE."""
    decision.apply(
        "r-dnc",
        CaseDecision(
            visit_id="V008",
            visit_status="needs_human",
            booking_action="keep",
            reason="Sent to human: customer requested do not call.",
            tasks=[HumanTask(visit_id="V008", reason="do_not_call", priority=2, note="Opt out")],
        ),
    )
    with connect() as conn:
        flag = conn.execute(
            "SELECT c.do_not_call FROM customers c JOIN visits v ON v.customer_id = c.id "
            "WHERE v.id = 'V008'"
        ).fetchone()["do_not_call"]
    assert flag is True


def test_waitlist_after_case3_release_books_v011_in_s1() -> None:
    """After V002 releases S1, next_waitlist selects V011 and creates its S1 booking."""
    decision.apply(
        "r-c3",
        CaseDecision(
            visit_id="V002",
            visit_status="reschedule_pending",
            booking_action="release",
            reason="Slot released: customer will not be home.",
            tasks=[HumanTask(visit_id="V002", reason="not_home_reschedule", priority=3, note="Later")],
        ),
    )
    candidate = decision.next_waitlist(["V011"])
    assert candidate == "V011"
    assert decision.offer_slot("V011") == "S1"
    decision.apply(
        "r-c3",
        CaseDecision(
            visit_id="V011",
            visit_status="confirmed",
            booking_action="create",
            target_slot="S1",
            reason="Waitlist confirmed: booked 09:00-11:00.",
        ),
    )
    with connect() as conn:
        row = conn.execute(
            "SELECT slot_code, status FROM slot_bookings "
            "WHERE visit_id = 'V011' AND status <> 'released'"
        ).fetchone()
    assert row == {"slot_code": "S1", "status": "confirmed"}


def test_build_schedule_has_12_unique_rows_and_writes_md(tmp_path: Path) -> None:
    """build_schedule marks uncalled held visits NOT CALLED and called flagged visits NEEDS HUMAN."""
    decision.apply(
        "r-sched",
        CaseDecision(
            visit_id="V001",
            visit_status="needs_human",
            booking_action="keep",
            reason="Sent to human: invalid menu input 3 times.",
            tasks=[HumanTask(visit_id="V001", reason="wrong_key", priority=3, note="777")],
        ),
    )
    rows = decision.build_schedule("r-sched", output_dir=tmp_path)
    assert len(rows) == 12
    keys = {(r["technician"], r["slot"]) for r in rows}
    assert len(keys) == 12
    by_visit = {r["visit"]: r["status"] for r in rows if r["visit"]}
    assert by_visit["V001"] == "held - NEEDS HUMAN"
    assert by_visit["V002"] == "held - NOT CALLED"
    assert all("NEEDS HUMAN" not in r["status"] for r in rows if r["visit"] != "V001")
    assert (tmp_path / "schedule_r-sched.md").exists()
