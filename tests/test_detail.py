"""Unit tests for the detail agent conversation loop using a fake analyser."""

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.agents import detail
from app.agents.calling import DNC, GIVE_UP, URGENT
from app.channels.scripted import ScriptedChannel
from app.models import CallResult, TurnAnalysis
from app.services.rag import NO_ANSWER_KNOWN, RagAnswer

SCENARIOS = Path(__file__).resolve().parents[1] / "data" / "scenarios"


def _call(visit_id: str, outcome: str = "confirm") -> CallResult:
    return CallResult(visit_id=visit_id, outcome=outcome, attempts=1, keys=["1"], transcript=[])  # type: ignore[arg-type]


def _fake_analyze(mapping: dict[str, TurnAnalysis]):
    def _fn(reply: str, question_asked: str, booked_slot: str | None, history: list[Any]) -> TurnAnalysis:
        return mapping[reply]
    return _fn


def _inline_channel(tmp_path: Path, visit_id: str, replies: list[str]) -> ScriptedChannel:
    path = tmp_path / f"{visit_id}.json"
    path.write_text(
        json.dumps({"name": visit_id, "visits": [visit_id], "scripts": {visit_id: {"attempts": [{"answered": True}], "keys": [], "replies": replies}}}),
        encoding="utf-8",
    )
    return ScriptedChannel(path)


def test_case3_not_home_after_confirm(monkeypatch: pytest.MonkeyPatch) -> None:
    """case3.json ends with not_home=True even though key 1 was pressed."""
    monkeypatch.setattr(detail, "analyze", _fake_analyze({
        "Actually, I will not be home": TurnAnalysis(intent="not_home"),
        "I will tell you later": TurnAnalysis(intent="unclear"),
    }))
    ch = ScriptedChannel(SCENARIOS / "case3.json")
    assert ch.dial("V002", 1) is True
    assert ch.listen() == "1"  # consume menu key
    res = detail.run_detail({"id": "V002", "slot_code": "S1"}, _call("V002", "confirm"), ch)
    assert res.not_home is True
    assert res.cancelled is False
    assert detail.NOT_HOME in ch.said


def test_case4_vague_time_clarifies_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """case4.json asks CLARIFY_SLOT once and stays vague with suggested_slot S3."""
    monkeypatch.setattr(detail, "analyze", _fake_analyze({
        "Fridge is not cooling": TurnAnalysis(intent="answer", appliance_problem="Fridge not cooling"),
        "Opposite City Bank": TurnAnalysis(intent="answer", address_landmark="Opposite City Bank"),
        "Come sometime after lunch, maybe": TurnAnalysis(
            intent="answer", slot_certainty="vague", suggested_slot="S3", preferred_day="tomorrow"
        ),
        "Not sure, whenever": TurnAnalysis(intent="unclear"),
    }))
    ch = ScriptedChannel(SCENARIOS / "case4.json")
    ch.dial("V005", 1)
    ch.listen()
    res = detail.run_detail({"id": "V005", "slot_code": "S2"}, _call("V005", "confirm"), ch)
    assert res.appliance_problem == "Fridge not cooling"
    assert res.address_landmark == "Opposite City Bank"
    assert res.preferred_slot is None
    assert res.slot_certainty == "vague"
    assert res.suggested_slot == "S3"
    assert res.time_text == "Come sometime after lunch, maybe"
    assert "To be sure: 2 to 4, or 4 to 6?" in ch.said


def test_case5_full_slot_offers_alternative(monkeypatch: pytest.MonkeyPatch) -> None:
    """case5.json offers free slots when S2 is full and accepts S4."""
    monkeypatch.setattr(detail, "analyze", _fake_analyze({
        "Washing machine is not spinning": TurnAnalysis(intent="answer", appliance_problem="Washing machine not spinning"),
        "Behind the petrol pump": TurnAnalysis(intent="answer", address_landmark="Behind the petrol pump"),
        "11 to 1 please": TurnAnalysis(intent="answer", preferred_slot="S2", slot_certainty="certain", preferred_day="tomorrow"),
        "Okay, 4 to 6 is fine": TurnAnalysis(intent="answer", preferred_slot="S4", slot_certainty="certain", preferred_day="tomorrow"),
    }))
    monkeypatch.setattr(detail.booking, "free_slots", lambda _d: {"S1": [], "S2": [], "S3": ["T3"], "S4": ["T2"]})
    ch = ScriptedChannel(SCENARIOS / "case5.json")
    ch.dial("V007", 1)
    ch.listen()
    visit = {"id": "V007", "slot_code": "S3", "visit_date": date.today() + timedelta(days=1)}
    res = detail.run_detail(visit, _call("V007", "reschedule"), ch)
    assert res.preferred_slot == "S4"
    assert res.slot_certainty == "certain"
    assert res.slot_unavailable is False
    assert any("11:00-13:00 is full" in msg and "16:00-18:00" in msg for msg in ch.said)


def test_case7_question_and_collects_all_details(monkeypatch: pytest.MonkeyPatch) -> None:
    """case7.json records the unanswered question and still collects all details."""
    monkeypatch.setattr(detail, "analyze", _fake_analyze({
        "How much will the repair cost?": TurnAnalysis(intent="question", question="How much will the repair cost?"),
        "AC is not cooling": TurnAnalysis(intent="answer", appliance_problem="AC not cooling"),
        "Near the Shiv temple": TurnAnalysis(intent="answer", address_landmark="Near the Shiv temple"),
        "Yes, that time is fine": TurnAnalysis(intent="answer", preferred_slot="S2", slot_certainty="certain", preferred_day="tomorrow"),
    }))
    monkeypatch.setattr(detail.rag, "answer", lambda _q: RagAnswer(answerable=False, text=NO_ANSWER_KNOWN, sources=[]))
    ch = ScriptedChannel(SCENARIOS / "case7.json")
    ch.dial("V006", 1)
    ch.listen()
    res = detail.run_detail({"id": "V006", "slot_code": "S2"}, _call("V006", "confirm"), ch)
    assert res.unanswered_questions == ["How much will the repair cost?"]
    assert res.appliance_problem == "AC not cooling"
    assert res.address_landmark == "Near the Shiv temple"
    assert res.preferred_slot == "S2"
    assert res.slot_certainty == "certain"
    assert NO_ANSWER_KNOWN in ch.said


def test_case6_safety_screen_stops_without_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Urgent phrase triggers safety.screen() and ends immediately without calling analyze."""
    called = False

    def _boom(*_args: Any, **_kwargs: Any) -> TurnAnalysis:
        nonlocal called
        called = True
        raise AssertionError("analyze should not be called")

    monkeypatch.setattr(detail, "analyze", _boom)
    ch = ScriptedChannel(SCENARIOS / "case6.json")
    ch.dial("V004", 1)
    ch.listen()
    res = detail.run_detail({"id": "V004", "slot_code": "S2"}, _call("V004", "confirm"), ch)
    assert res.urgent is True
    assert called is False
    assert ch.said[-1] == URGENT


def test_dnc_and_llm_failure_and_skip_after_two_silences(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """DNC stops immediately; LLMUnavailable sets llm_failed; two silences skip a field."""
    ch_dnc = _inline_channel(tmp_path, "V008", ["Please stop calling me"])
    ch_dnc.dial("V008", 1)
    assert detail.run_detail({"id": "V008", "slot_code": "S3"}, _call("V008"), ch_dnc).do_not_call is True
    assert ch_dnc.said[-1] == DNC

    def _fail(*_args: Any, **_kwargs: Any) -> TurnAnalysis:
        raise detail.LLMUnavailable("down")

    monkeypatch.setattr(detail, "analyze", _fail)
    ch_err = _inline_channel(tmp_path, "V009", ["Chimney is loud"])
    ch_err.dial("V009", 1)
    res_err = detail.run_detail({"id": "V009", "slot_code": "S4"}, _call("V009"), ch_err)
    assert res_err.llm_failed is True
    assert ch_err.said[-1] == GIVE_UP

    ch_sil = _inline_channel(tmp_path, "V010", [])
    ch_sil.dial("V010", 1)
    res_sil = detail.run_detail({"id": "V010", "slot_code": "S4"}, _call("V010"), ch_sil)
    assert res_sil.appliance_problem is None
    assert res_sil.address_landmark is None
    assert res_sil.preferred_slot is None
    assert ch_sil.said[-1] == detail.CLOSE
