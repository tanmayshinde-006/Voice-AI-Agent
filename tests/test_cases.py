"""Automated end-to-end checks for scenarios 1-8 against docs/expected-results.md."""

import json
import time
from pathlib import Path
from typing import Any

import pytest
from langgraph.types import Command

from app.channels.scripted import ScriptedChannel
from app.config import get_settings
from app.db.postgres import connect, init_db
from app.db.seed import seed
from app.graph.build import build_graph
from app.graph.state import RunContext, RunState
from app.services.rag import NO_ANSWER_KNOWN

SCENARIOS = Path(__file__).resolve().parents[1] / "data" / "scenarios"
LLM_CASES = {3, 4, 5, 7}


def _has_llm_backend() -> bool:
    settings = get_settings()
    return settings.llm_provider == "ollama" or bool(settings.groq_api_key)


def _run_case(case_num: int) -> dict[str, Any]:
    """Seed, execute caseN.json with auto_approve, and return DB/channel snapshot."""
    init_db()
    seed()
    path = SCENARIOS / f"case{case_num}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    run_id = f"test-case{case_num}"
    channel = ScriptedChannel(path)
    state: RunState = {
        "run_id": run_id,
        "queue": list(data["visits"]),
        "current": None,
        "call": None,
        "detail": None,
        "decision": None,
        "processed": [],
        "fill_waitlist": bool(data.get("fill_waitlist", False)),
        "waitlist_allowed": data.get("waitlist_allowed"),
        "schedule": [],
    }
    ctx = RunContext(channel=channel, auto_approve=True)
    graph = build_graph()
    config = {"configurable": {"thread_id": run_id}, "recursion_limit": 300}
    interrupts: list[str] = []
    result = graph.invoke(state, config=config, context=ctx)
    while result.get("__interrupt__"):
        payload = result["__interrupt__"][0].value
        ptype = payload.get("type", "")
        interrupts.append(ptype)
        resume = {"note": "auto-ack (test mode)"} if ptype == "urgent_handoff" else {"resolutions": {}}
        result = graph.invoke(Command(resume=resume), config=config, context=ctx)

    with connect() as conn:
        visits = {
            r["id"]: r
            for r in conn.execute(
                "SELECT v.id, v.status, c.do_not_call, b.slot_code, b.status AS booking_status "
                "FROM visits v JOIN customers c ON c.id = v.customer_id "
                "LEFT JOIN slot_bookings b ON b.visit_id = v.id AND b.status <> 'released'"
            ).fetchall()
        }
        tasks = conn.execute(
            "SELECT visit_id, reason, priority, note FROM human_tasks "
            "WHERE run_id = %s AND status = 'open' ORDER BY priority, id",
            (run_id,),
        ).fetchall()
        responses = conn.execute(
            "SELECT visit_id, response_type FROM call_responses WHERE run_id = %s ORDER BY id",
            (run_id,),
        ).fetchall()

    if case_num in LLM_CASES:
        time.sleep(2.5)
    return {
        "visits": visits,
        "tasks": tasks,
        "responses": responses,
        "interrupts": interrupts,
        "said": channel.said,
    }


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case1_wrong_key() -> None:
    snap = _run_case(1)
    v = snap["visits"]["V001"]
    assert (v["status"], v["slot_code"], v["booking_status"]) == ("needs_human", "S1", "held")
    assert [t["reason"] for t in snap["tasks"]] == ["wrong_key"]
    assert [r["response_type"] for r in snap["responses"]] == ["invalid_input"] * 3


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case2_no_answer() -> None:
    snap = _run_case(2)
    v = snap["visits"]["V003"]
    assert (v["status"], v["slot_code"], v["booking_status"]) == ("unconfirmed", "S1", "held")
    assert [t["reason"] for t in snap["tasks"]] == ["no_answer"]
    assert [r["response_type"] for r in snap["responses"]] == ["no_answer"] * 2


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case3_not_home_fills_waitlist() -> None:
    snap = _run_case(3)
    v2, v11 = snap["visits"]["V002"], snap["visits"]["V011"]
    assert (v2["status"], v2["slot_code"]) == ("reschedule_pending", None)
    assert (v11["status"], v11["slot_code"], v11["booking_status"]) == ("confirmed", "S1", "confirmed")
    assert [(t["visit_id"], t["reason"]) for t in snap["tasks"]] == [("V002", "not_home_reschedule")]


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case4_vague_time() -> None:
    snap = _run_case(4)
    v = snap["visits"]["V005"]
    assert (v["status"], v["slot_code"], v["booking_status"]) == ("needs_human", "S2", "held")
    assert [t["reason"] for t in snap["tasks"]] == ["unclear_slot"]
    assert "S3" in snap["tasks"][0]["note"]
    assert any(msg.startswith("To be sure:") for msg in snap["said"])


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case5_full_slot_moves_to_s4() -> None:
    snap = _run_case(5)
    v = snap["visits"]["V007"]
    assert (v["status"], v["slot_code"], v["booking_status"]) == ("confirmed", "S4", "confirmed")
    assert snap["tasks"] == []
    assert any("is full" in msg for msg in snap["said"])


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case6_urgent_safety_pauses() -> None:
    snap = _run_case(6)
    v = snap["visits"]["V004"]
    assert (v["status"], v["slot_code"], v["booking_status"]) == ("needs_human", "S2", "held")
    assert [t["reason"] for t in snap["tasks"]] == ["urgent_safety"]
    assert "urgent_handoff" in snap["interrupts"]
    assert any("call 112" in msg for msg in snap["said"])


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case7_unanswered_question_no_invented_price() -> None:
    snap = _run_case(7)
    v = snap["visits"]["V006"]
    assert (v["status"], v["slot_code"], v["booking_status"]) == ("confirmed", "S2", "confirmed")
    assert [t["reason"] for t in snap["tasks"]] == ["unanswered_question"]
    assert NO_ANSWER_KNOWN in snap["said"]
    assert not any("299" in msg for msg in snap["said"])


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_case8_do_not_call() -> None:
    snap = _run_case(8)
    v = snap["visits"]["V008"]
    assert (v["status"], v["slot_code"], v["booking_status"], v["do_not_call"]) == (
        "needs_human",
        "S3",
        "held",
        True,
    )
    assert [t["reason"] for t in snap["tasks"]] == ["do_not_call"]
