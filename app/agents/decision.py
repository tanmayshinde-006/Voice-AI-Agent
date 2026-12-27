"""Decision application, waitlist selection, and final schedule builder."""

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from app.agents.calling import SLOT_LABELS
from app.db.mongo import DECISIONS, get_db
from app.db.postgres import connect
from app.models import CaseDecision, HumanTask
from app.services import booking, records

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "output"


def _row_10_fallback(decision: CaseDecision, is_waitlist: bool) -> CaseDecision:
    """Replace a failed move/create decision with row 10 (slot_unavailable)."""
    kept_tasks = [t for t in decision.tasks if t.reason == "unanswered_question"]
    kept_tasks.append(
        HumanTask(
            visit_id=decision.visit_id,
            reason="slot_unavailable",
            priority=3,
            note=f"Slot {decision.target_slot} became full during booking.",
        )
    )
    return CaseDecision(
        visit_id=decision.visit_id,
        visit_status="needs_human",
        booking_action="none" if is_waitlist else "keep",
        target_slot=None,
        reason=f"Sent to human: requested slot {decision.target_slot} is full.",
        tasks=kept_tasks,
    )


def apply(run_id: str, decision: CaseDecision) -> CaseDecision:
    """Persist a CaseDecision: update booking, visit status, DNC flag, tasks, and log."""
    with connect() as conn:
        visit_row = conn.execute(
            "SELECT status, customer_id FROM visits WHERE id = %s",
            (decision.visit_id,),
        ).fetchone()
    if visit_row is None:
        raise ValueError(f"Visit not found: {decision.visit_id}")
    is_waitlist = visit_row["status"] == "waitlisted"

    try:
        if decision.booking_action == "confirm":
            booking.confirm(decision.visit_id)
        elif decision.booking_action == "release":
            booking.release(decision.visit_id, reason=decision.reason)
        elif decision.booking_action == "move":
            assert decision.target_slot is not None
            booking.move(decision.visit_id, decision.target_slot)
            booking.confirm(decision.visit_id)
        elif decision.booking_action == "create":
            assert decision.target_slot is not None
            booking.create(
                decision.visit_id,
                decision.target_slot,
                status="confirmed",
                reason="waitlist_confirmed",
            )
    except booking.SlotFull:
        decision = _row_10_fallback(decision, is_waitlist)

    with connect() as conn:
        conn.execute(
            "UPDATE visits SET status = %s WHERE id = %s",
            (decision.visit_status, decision.visit_id),
        )
        if any(task.reason == "do_not_call" for task in decision.tasks):
            conn.execute(
                "UPDATE customers SET do_not_call = TRUE WHERE id = %s",
                (visit_row["customer_id"],),
            )

    for task in decision.tasks:
        records.create_task(run_id, task)

    priority = min((t.priority for t in decision.tasks), default=None)
    records.log_decision(
        run_id,
        "decision",
        decision.visit_id,
        decision.visit_status,
        decision.reason,
        sent_to_human=bool(decision.tasks),
        priority=priority,
    )
    return decision


def offer_slot(visit_id: str) -> str | None:
    """Return the first currently free acceptable slot for a waitlisted visit."""
    with connect() as conn:
        row = conn.execute(
            "SELECT w.acceptable_slots, v.visit_date "
            "FROM waiting_list w JOIN visits v ON v.id = w.visit_id "
            "WHERE w.visit_id = %s",
            (visit_id,),
        ).fetchone()
    if row is None:
        return None
    free_map = booking.free_slots(row["visit_date"])
    for slot in row["acceptable_slots"]:
        if free_map.get(slot):
            return slot
    return None


def next_waitlist(allowed: list[str] | None = None) -> str | None:
    """Return and mark contacted the highest-priority eligible waitlisted visit ID."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT w.id AS waitlist_id, w.visit_id, w.acceptable_slots, v.visit_date "
            "FROM waiting_list w "
            "JOIN visits v ON v.id = w.visit_id "
            "JOIN customers c ON c.id = v.customer_id "
            "WHERE w.contacted = FALSE AND c.do_not_call = FALSE "
            "ORDER BY w.priority, w.id"
        ).fetchall()

        free_cache: dict[date, dict[str, list[str]]] = {}
        for row in rows:
            if allowed is not None and row["visit_id"] not in allowed:
                continue
            vdate: date = row["visit_date"]
            if vdate not in free_cache:
                free_cache[vdate] = booking.free_slots(vdate)
            free_map = free_cache[vdate]
            if any(free_map.get(slot) for slot in row["acceptable_slots"]):
                conn.execute(
                    "UPDATE waiting_list SET contacted = TRUE WHERE id = %s",
                    (row["waitlist_id"],),
                )
                return str(row["visit_id"])
    return None


def build_schedule(
    run_id: str,
    output_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Build a 12-row technician x slot schedule, write markdown, and print it."""
    with connect() as conn:
        date_row = conn.execute("SELECT MAX(visit_date) AS d FROM visits").fetchone()
        visit_date = (
            date_row["d"]
            if date_row and date_row["d"]
            else date.today() + timedelta(days=1)
        )
        techs = conn.execute("SELECT id, name FROM technicians ORDER BY id").fetchall()
        booked_rows = conn.execute(
            "SELECT b.technician_id, b.slot_code, b.status AS booking_status, "
            "v.id AS visit_id, v.status AS visit_status, c.name AS customer "
            "FROM slot_bookings b "
            "JOIN visits v ON v.id = b.visit_id "
            "JOIN customers c ON c.id = v.customer_id "
            "WHERE b.visit_date = %s AND b.status <> 'released'",
            (visit_date,),
        ).fetchall()

    by_key = {(r["technician_id"], r["slot_code"]): r for r in booked_rows}
    reasons: dict[str, str] = {}
    for doc in get_db()[DECISIONS].find({"run_id": run_id}).sort("created_at", 1):
        reasons[doc["visit_id"]] = doc["reason"]

    schedule: list[dict[str, Any]] = []
    for tech in techs:
        for slot in ("S1", "S2", "S3", "S4"):
            row = by_key.get((tech["id"], slot))
            if row is None:
                schedule.append(
                    {
                        "technician": tech["name"],
                        "slot": f"{slot} ({SLOT_LABELS[slot]})",
                        "visit": "",
                        "customer": "",
                        "status": "free",
                        "reason": "free",
                    }
                )
            else:
                b_status = row["booking_status"]
                called_in_run = row["visit_id"] in reasons
                if not called_in_run and b_status == "held":
                    status = "held - NOT CALLED"
                elif called_in_run and (
                    b_status == "held"
                    or row["visit_status"] in ("needs_human", "unconfirmed")
                ):
                    status = f"{b_status} - NEEDS HUMAN"
                else:
                    status = b_status
                schedule.append(
                    {
                        "technician": tech["name"],
                        "slot": f"{slot} ({SLOT_LABELS[slot]})",
                        "visit": row["visit_id"],
                        "customer": row["customer"],
                        "status": status,
                        "reason": reasons.get(row["visit_id"], "Held (not yet called)"),
                    }
                )

    lines = [
        f"# Schedule ({run_id}) — {visit_date}",
        "",
        "| Technician | Slot | Visit | Customer | Status | Reason |",
        "|---|---|---|---|---|---|",
    ]
    for item in schedule:
        lines.append(
            f"| {item['technician']} | {item['slot']} | {item['visit']} | "
            f"{item['customer']} | {item['status']} | {item['reason']} |"
        )
    markdown = "\n".join(lines) + "\n"

    target_dir = output_dir or OUTPUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / f"schedule_{run_id}.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return schedule
