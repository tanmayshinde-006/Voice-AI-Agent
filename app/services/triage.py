"""Pure deterministic triage rules implementing specs/00-contracts.md."""

from typing import Any

from langsmith import traceable

from app.agents.calling import SLOT_LABELS
from app.models import CallResult, CaseDecision, DetailResult, HumanTask


def _slot_label(slot: str | None) -> str:
    if not slot:
        return "unspecified slot"
    return SLOT_LABELS.get(slot, slot)


@traceable(name="triage.decide")
def decide(
    visit: dict[str, Any],
    call: CallResult,
    detail: DetailResult | None,
) -> CaseDecision:
    """Apply the 12-row decision table (first match wins) with no DB or LLM calls."""
    visit_id: str = visit["id"]
    is_waitlist = visit.get("status") == "waitlisted"
    booked_slot: str | None = visit.get("slot") or visit.get("slot_code")
    keep_action = "none" if is_waitlist else "keep"
    release_action = "none" if is_waitlist else "release"
    has_definite_tomorrow = bool(
        detail
        and detail.preferred_slot
        and detail.slot_certainty == "certain"
        and detail.preferred_day != "another_day"
    )

    decision = _match_rule(
        visit_id=visit_id,
        is_waitlist=is_waitlist,
        booked_slot=booked_slot,
        keep_action=keep_action,
        release_action=release_action,
        has_definite_tomorrow=has_definite_tomorrow,
        call=call,
        detail=detail,
    )

    if detail and detail.unanswered_questions:
        for question in detail.unanswered_questions:
            decision.tasks.append(
                HumanTask(
                    visit_id=visit_id,
                    reason="unanswered_question",
                    priority=3,
                    note=question,
                )
            )
    return decision


def _match_rule(
    *,
    visit_id: str,
    is_waitlist: bool,
    booked_slot: str | None,
    keep_action: str,
    release_action: str,
    has_definite_tomorrow: bool,
    call: CallResult,
    detail: DetailResult | None,
) -> CaseDecision:
    # 1. urgent
    if call.outcome == "urgent" or (detail and detail.urgent):
        note = (detail.urgency_reason if detail and detail.urgency_reason else "Urgent safety issue reported.")
        return CaseDecision(
            visit_id=visit_id,
            visit_status="needs_human",
            booking_action=keep_action,  # type: ignore[arg-type]
            reason=f"Sent to human: {note}",
            tasks=[HumanTask(visit_id=visit_id, reason="urgent_safety", priority=1, note=note)],
        )

    # 2. do_not_call
    if call.outcome == "do_not_call" or (detail and detail.do_not_call):
        return CaseDecision(
            visit_id=visit_id,
            visit_status="needs_human",
            booking_action=keep_action,  # type: ignore[arg-type]
            reason="Sent to human: customer requested do not call.",
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="do_not_call",
                    priority=2,
                    note="Customer asked not to be called again.",
                )
            ],
        )

    # 3. cancelled (key 2 or spoken)
    if call.outcome == "cancel" or (detail and detail.cancelled):
        if is_waitlist:
            return CaseDecision(
                visit_id=visit_id,
                visit_status="waitlisted",
                booking_action="none",
                reason="Remains waitlisted: customer declined the offered slot.",
            )
        return CaseDecision(
            visit_id=visit_id,
            visit_status="cancelled",
            booking_action="release",
            reason="Slot released: customer cancelled the visit.",
        )

    # 4. not_home and no definite new slot tomorrow
    if detail and detail.not_home and not has_definite_tomorrow:
        reason = (
            "No slot booked: customer will not be home."
            if is_waitlist
            else "Slot released: customer will not be home."
        )
        return CaseDecision(
            visit_id=visit_id,
            visit_status="reschedule_pending",
            booking_action=release_action,  # type: ignore[arg-type]
            reason=reason,
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="not_home_reschedule",
                    priority=3,
                    note=f"Customer not home; reply: {detail.time_text or 'no new slot given'}.",
                )
            ],
        )

    # 5. no_answer after 2 attempts
    if call.outcome == "no_answer":
        if is_waitlist:
            return CaseDecision(
                visit_id=visit_id,
                visit_status="waitlisted",
                booking_action="none",
                reason="Remains waitlisted: no answer after 2 attempts.",
            )
        return CaseDecision(
            visit_id=visit_id,
            visit_status="unconfirmed",
            booking_action="keep",
            reason="Unconfirmed: no answer after 2 attempts.",
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="no_answer",
                    priority=2,
                    note="Customer did not answer after 2 attempts.",
                )
            ],
        )

    # 6. invalid_input 3 times (waitlist silence stays waitlisted with no task)
    if call.outcome == "invalid_input":
        if is_waitlist and not call.keys:
            return CaseDecision(
                visit_id=visit_id,
                visit_status="waitlisted",
                booking_action="none",
                reason="Remains waitlisted: silence on offered call.",
            )
        return CaseDecision(
            visit_id=visit_id,
            visit_status="needs_human",
            booking_action=keep_action,  # type: ignore[arg-type]
            reason="Sent to human: invalid menu input 3 times.",
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="wrong_key",
                    priority=3,
                    note=f"Invalid menu input 3 times: {call.keys or 'silence'}.",
                )
            ],
        )

    # 7. llm_failed
    if detail and detail.llm_failed:
        return CaseDecision(
            visit_id=visit_id,
            visit_status="needs_human",
            booking_action=keep_action,  # type: ignore[arg-type]
            reason="Sent to human: LLM failed to analyze customer reply.",
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="llm_failure",
                    priority=2,
                    note="LLM unavailable during detail collection.",
                )
            ],
        )

    # 8. preferred_day = another_day (whatever intent is)
    if detail and detail.preferred_day == "another_day":
        reason = (
            "No slot booked: customer requested another day."
            if is_waitlist
            else "Slot released: customer requested another day."
        )
        return CaseDecision(
            visit_id=visit_id,
            visit_status="reschedule_pending",
            booking_action=release_action,  # type: ignore[arg-type]
            reason=reason,
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="not_home_reschedule",
                    priority=3,
                    note=f"Customer asked for another day ({detail.time_text or 'unspecified'}).",
                )
            ],
        )

    # 9. slot_certainty vague, or reschedule with no slot (unless slot_unavailable already flagged)
    if not (detail and detail.slot_unavailable) and (
        (detail and detail.slot_certainty == "vague")
        or (call.outcome == "reschedule" and not has_definite_tomorrow)
    ):
        suggested = detail.suggested_slot if detail else None
        if suggested:
            note = f"Unclear time '{detail.time_text or ''}'; suggested_slot={suggested}."
            reason = f"Sent to human: unclear slot preference (suggested {suggested})."
        else:
            note = "Reschedule requested without a definite time slot."
            reason = "Sent to human: no definite time slot provided."
        return CaseDecision(
            visit_id=visit_id,
            visit_status="needs_human",
            booking_action=keep_action,  # type: ignore[arg-type]
            reason=reason,
            tasks=[HumanTask(visit_id=visit_id, reason="unclear_slot", priority=3, note=note)],
        )

    # 10. slot_unavailable
    if detail and detail.slot_unavailable:
        return CaseDecision(
            visit_id=visit_id,
            visit_status="needs_human",
            booking_action=keep_action,  # type: ignore[arg-type]
            reason="Sent to human: requested slot is unavailable.",
            tasks=[
                HumanTask(
                    visit_id=visit_id,
                    reason="slot_unavailable",
                    priority=3,
                    note=f"Requested slot {detail.preferred_slot or 'unknown'} unavailable.",
                )
            ],
        )

    # 11. definite slot differs from booked slot
    if has_definite_tomorrow and detail and detail.preferred_slot != booked_slot:
        target = detail.preferred_slot
        if is_waitlist:
            return CaseDecision(
                visit_id=visit_id,
                visit_status="confirmed",
                booking_action="create",
                target_slot=target,
                reason=f"Waitlist confirmed: booked {_slot_label(target)}.",
            )
        return CaseDecision(
            visit_id=visit_id,
            visit_status="confirmed",
            booking_action="move",
            target_slot=target,
            reason=f"Confirmed and moved: {_slot_label(booked_slot)} to {_slot_label(target)}.",
        )

    # 12. otherwise
    target = (detail.preferred_slot if has_definite_tomorrow and detail else None) or booked_slot
    if is_waitlist:
        return CaseDecision(
            visit_id=visit_id,
            visit_status="confirmed",
            booking_action="create",
            target_slot=target,
            reason=f"Waitlist confirmed: booked {_slot_label(target)}.",
        )
    if call.outcome == "confirm":
        reason = f"Confirmed: customer pressed 1 and kept {_slot_label(target)}."
    else:
        reason = f"Confirmed: kept {_slot_label(target)}."
    return CaseDecision(
        visit_id=visit_id,
        visit_status="confirmed",
        booking_action="confirm",
        target_slot=target,
        reason=reason,
    )
