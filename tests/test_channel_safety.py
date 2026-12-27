"""Unit tests for scripted/console channels and deterministic safety screening."""

from pathlib import Path

import pytest

from app.channels.console import ConsoleChannel
from app.channels.scripted import ScriptedChannel
from app.services.safety import screen

SCENARIOS = Path(__file__).resolve().parents[1] / "data" / "scenarios"


def test_scripted_channel_case1_keys_then_none() -> None:
    """case1.json answers on attempt 1 and yields '7' three times, then None."""
    channel = ScriptedChannel(SCENARIOS / "case1.json")
    assert channel.dial("V001", 1) is True
    assert [channel.listen() for _ in range(4)] == ["7", "7", "7", None]


def test_scripted_channel_missing_visit_and_unanswered() -> None:
    """Missing visit scripts do not answer; unanswered scripts return False."""
    channel = ScriptedChannel(SCENARIOS / "case2.json")
    assert channel.dial("V999", 1) is False
    assert channel.listen() is None
    assert channel.dial("V003", 1) is False
    assert channel.dial("V003", 2) is False


def test_scripted_channel_keys_before_replies_and_say() -> None:
    """keys are returned before replies, and say records printed lines."""
    channel = ScriptedChannel(SCENARIOS / "case6.json")
    assert channel.dial("V004", 1) is True
    assert channel.listen() == "1"
    assert (
        channel.listen()
        == "There is a burning smell coming from my washing machine"
    )
    assert channel.listen() is None
    channel.say("Hello")
    assert channel.said == ["Hello"]


def test_console_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    """ConsoleChannel maps y/n dial input and empty lines to None."""
    channel = ConsoleChannel()
    answers = iter(["y", "n", "hello", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    assert channel.dial("V001", 1) is True
    assert channel.dial("V001", 2) is False
    assert channel.listen() == "hello"
    assert channel.listen() is None


@pytest.mark.parametrize(
    "text",
    [
        "There is a burning smell coming from my washing machine",
        "I see smoke and sparks from the AC",
        "Fridge se jalne ki badbu aa rahi hai",
        "There is a gas leak in the kitchen",
        "Geyser me aag lag gayi",
        "Current lag raha hai machine se",
        "मशीन से धुआं निकल रहा है",
        "वायर से चिंगारी आ रही है",
        "मुझे करंट लग रहा है",
    ],
)
def test_screen_urgent_positive(text: str) -> None:
    """Known urgent phrases in English, Hinglish, and Hindi trigger 'urgent'."""
    assert screen(text) == "urgent"


@pytest.mark.parametrize(
    "text",
    [
        "Washing machine is not spinning",
        "Please come aage near the bus stand",
        "Keep it near the baag behind the temple",
        "Can we move the visit to tomorrow afternoon?",
        "AC thanda nahi kar raha hai",
        "I will be home after 4 pm",
    ],
)
def test_screen_urgent_negative(text: str) -> None:
    """Normal phrases and substring look-alikes do not trigger 'urgent'."""
    assert screen(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "Do not call me again",
        "Please don't call this number",
        "Stop calling me",
        "Mujhe call mat karo",
        "Phone mat karna please",
        "मुझे दोबारा कॉल मत करना",
        "कृपया फ़ोन मत कीजिए",
    ],
)
def test_screen_dnc_positive(text: str) -> None:
    """Opt-out phrases in English, Hinglish, and Hindi trigger 'do_not_call'."""
    assert screen(text) == "do_not_call"


@pytest.mark.parametrize(
    "text",
    [
        "Call me back at 4 pm please",
        "I called the technician yesterday",
        "Yes, that time works for me",
        "Please confirm tomorrow's visit",
        "कल सुबह आ जाइए",
    ],
)
def test_screen_dnc_negative(text: str) -> None:
    """Benign call-related phrases do not trigger 'do_not_call'."""
    assert screen(text) is None


def test_screen_urgent_takes_priority_over_dnc() -> None:
    """When both hazard and opt-out phrases appear, 'urgent' wins."""
    assert screen("There is smoke here, do not call me again") == "urgent"
