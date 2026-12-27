"""LangGraph workflow connecting calling, detail, decision, and human handoff."""

from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from app.agents import calling, decision, detail, handoff
from app.graph.state import RunContext, RunState
from app.models import CallResult, DetailResult
from app.services import records, triage


def pick_next(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Pop the next eligible visit from the queue, skipping do-not-call customers."""
    queue = list(state["queue"])
    processed = list(state["processed"])
    while queue:
        visit_id = queue.pop(0)
        visit = handoff.load_visit(visit_id)
        if visit["do_not_call"]:
            records.log_decision(
                state["run_id"],
                "pick_next",
                visit_id,
                visit["status"],
                "Skipped: customer is on do-not-call list.",
            )
            processed.append(visit_id)
            continue
        return {"queue": queue, "current": visit_id, "call": None, "detail": None, "decision": None, "processed": processed}
    return {"queue": [], "current": None, "call": None, "detail": None, "decision": None, "processed": processed}


def calling_agent(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Run the deterministic calling agent for the current visit."""
    assert state["current"] is not None
    visit = handoff.load_visit(state["current"])
    call = calling.run_call(visit, runtime.context.channel, run_id=state["run_id"])
    return {"call": call.model_dump()}


def detail_agent(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Run the detail collection agent after confirm or reschedule."""
    assert state["current"] is not None and state["call"] is not None
    visit = handoff.load_visit(state["current"])
    call = CallResult.model_validate(state["call"])
    detail_res = detail.run_detail(
        visit,
        call,
        runtime.context.channel,
        inject_fault=runtime.context.inject_fault,
    )
    return {"detail": detail_res.model_dump()}


def record_case(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Decide, apply booking/status changes, and persist transcript and extraction."""
    if runtime.context.inject_fault == "crash":
        raise RuntimeError("Injected fault: database unavailable while saving")
    assert state["current"] is not None and state["call"] is not None
    visit_id = state["current"]
    visit = handoff.load_visit(visit_id)
    call = CallResult.model_validate(state["call"])
    detail_res = DetailResult.model_validate(state["detail"]) if state["detail"] else None
    applied = decision.apply(state["run_id"], triage.decide(visit, call, detail_res))
    records.save_transcript(state["run_id"], visit_id, call.transcript + (detail_res.transcript if detail_res else []))
    if detail_res is not None:
        records.save_extraction(state["run_id"], detail_res)
    return {"decision": applied.model_dump(), "processed": [*state["processed"], visit_id]}


def urgent_handoff(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Pause immediately for an urgent safety case; save ack note only after resume."""
    assert state["current"] is not None and state["decision"] is not None
    visit = handoff.load_visit(state["current"])
    payload = {
        "type": "urgent_handoff",
        "visit": visit["id"],
        "customer": visit["customer_name"],
        "phone": visit["phone"],
        "reason": state["decision"]["reason"],
    }
    resume = interrupt(payload)
    note = resume.get("note", "") if isinstance(resume, dict) else str(resume)
    handoff.save_urgent_note(state["run_id"], visit["id"], note)
    return {}


def decision_agent(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Queue the next eligible waitlist candidate, or build the final schedule."""
    if state["fill_waitlist"]:
        candidate = decision.next_waitlist(state["waitlist_allowed"])
        if candidate is not None:
            return {"queue": [candidate], "current": None}
    schedule = decision.build_schedule(state["run_id"])
    return {"schedule": schedule, "current": None}


def human_review(state: RunState, runtime: Runtime[RunContext]) -> dict[str, Any]:
    """Pause with open tasks for operator review; resolve only tasks returned on resume."""
    tasks = handoff.load_open_tasks(state["run_id"])
    resume = interrupt({"type": "human_review", "run_id": state["run_id"], "tasks": tasks})
    if isinstance(resume, dict) and resume.get("resolutions"):
        handoff.resolve_tasks(resume["resolutions"])
    return {}


def _after_pick(state: RunState) -> str:
    return "calling_agent" if state["current"] else "decision_agent"


def _after_call(state: RunState) -> str:
    assert state["call"] is not None
    return "detail_agent" if state["call"]["outcome"] in ("confirm", "reschedule") else "record_case"


def _after_record(state: RunState) -> str:
    tasks = (state["decision"] or {}).get("tasks", [])
    return "urgent_handoff" if any(t["reason"] == "urgent_safety" for t in tasks) else "pick_next"


def _after_decision(state: RunState) -> str:
    return "pick_next" if state["queue"] else "human_review"


def build_graph() -> Any:
    """Compile the voice repair StateGraph with an in-memory checkpointer."""
    builder = StateGraph(RunState, context_schema=RunContext)
    builder.add_node("pick_next", pick_next)
    builder.add_node("calling_agent", calling_agent)
    builder.add_node("detail_agent", detail_agent)
    builder.add_node("record_case", record_case)
    builder.add_node("urgent_handoff", urgent_handoff)
    builder.add_node("decision_agent", decision_agent)
    builder.add_node("human_review", human_review)

    builder.add_edge(START, "pick_next")
    builder.add_conditional_edges("pick_next", _after_pick, {"calling_agent": "calling_agent", "decision_agent": "decision_agent"})
    builder.add_conditional_edges("calling_agent", _after_call, {"detail_agent": "detail_agent", "record_case": "record_case"})
    builder.add_edge("detail_agent", "record_case")
    builder.add_conditional_edges("record_case", _after_record, {"urgent_handoff": "urgent_handoff", "pick_next": "pick_next"})
    builder.add_edge("urgent_handoff", "pick_next")
    builder.add_conditional_edges("decision_agent", _after_decision, {"pick_next": "pick_next", "human_review": "human_review"})
    builder.add_edge("human_review", END)
    return builder.compile(checkpointer=InMemorySaver())
