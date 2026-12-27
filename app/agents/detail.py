"""Detail collection agent using one structured LLM call per customer reply."""

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from app.agents.calling import CANCEL, DNC, GIVE_UP, SLOT_LABELS, URGENT
from app.channels.base import CustomerChannel
from app.llm import structured
from app.models import CallResult, DetailResult, MAX_DETAIL_TURNS, Turn, TurnAnalysis
from app.services import booking, rag, safety

SAMPLES_PATH = Path(__file__).resolve().parents[2] / "data" / "finetune_samples.jsonl"

NOT_HOME = "No problem. Would you like to cancel, or choose another time?"
Q_PROBLEM = "What problem are you facing with the appliance?"
Q_LANDMARK = "Please tell me a landmark near your address."
Q_SLOT_CONFIRM = "You are booked for {slot}. Does that time work, or do you prefer another?"
Q_SLOT_NEW = "What time tomorrow suits you? 9-11, 11-1, 2-4 or 4-6?"
SLOT_FULL = "Sorry, {slot} is full. Free times are {free}. Would any of these work?"
CLOSE = "Thank you. Goodbye."

_SYSTEM_PROMPT = (
    "Convert ONE customer reply into a TurnAnalysis JSON object.\n"
    "Slots: S1 = 09:00-11:00, S2 = 11:00-13:00, S3 = 14:00-16:00, S4 = 16:00-18:00. "
    "'tomorrow' is the default day unless the customer asks for another day (e.g. parso/next week -> another_day).\n"
    "Output appliance_problem and address_landmark in English; keep place names as said.\n"
    "Set preferred_slot ONLY for a definite choice. Words like 'maybe', 'sometime', 'around', "
    "'shayad', 'dekhte hain' mean vague: set slot_certainty='vague', leave preferred_slot=null, "
    "and set suggested_slot ('after lunch' suggests S3; 'shaam' or 'evening' suggests S4).\n"
    "'yes', 'haan', 'that works' in response to the slot-confirm question means "
    "preferred_slot = booked_slot, slot_certainty='certain', preferred_day='tomorrow'.\n"
    "'I will not be home' / 'main ghar pe nahi rahunga' means intent='not_home', even after a confirm.\n"
    "Never invent a value the customer did not say. "
    "If the customer describes a hazard (burning smell, smoke, fire, spark, electric shock, gas leak, "
    "jalne, dhuan, aag, current), set urgent=true and urgency_reason. "
    "If the customer asks a question, set intent='question' and copy the question into question. "
    "Detect language as 'en', 'hi', or 'hinglish'."
)


class LLMUnavailable(Exception):
    """Raised when the LLM fails twice to analyze a customer reply."""


def _escape(text: str) -> str:
    """Escape braces so literal JSON examples survive ChatPromptTemplate formatting."""
    return text.replace("{", "{{").replace("}", "}}")


def _build_prompt() -> ChatPromptTemplate:
    """Build the TurnAnalysis prompt with rows 1-4 of finetune_samples.jsonl as few-shot."""
    messages: list[tuple[str, str]] = [("system", _SYSTEM_PROMPT)]
    lines = SAMPLES_PATH.read_text(encoding="utf-8").splitlines()[:4]
    for line in lines:
        msgs = json.loads(line)["messages"]
        messages.append(("human", _escape(msgs[1]["content"])))
        messages.append(("ai", _escape(msgs[2]["content"])))
    messages.append(
        (
            "human",
            "Booked slot: {booked_slot}\n"
            "Question asked: {question_asked}\n"
            "Recent history:\n{history}\n\n"
            "Customer reply: {reply}",
        )
    )
    return ChatPromptTemplate.from_messages(messages)


_PROMPT = _build_prompt()


def _injected_llm_failure(_payload: Any) -> TurnAnalysis:
    """Runnable target used by --inject-fault llm to simulate model failure."""
    raise RuntimeError("Injected fault: LLM unavailable")


def analyze(
    reply: str,
    question_asked: str,
    booked_slot: str | None,
    history: list[Turn],
    *,
    inject_fault: str | None = None,
) -> TurnAnalysis:
    """Analyze one customer reply into TurnAnalysis, retrying once before raising LLMUnavailable."""
    history_text = "\n".join(f"{t.speaker}: {t.text}" for t in history[-6:]) or "(none)"
    target = (
        RunnableLambda(_injected_llm_failure)
        if inject_fault == "llm"
        else structured(TurnAnalysis)
    )
    chain = _PROMPT | target
    payload = {
        "reply": reply,
        "question_asked": question_asked,
        "booked_slot": booked_slot or "none",
        "history": history_text,
    }
    for _ in range(2):
        try:
            return chain.invoke(payload)
        except Exception:
            continue
    raise LLMUnavailable("Failed to analyze customer reply after 2 attempts.")


def _clarify_message(suggested_slot: str | None) -> str:
    """Build a clarifying question tailored to the vague time window."""
    if suggested_slot in ("S1", "S2"):
        return "To be sure: 9 to 11, or 11 to 1?"
    if suggested_slot in ("S3", "S4"):
        return "To be sure: 2 to 4, or 4 to 6?"
    return "To be sure: 9 to 11, 11 to 1, 2 to 4, or 4 to 6?"


def _merge(result: DetailResult, analysis: TurnAnalysis, raw: str) -> bool:
    """Merge non-null extracted fields into result; return True if any field changed."""
    changed = False
    if analysis.appliance_problem:
        result.appliance_problem = analysis.appliance_problem
        changed = True
    if analysis.address_landmark:
        result.address_landmark = analysis.address_landmark
        changed = True
    if analysis.preferred_day:
        result.preferred_day = analysis.preferred_day
        changed = True
    if analysis.language != "en" or result.language == "en":
        result.language = analysis.language
    if analysis.preferred_slot is not None:
        result.preferred_slot = analysis.preferred_slot
        result.slot_certainty = "certain"
        result.suggested_slot = None
        result.time_text = raw
        changed = True
    elif analysis.slot_certainty == "vague" and result.slot_certainty != "certain":
        result.slot_certainty = "vague"
        if analysis.suggested_slot:
            result.suggested_slot = analysis.suggested_slot
        result.time_text = raw
        changed = True
    elif analysis.preferred_day == "another_day":
        result.time_text = raw
    return changed


def _pending_field(result: DetailResult, skipped: set[str]) -> str | None:
    """Return the next unresolved field in order: problem, landmark, slot."""
    if not result.appliance_problem and "problem" not in skipped:
        return "problem"
    if not result.address_landmark and "landmark" not in skipped:
        return "landmark"
    slot_done = (
        result.preferred_slot is not None
        or result.slot_certainty == "vague"
        or result.preferred_day == "another_day"
        or result.slot_unavailable
        or "slot" in skipped
    )
    return None if slot_done else "slot"


def _handle_stop(
    flag: str | None,
    analysis: TurnAnalysis | None,
    raw: str,
    result: DetailResult,
    say: Any,
) -> bool:
    """Apply urgent, DNC, or cancel stops; return True if the conversation must end."""
    if flag == "urgent" or (analysis and analysis.urgent):
        result.urgent = True
        result.urgency_reason = (analysis.urgency_reason if analysis and analysis.urgency_reason else raw)
        say(URGENT)
        return True
    if flag == "do_not_call" or (analysis and analysis.intent == "do_not_call"):
        result.do_not_call = True
        say(DNC)
        return True
    if analysis and analysis.intent == "cancel":
        result.cancelled = True
        say(CANCEL)
        return True
    return False


def _read_and_analyze(
    question: str,
    booked_slot: str | None,
    result: DetailResult,
    channel: CustomerChannel,
    say: Any,
    inject_fault: str | None = None,
) -> tuple[str | None, TurnAnalysis | None, bool]:
    """Listen once, screen safety, and run analyze(); returns (raw, analysis, ended)."""
    raw = channel.listen()
    if raw is None or not raw.strip():
        return None, None, False
    result.transcript.append(Turn(speaker="customer", text=raw))
    flag = safety.screen(raw)
    if flag is not None:
        _handle_stop(flag, None, raw, result, say)
        return raw, None, True
    try:
        if inject_fault is not None:
            analysis = analyze(raw, question, booked_slot, result.transcript, inject_fault=inject_fault)
        else:
            analysis = analyze(raw, question, booked_slot, result.transcript)
    except LLMUnavailable:
        result.llm_failed = True
        say(GIVE_UP)
        return raw, None, True
    if _handle_stop(None, analysis, raw, result, say):
        return raw, analysis, True
    return raw, analysis, False


def run_detail(
    visit: dict[str, Any],
    call: CallResult,
    channel: CustomerChannel,
    *,
    inject_fault: str | None = None,
) -> DetailResult:
    """Collect appliance problem, landmark, and slot over at most MAX_DETAIL_TURNS turns."""
    visit_id: str = visit["id"]
    booked_slot: str | None = visit.get("slot_code") or visit.get("slot")
    visit_date: date = visit.get("visit_date") or (date.today() + timedelta(days=1))
    slot_prompt = (
        Q_SLOT_CONFIRM.format(slot=SLOT_LABELS.get(booked_slot, booked_slot))
        if call.outcome == "confirm" and booked_slot
        else Q_SLOT_NEW
    )
    prompts = {"problem": Q_PROBLEM, "landmark": Q_LANDMARK, "slot": slot_prompt}
    result = DetailResult(visit_id=visit_id)
    skipped: set[str] = set()
    bad_tries = {"problem": 0, "landmark": 0, "slot": 0}
    clarified_vague = False
    offered_alt = False
    turns = 0

    def say(text: str) -> None:
        channel.say(text)
        result.transcript.append(Turn(speaker="agent", text=text))

    while turns < MAX_DETAIL_TURNS:
        field = _pending_field(result, skipped)
        if field is None:
            break
        question = prompts[field]
        say(question)
        raw, analysis, ended = _read_and_analyze(question, booked_slot, result, channel, say, inject_fault)
        turns += 1
        if ended:
            return result
        if raw is None or analysis is None:
            bad_tries[field] += 1
            if bad_tries[field] >= 2:
                skipped.add(field)
            continue

        if analysis.intent == "not_home":
            result.not_home = True
            _merge(result, analysis, raw)
            say(NOT_HOME)
            if turns >= MAX_DETAIL_TURNS:
                return result
            f_raw, f_analysis, f_ended = _read_and_analyze(NOT_HOME, booked_slot, result, channel, say, inject_fault)
            turns += 1
            if f_ended:
                return result
            if f_analysis and f_analysis.preferred_slot and f_analysis.slot_certainty == "certain" and f_analysis.preferred_day != "another_day":
                result.not_home = False
                _merge(result, f_analysis, f_raw or "")
            else:
                if f_raw and not result.time_text:
                    result.time_text = f_raw
                say(CLOSE)
                return result
            continue

        changed = _merge(result, analysis, raw)
        if analysis.question:
            rag_res = rag.answer(analysis.question)
            say(rag_res.text)
            if not rag_res.answerable:
                result.unanswered_questions.append(analysis.question)
            continue
        if analysis.intent == "unclear" and not changed:
            bad_tries[field] += 1
            if bad_tries[field] >= 2:
                skipped.add(field)
            continue

        if result.slot_certainty == "vague" and not clarified_vague and turns < MAX_DETAIL_TURNS:
            clarified_vague = True
            clarify_q = _clarify_message(result.suggested_slot)
            say(clarify_q)
            f_raw, f_analysis, f_ended = _read_and_analyze(clarify_q, booked_slot, result, channel, say, inject_fault)
            turns += 1
            if f_ended:
                return result
            if f_analysis and f_analysis.preferred_slot and f_analysis.slot_certainty == "certain":
                _merge(result, f_analysis, f_raw or "")

        if result.preferred_slot and result.slot_certainty == "certain" and result.preferred_slot != booked_slot and not offered_alt:
            free_map = booking.free_slots(visit_date)
            if not free_map.get(result.preferred_slot):
                available = [slot for slot, techs in free_map.items() if techs]
                if not available:
                    result.slot_unavailable = True
                    say(GIVE_UP)
                    return result
                offered_alt = True
                free_text = ", ".join(SLOT_LABELS[slot] for slot in available)
                full_q = SLOT_FULL.format(slot=SLOT_LABELS.get(result.preferred_slot, result.preferred_slot), free=free_text)
                say(full_q)
                if turns >= MAX_DETAIL_TURNS:
                    result.slot_unavailable = True
                    return result
                f_raw, f_analysis, f_ended = _read_and_analyze(full_q, booked_slot, result, channel, say, inject_fault)
                turns += 1
                if f_ended:
                    return result
                if f_analysis and f_analysis.preferred_slot and f_analysis.slot_certainty == "certain" and free_map.get(f_analysis.preferred_slot):
                    _merge(result, f_analysis, f_raw or "")
                else:
                    result.slot_unavailable = True

    say(CLOSE)
    return result
