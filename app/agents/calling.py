"""Deterministic calling agent for outbound confirmation calls."""

from typing import Any

from langsmith import traceable

from app.channels.base import CustomerChannel
from app.models import CallResult, MAX_CALL_ATTEMPTS, MAX_KEY_TRIES, Turn
from app.services import records, safety

SLOT_LABELS: dict[str, str] = {
    "S1": "09:00-11:00",
    "S2": "11:00-13:00",
    "S3": "14:00-16:00",
    "S4": "16:00-18:00",
}

MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
CONFIRM = "Thank you, your visit is noted. I need a few details."
CANCEL = "Your visit for tomorrow is cancelled. Thank you for telling us."
RESCHEDULE = "Sure, let us find a better time. I need a few details."
WRONG_KEY = "Sorry, that is not a valid option."
GIVE_UP = "I will ask our team member to call you. Thank you."
DNC = "Understood. We will not call you again. Our team will check your booking."
URGENT = (
    "Please stop using the appliance and switch off its power if it is safe to "
    "do so. If you see smoke or fire, leave the area and call 112. Our team "
    "will call you right away."
)

_KEY_ACTIONS: dict[str, tuple[str, str]] = {
    "1": ("confirm", CONFIRM),
    "2": ("cancel", CANCEL),
    "3": ("reschedule", RESCHEDULE),
}


def _build_greeting(visit: dict[str, Any]) -> str:
    """Format the opening greeting using customer name, appliance, and booked slot."""
    name = visit.get("customer_name") or visit.get("name") or "customer"
    appliance = visit.get("appliance") or "appliance"
    slot_code = visit.get("slot_code") or visit.get("slot")
    if slot_code and slot_code in SLOT_LABELS:
        return (
            f"Hello {name}, this is a confirmation call for your {appliance} "
            f"repair visit tomorrow between {SLOT_LABELS[slot_code]}."
        )
    return (
        f"Hello {name}, this is a call about your waitlisted {appliance} "
        "repair visit for tomorrow."
    )


@traceable(name="calling.run_call")
def run_call(
    visit: dict[str, Any],
    channel: CustomerChannel,
    run_id: str = "default",
) -> CallResult:
    """Dial the customer, read the IVR menu, handle input deterministically, and log responses."""
    visit_id: str = visit["id"]
    transcript: list[Turn] = []
    keys: list[str] = []

    def say(text: str) -> None:
        channel.say(text)
        transcript.append(Turn(speaker="agent", text=text))

    attempt = 0
    for attempt in range(1, MAX_CALL_ATTEMPTS + 1):
        if channel.dial(visit_id, attempt):
            break
        records.save_response(run_id, visit_id, attempt, "no_answer", None)
    else:
        return CallResult(
            visit_id=visit_id,
            outcome="no_answer",
            attempts=attempt,
            keys=[],
            transcript=transcript,
        )

    say(_build_greeting(visit))
    say(MENU)

    for tries in range(1, MAX_KEY_TRIES + 1):
        raw = channel.listen()
        cleaned = ""
        if raw is not None:
            cleaned = raw.strip()
            transcript.append(Turn(speaker="customer", text=raw))
            keys.append(raw)

        flag = safety.screen(cleaned) if cleaned else None
        if flag == "urgent":
            records.save_response(run_id, visit_id, attempt, "urgent", raw)
            say(URGENT)
            return CallResult(
                visit_id=visit_id,
                outcome="urgent",
                attempts=attempt,
                keys=keys,
                transcript=transcript,
            )
        if flag == "do_not_call":
            records.save_response(run_id, visit_id, attempt, "do_not_call", raw)
            say(DNC)
            return CallResult(
                visit_id=visit_id,
                outcome="do_not_call",
                attempts=attempt,
                keys=keys,
                transcript=transcript,
            )

        if cleaned in _KEY_ACTIONS:
            outcome, reply = _KEY_ACTIONS[cleaned]
            records.save_response(run_id, visit_id, attempt, outcome, raw)
            say(reply)
            return CallResult(
                visit_id=visit_id,
                outcome=outcome,  # type: ignore[arg-type]
                attempts=attempt,
                keys=keys,
                transcript=transcript,
            )

        records.save_response(run_id, visit_id, attempt, "invalid_input", raw)
        if tries < MAX_KEY_TRIES:
            say(WRONG_KEY)
            say(MENU)

    say(GIVE_UP)
    return CallResult(
        visit_id=visit_id,
        outcome="invalid_input",
        attempts=attempt,
        keys=keys,
        transcript=transcript,
    )
