"""Shared Pydantic v2 models matching specs/00-contracts.md."""

from typing import Literal

from pydantic import BaseModel, Field

SlotCode = Literal["S1", "S2", "S3", "S4"]
CallOutcome = Literal[
    "confirm",
    "cancel",
    "reschedule",
    "no_answer",
    "invalid_input",
    "do_not_call",
    "urgent",
]
VisitStatus = Literal[
    "scheduled",
    "waitlisted",
    "confirmed",
    "cancelled",
    "reschedule_pending",
    "unconfirmed",
    "needs_human",
]
BookingStatus = Literal["held", "confirmed", "released"]
TaskReason = Literal[
    "urgent_safety",
    "do_not_call",
    "wrong_key",
    "no_answer",
    "unclear_slot",
    "unanswered_question",
    "not_home_reschedule",
    "slot_unavailable",
    "llm_failure",
]

MAX_CALL_ATTEMPTS = 2
MAX_KEY_TRIES = 3
MAX_DETAIL_TURNS = 8


class TurnAnalysis(BaseModel):
    """LLM structured output for one customer reply."""

    intent: Literal[
        "answer",
        "question",
        "not_home",
        "cancel",
        "reschedule",
        "do_not_call",
        "unclear",
    ]
    appliance_problem: str | None = None
    address_landmark: str | None = None
    preferred_slot: SlotCode | None = None
    slot_certainty: Literal["certain", "vague", "none"] = "none"
    suggested_slot: SlotCode | None = None
    preferred_day: Literal["tomorrow", "another_day"] | None = None
    urgent: bool = False
    urgency_reason: str | None = None
    question: str | None = None
    language: Literal["en", "hi", "hinglish"] = "en"


class Turn(BaseModel):
    """Single spoken/typed turn in a call transcript."""

    speaker: Literal["agent", "customer"]
    text: str


class CallResult(BaseModel):
    """Outcome of the calling agent step."""

    visit_id: str
    outcome: CallOutcome
    attempts: int
    keys: list[str]
    transcript: list[Turn]


class DetailResult(BaseModel):
    """Collected details from the detail agent conversation."""

    visit_id: str
    appliance_problem: str | None = None
    address_landmark: str | None = None
    preferred_slot: SlotCode | None = None
    slot_certainty: Literal["certain", "vague", "none"] = "none"
    suggested_slot: SlotCode | None = None
    preferred_day: Literal["tomorrow", "another_day"] | None = None
    time_text: str | None = None
    language: Literal["en", "hi", "hinglish"] = "en"
    urgent: bool = False
    urgency_reason: str | None = None
    not_home: bool = False
    cancelled: bool = False
    do_not_call: bool = False
    slot_unavailable: bool = False
    llm_failed: bool = False
    unanswered_questions: list[str] = Field(default_factory=list)
    transcript: list[Turn] = Field(default_factory=list)


class HumanTask(BaseModel):
    """Task queued for human follow-up."""

    visit_id: str
    reason: TaskReason
    priority: int
    note: str


class CaseDecision(BaseModel):
    """Deterministic triage outcome for a visit."""

    visit_id: str
    visit_status: VisitStatus
    booking_action: Literal["keep", "confirm", "move", "release", "create", "none"]
    target_slot: SlotCode | None = None
    reason: str
    tasks: list[HumanTask] = Field(default_factory=list)
