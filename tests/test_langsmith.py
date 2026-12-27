"""Tests for F09 LangSmith fault injection modes (crash and llm)."""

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


def _state(run_id: str, visit_id: str) -> RunState:
    return {
        "run_id": run_id,
        "queue": [visit_id],
        "current": None,
        "call": None,
        "detail": None,
        "decision": None,
        "processed": [],
        "fill_waitlist": False,
        "waitlist_allowed": None,
        "schedule": [],
    }


def test_inject_fault_crash_raises_before_db_write() -> None:
    """crash fault raises RuntimeError in record_case before writing visit or tasks."""
    graph = build_graph()
    config = {"configurable": {"thread_id": "t-crash"}, "recursion_limit": 300}
    ctx = RunContext(
        channel=ScriptedChannel(SCENARIOS / "case6.json"),
        auto_approve=True,
        inject_fault="crash",
    )
    with pytest.raises(RuntimeError, match="Injected fault: database unavailable while saving"):
        graph.invoke(_state("t-crash", "V004"), config=config, context=ctx)

    with connect() as conn:
        status = conn.execute("SELECT status FROM visits WHERE id = 'V004'").fetchone()["status"]
        tasks = conn.execute("SELECT COUNT(*) AS n FROM human_tasks WHERE run_id = 't-crash'").fetchone()["n"]
    assert status == "scheduled"
    assert tasks == 0


def test_inject_fault_llm_creates_llm_failure_task() -> None:
    """llm fault triggers graceful handling and queues an llm_failure human task."""
    graph = build_graph()
    config = {"configurable": {"thread_id": "t-llm"}, "recursion_limit": 300}
    ctx = RunContext(
        channel=ScriptedChannel(SCENARIOS / "case7.json"),
        auto_approve=True,
        inject_fault="llm",
    )
    res = graph.invoke(_state("t-llm", "V006"), config=config, context=ctx)
    assert res.get("__interrupt__")
    tasks = res["__interrupt__"][0].value["tasks"]
    assert [(t["visit_id"], t["reason"], t["priority"]) for t in tasks] == [
        ("V006", "llm_failure", 2)
    ]
    graph.invoke(Command(resume={"resolutions": {}}), config=config, context=ctx)
