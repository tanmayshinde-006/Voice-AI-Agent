"""Tests for the deterministic calling agent with ScriptedChannel and PostgreSQL."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.agents.calling import (
    CANCEL,
    CONFIRM,
    DNC,
    GIVE_UP,
    MENU,
    RESCHEDULE,
    URGENT,
    WRONG_KEY,
    run_call,
)
from app.channels.scripted import ScriptedChannel
from app.db.postgres import connect, init_db
from app.db.seed import seed

SCENARIOS = Path(__file__).resolve().parents[1] / "data" / "scenarios"


@pytest.fixture(autouse=True)
def reset_db() -> None:
    """Recreate schema and seed fresh mock data before each test."""
    init_db()
    seed()


def _make_channel(
    tmp_path: Path,
    visit_id: str,
    keys: list[str],
    attempts: list[dict[str, bool]] | None = None,
) -> ScriptedChannel:
    """Build a ScriptedChannel from an inline scenario written to tmp_path."""
    scenario = {
        "name": f"test-{visit_id}",
        "visits": [visit_id],
        "scripts": {
            visit_id: {
                "attempts": attempts or [{"answered": True}],
                "keys": keys,
                "replies": [],
            }
        },
    }
    path = tmp_path / f"{visit_id}.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")
    return ScriptedChannel(path)


def _responses(visit_id: str) -> list[dict[str, Any]]:
    """Fetch call_responses rows saved for visit_id in insertion order."""
    with connect() as conn:
        return conn.execute(
            "SELECT attempt, response_type, raw_input "
            "FROM call_responses WHERE visit_id = %s ORDER BY id",
            (visit_id,),
        ).fetchall()


@pytest.mark.parametrize(
    ("key", "expected_outcome", "expected_message"),
    [
        ("1", "confirm", CONFIRM),
        ("2", "cancel", CANCEL),
        ("3", "reschedule", RESCHEDULE),
    ],
)
def test_valid_keys(
    tmp_path: Path,
    key: str,
    expected_outcome: str,
    expected_message: str,
) -> None:
    """Keys 1, 2, and 3 map deterministically to confirm, cancel, and reschedule."""
    visit = {"id": "V001", "customer_name": "Asha Verma", "appliance": "washing machine", "slot_code": "S1"}
    channel = _make_channel(tmp_path, "V001", [key])
    result = run_call(visit, channel, run_id="r-test")

    assert result.outcome == expected_outcome
    assert result.attempts == 1
    assert result.keys == [key]
    assert channel.said[-1] == expected_message
    rows = _responses("V001")
    assert rows == [{"attempt": 1, "response_type": expected_outcome, "raw_input": key}]


def test_wrong_key_then_confirm(tmp_path: Path) -> None:
    """One invalid key repeats the menu, then '1' confirms."""
    visit = {"id": "V001", "customer_name": "Asha Verma", "appliance": "washing machine", "slot_code": "S1"}
    channel = _make_channel(tmp_path, "V001", ["9", "1"])
    result = run_call(visit, channel, run_id="r-test")

    assert result.outcome == "confirm"
    assert result.keys == ["9", "1"]
    assert WRONG_KEY in channel.said
    assert channel.said.count(MENU) == 2
    assert channel.said[-1] == CONFIRM
    assert _responses("V001") == [
        {"attempt": 1, "response_type": "invalid_input", "raw_input": "9"},
        {"attempt": 1, "response_type": "confirm", "raw_input": "1"},
    ]


def test_three_wrong_keys_case1() -> None:
    """case1.json repeats the menu and saves three invalid_input rows."""
    visit = {"id": "V001", "customer_name": "Asha Verma", "appliance": "washing machine", "slot_code": "S1"}
    channel = ScriptedChannel(SCENARIOS / "case1.json")
    result = run_call(visit, channel, run_id="r-case1")

    assert result.outcome == "invalid_input"
    assert result.attempts == 1
    assert result.keys == ["7", "7", "7"]
    assert channel.said.count(MENU) == 3
    assert channel.said.count(WRONG_KEY) == 2
    assert channel.said[-1] == GIVE_UP
    assert _responses("V001") == [
        {"attempt": 1, "response_type": "invalid_input", "raw_input": "7"},
        {"attempt": 1, "response_type": "invalid_input", "raw_input": "7"},
        {"attempt": 1, "response_type": "invalid_input", "raw_input": "7"},
    ]


def test_no_answer_case2() -> None:
    """case2.json makes two attempts and saves two no_answer rows."""
    visit = {"id": "V003", "customer_name": "Meena Joshi", "appliance": "geyser", "slot_code": "S1"}
    channel = ScriptedChannel(SCENARIOS / "case2.json")
    result = run_call(visit, channel, run_id="r-case2")

    assert result.outcome == "no_answer"
    assert result.attempts == 2
    assert result.keys == []
    assert result.transcript == []
    assert _responses("V003") == [
        {"attempt": 1, "response_type": "no_answer", "raw_input": None},
        {"attempt": 2, "response_type": "no_answer", "raw_input": None},
    ]


def test_dnc_case8() -> None:
    """case8.json detects do-not-call phrase and stops immediately."""
    visit = {"id": "V008", "customer_name": "Joseph Dsouza", "appliance": "TV", "slot_code": "S3"}
    channel = ScriptedChannel(SCENARIOS / "case8.json")
    result = run_call(visit, channel, run_id="r-case8")

    assert result.outcome == "do_not_call"
    assert result.attempts == 1
    assert result.keys == ["Do not call me again"]
    assert channel.said[-1] == DNC
    assert _responses("V008") == [
        {"attempt": 1, "response_type": "do_not_call", "raw_input": "Do not call me again"},
    ]


def test_urgent_phrase_at_menu(tmp_path: Path) -> None:
    """An urgent phrase at the menu triggers the safety message and urgent outcome."""
    visit = {"id": "V004", "customer_name": "Imran Shaikh", "appliance": "washing machine", "slot_code": "S2"}
    channel = _make_channel(tmp_path, "V004", ["There is smoke from my machine"])
    result = run_call(visit, channel, run_id="r-urgent")

    assert result.outcome == "urgent"
    assert result.attempts == 1
    assert channel.said[-1] == URGENT
    assert _responses("V004") == [
        {"attempt": 1, "response_type": "urgent", "raw_input": "There is smoke from my machine"},
    ]


def test_silence_three_times_gives_up(tmp_path: Path) -> None:
    """Silence is treated as invalid_input and gives up after three tries."""
    visit = {"id": "V001", "customer_name": "Asha Verma", "appliance": "washing machine", "slot_code": "S1"}
    channel = _make_channel(tmp_path, "V001", [])
    result = run_call(visit, channel, run_id="r-silence")

    assert result.outcome == "invalid_input"
    assert result.keys == []
    assert channel.said[-1] == GIVE_UP
    assert _responses("V001") == [
        {"attempt": 1, "response_type": "invalid_input", "raw_input": None},
        {"attempt": 1, "response_type": "invalid_input", "raw_input": None},
        {"attempt": 1, "response_type": "invalid_input", "raw_input": None},
    ]
