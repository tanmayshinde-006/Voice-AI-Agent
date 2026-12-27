"""Tests for LangGraph orchestration, conditional routing, and human interrupts."""

from pathlib import Path

import pytest
from langgraph.types import Command

from app.channels.scripted import ScriptedChannel
from app.db.postgres import connect, init_db
from app.db.seed import seed
from app.graph.build import build_graph
from app.graph.state import RunContext, RunState

SCENARIOS = Path(__file__).resolve().parents[1] / "data" / "scenarios"


@pytest.fixture(autouse=True)
def reset_db() -> None:
    """Recreate schema and seed fresh mock data before each test."""
    init_db()
    seed()


def _state(
    run_id: str,
    visits: list[str],
    fill_waitlist: bool = False,
    waitlist_allowed: list[str] | None = None,
) -> RunState:
    return {
        "run_id": run_id,
        "queue": visits,
        "current": None,
        "call": None,
        "detail": None,
        "decision": None,
        "processed": [],
        "fill_waitlist": fill_waitlist,
        "waitlist_allowed": waitlist_allowed,
        "schedule": [],
    }


def test_case6_pauses_immediately_for_urgent_and_resumes() -> None:
    """Case 6 triggers urgent_handoff interrupt immediately and stays open after ack."""
    graph = build_graph()
    config = {"configurable": {"thread_id": "t-c6"}, "recursion_limit": 300}
    ctx = RunContext(channel=ScriptedChannel(SCENARIOS / "case6.json"), auto_approve=False)

    res1 = graph.invoke(_state("t-c6", ["V004"]), config=config, context=ctx)
    assert res1.get("__interrupt__")
    urgent_payload = res1["__interrupt__"][0].value
    assert urgent_payload["type"] == "urgent_handoff"
    assert urgent_payload["visit"] == "V004"
    assert urgent_payload["customer"] == "Imran Shaikh"

    res2 = graph.invoke(Command(resume={"note": "called customer"}), config=config, context=ctx)
    assert res2.get("__interrupt__")
    review_payload = res2["__interrupt__"][0].value
    assert review_payload["type"] == "human_review"
    assert review_payload["tasks"][0]["reason"] == "urgent_safety"
    assert "called customer" in review_payload["tasks"][0]["note"]

    res3 = graph.invoke(Command(resume={"resolutions": {}}), config=config, context=ctx)
    assert not res3.get("__interrupt__")
    assert len(res3["schedule"]) == 12


def test_pick_next_skips_do_not_call_customer() -> None:
    """A customer already flagged do_not_call must never be dialled."""
    with connect() as conn:
        conn.execute(
            "UPDATE customers SET do_not_call = TRUE "
            "WHERE id = (SELECT customer_id FROM visits WHERE id = 'V001')"
        )
    graph = build_graph()
    config = {"configurable": {"thread_id": "t-dnc"}, "recursion_limit": 300}
    ch = ScriptedChannel(SCENARIOS / "case1.json")
    ctx = RunContext(channel=ch, auto_approve=True)

    res = graph.invoke(_state("t-dnc", ["V001"]), config=config, context=ctx)
    assert res.get("__interrupt__")
    assert ch.said == []  # never dialled or greeted
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM call_responses WHERE visit_id = 'V001'").fetchone()["n"]
    assert count == 0
    graph.invoke(Command(resume={"resolutions": {}}), config=config, context=ctx)


def test_human_review_resolves_only_requested_tasks() -> None:
    """Resuming human_review with specific task IDs marks only those resolved."""
    graph = build_graph()
    config = {"configurable": {"thread_id": "t-c1"}, "recursion_limit": 300}
    ctx = RunContext(channel=ScriptedChannel(SCENARIOS / "case1.json"), auto_approve=False)

    res1 = graph.invoke(_state("t-c1", ["V001"]), config=config, context=ctx)
    tid = res1["__interrupt__"][0].value["tasks"][0]["id"]
    graph.invoke(Command(resume={"resolutions": {tid: "called back"}}), config=config, context=ctx)

    with connect() as conn:
        row = conn.execute("SELECT status, resolution FROM human_tasks WHERE id = %s", (tid,)).fetchone()
    assert row == {"status": "resolved", "resolution": "called back"}
