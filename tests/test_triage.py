"""Pure unit tests covering every row of the triage decision table."""

from app.models import CallResult, DetailResult
from app.services.triage import decide


def _visit(
    visit_id: str = "V001",
    slot: str | None = "S1",
    status: str = "scheduled",
) -> dict:
    return {"id": visit_id, "slot": slot, "status": status}


def _call(
    visit_id: str = "V001",
    outcome: str = "confirm",
    keys: list[str] | None = None,
) -> CallResult:
    return CallResult(
        visit_id=visit_id,
        outcome=outcome,  # type: ignore[arg-type]
        attempts=2 if outcome == "no_answer" else 1,
        keys=[] if keys is None else keys,
        transcript=[],
    )


def test_row1_urgent_menu_and_detail() -> None:
    d_menu = decide(_visit("V004", "S2"), _call("V004", "urgent"), None)
    assert d_menu.visit_status == "needs_human"
    assert d_menu.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d_menu.tasks] == [("urgent_safety", 1)]

    d_det = decide(
        _visit("V004", "S2"),
        _call("V004", "confirm"),
        DetailResult(visit_id="V004", urgent=True, urgency_reason="Burning smell"),
    )
    assert d_det.visit_status == "needs_human"
    assert d_det.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d_det.tasks] == [("urgent_safety", 1)]
    assert "Burning smell" in d_det.tasks[0].note


def test_row2_do_not_call() -> None:
    d = decide(_visit("V008", "S3"), _call("V008", "do_not_call"), None)
    assert d.visit_status == "needs_human"
    assert d.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d.tasks] == [("do_not_call", 2)]


def test_row3_cancelled_key_and_spoken() -> None:
    d_key = decide(_visit("V010", "S4"), _call("V010", "cancel"), None)
    assert d_key.visit_status == "cancelled"
    assert d_key.booking_action == "release"
    assert d_key.tasks == []

    d_spk = decide(
        _visit("V010", "S4"),
        _call("V010", "confirm"),
        DetailResult(visit_id="V010", cancelled=True),
    )
    assert d_spk.visit_status == "cancelled"
    assert d_spk.booking_action == "release"
    assert d_spk.tasks == []


def test_row4_not_home_without_definite_slot() -> None:
    d = decide(
        _visit("V002", "S1"),
        _call("V002", "confirm"),
        DetailResult(visit_id="V002", not_home=True, time_text="I will tell you later"),
    )
    assert d.visit_status == "reschedule_pending"
    assert d.booking_action == "release"
    assert [(t.reason, t.priority) for t in d.tasks] == [("not_home_reschedule", 3)]


def test_row4_not_home_with_definite_slot_tomorrow_moves() -> None:
    d = decide(
        _visit("V002", "S1"),
        _call("V002", "confirm"),
        DetailResult(
            visit_id="V002",
            not_home=True,
            preferred_slot="S4",
            slot_certainty="certain",
            preferred_day="tomorrow",
        ),
    )
    assert d.visit_status == "confirmed"
    assert d.booking_action == "move"
    assert d.target_slot == "S4"


def test_row5_no_answer() -> None:
    d = decide(_visit("V003", "S1"), _call("V003", "no_answer"), None)
    assert d.visit_status == "unconfirmed"
    assert d.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d.tasks] == [("no_answer", 2)]


def test_row6_invalid_input_three_times() -> None:
    d = decide(_visit("V001", "S1"), _call("V001", "invalid_input", ["7", "7", "7"]), None)
    assert d.visit_status == "needs_human"
    assert d.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d.tasks] == [("wrong_key", 3)]


def test_row7_llm_failed() -> None:
    d = decide(
        _visit("V009", "S4"),
        _call("V009", "confirm"),
        DetailResult(visit_id="V009", llm_failed=True),
    )
    assert d.visit_status == "needs_human"
    assert d.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d.tasks] == [("llm_failure", 2)]


def test_row8_another_day_with_reschedule_and_answer_intents() -> None:
    """Rule 8 fires on preferred_day='another_day' regardless of intent."""
    d_res = decide(
        _visit("V005", "S2"),
        _call("V005", "reschedule"),
        DetailResult(visit_id="V005", preferred_day="another_day", time_text="parso aa jao"),
    )
    assert d_res.visit_status == "reschedule_pending"
    assert d_res.booking_action == "release"
    assert [(t.reason, t.priority) for t in d_res.tasks] == [("not_home_reschedule", 3)]

    # Explicitly test intent="answer" with preferred_day="another_day" (e.g. JSONL row 6)
    d_ans = decide(
        _visit("V005", "S2"),
        _call("V005", "confirm"),
        DetailResult(
            visit_id="V005",
            preferred_day="another_day",
            preferred_slot=None,
            slot_certainty="none",
            time_text="Kal nahi ho payega, parso aa jao",
        ),
    )
    assert d_ans.visit_status == "reschedule_pending"
    assert d_ans.booking_action == "release"
    assert [(t.reason, t.priority) for t in d_ans.tasks] == [("not_home_reschedule", 3)]


def test_row9_vague_slot_and_reschedule_no_slot() -> None:
    d_vague = decide(
        _visit("V005", "S2"),
        _call("V005", "confirm"),
        DetailResult(
            visit_id="V005",
            slot_certainty="vague",
            suggested_slot="S3",
            time_text="Come sometime after lunch, maybe",
        ),
    )
    assert d_vague.visit_status == "needs_human"
    assert d_vague.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d_vague.tasks] == [("unclear_slot", 3)]
    assert "S3" in d_vague.tasks[0].note

    d_no_slot = decide(
        _visit("V007", "S3"),
        _call("V007", "reschedule"),
        DetailResult(visit_id="V007"),
    )
    assert d_no_slot.visit_status == "needs_human"
    assert d_no_slot.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d_no_slot.tasks] == [("unclear_slot", 3)]


def test_row10_slot_unavailable() -> None:
    d_certain = decide(
        _visit("V007", "S3"),
        _call("V007", "reschedule"),
        DetailResult(
            visit_id="V007",
            slot_unavailable=True,
            preferred_slot="S2",
            slot_certainty="certain",
        ),
    )
    assert d_certain.visit_status == "needs_human"
    assert d_certain.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d_certain.tasks] == [("slot_unavailable", 3)]

    d_none = decide(
        _visit("V007", "S3"),
        _call("V007", "reschedule"),
        DetailResult(visit_id="V007", slot_unavailable=True),
    )
    assert d_none.visit_status == "needs_human"
    assert d_none.booking_action == "keep"
    assert [(t.reason, t.priority) for t in d_none.tasks] == [("slot_unavailable", 3)]


def test_row11_definite_slot_differs_moves() -> None:
    d = decide(
        _visit("V007", "S3"),
        _call("V007", "reschedule"),
        DetailResult(
            visit_id="V007",
            preferred_slot="S4",
            slot_certainty="certain",
            preferred_day="tomorrow",
        ),
    )
    assert d.visit_status == "confirmed"
    assert d.booking_action == "move"
    assert d.target_slot == "S4"
    assert d.tasks == []


def test_row12_otherwise_confirms_booked_slot() -> None:
    d = decide(
        _visit("V009", "S4"),
        _call("V009", "confirm"),
        DetailResult(
            visit_id="V009",
            preferred_slot="S4",
            slot_certainty="certain",
            preferred_day="tomorrow",
        ),
    )
    assert d.visit_status == "confirmed"
    assert d.booking_action == "confirm"
    assert d.target_slot == "S4"
    assert d.tasks == []
    assert "pressed 1" in d.reason


def test_unanswered_question_adds_task_without_changing_status() -> None:
    d = decide(
        _visit("V006", "S2"),
        _call("V006", "confirm"),
        DetailResult(
            visit_id="V006",
            preferred_slot="S2",
            slot_certainty="certain",
            unanswered_questions=["How much will the repair cost?"],
        ),
    )
    assert d.visit_status == "confirmed"
    assert d.booking_action == "confirm"
    assert [(t.reason, t.priority, t.note) for t in d.tasks] == [
        ("unanswered_question", 3, "How much will the repair cost?")
    ]


def test_waitlist_cases() -> None:
    """Waitlist visits use create/none and keep waitlisted with no task on no_answer/silence/cancel."""
    d_conf = decide(
        _visit("V011", "S1", status="waitlisted"),
        _call("V011", "confirm"),
        DetailResult(visit_id="V011"),
    )
    assert d_conf.visit_status == "confirmed"
    assert d_conf.booking_action == "create"
    assert d_conf.target_slot == "S1"

    d_diff = decide(
        _visit("V012", "S3", status="waitlisted"),
        _call("V012", "reschedule"),
        DetailResult(visit_id="V012", preferred_slot="S4", slot_certainty="certain"),
    )
    assert d_diff.visit_status == "confirmed"
    assert d_diff.booking_action == "create"
    assert d_diff.target_slot == "S4"

    d_na = decide(_visit("V014", "S1", status="waitlisted"), _call("V014", "no_answer"), None)
    assert d_na.visit_status == "waitlisted"
    assert d_na.booking_action == "none"
    assert d_na.tasks == []

    d_sil = decide(_visit("V014", "S1", status="waitlisted"), _call("V014", "invalid_input", []), None)
    assert d_sil.visit_status == "waitlisted"
    assert d_sil.booking_action == "none"
    assert d_sil.tasks == []

    d_can = decide(_visit("V014", "S1", status="waitlisted"), _call("V014", "cancel"), None)
    assert d_can.visit_status == "waitlisted"
    assert d_can.booking_action == "none"
    assert d_can.tasks == []

    d_urg = decide(_visit("V014", "S1", status="waitlisted"), _call("V014", "urgent"), None)
    assert d_urg.visit_status == "needs_human"
    assert d_urg.booking_action == "none"
    assert [(t.reason, t.priority) for t in d_urg.tasks] == [("urgent_safety", 1)]

    d_dnc = decide(_visit("V014", "S1", status="waitlisted"), _call("V014", "do_not_call"), None)
    assert d_dnc.visit_status == "needs_human"
    assert d_dnc.booking_action == "none"
    assert [(t.reason, t.priority) for t in d_dnc.tasks] == [("do_not_call", 2)]

    d_unc = decide(
        _visit("V014", "S1", status="waitlisted"),
        _call("V014", "confirm"),
        DetailResult(visit_id="V014", slot_certainty="vague", suggested_slot="S3"),
    )
    assert d_unc.visit_status == "needs_human"
    assert d_unc.booking_action == "none"
    assert [(t.reason, t.priority) for t in d_unc.tasks] == [("unclear_slot", 3)]
