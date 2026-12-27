"""Command-line interface for the voice repair agent."""

import argparse
import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.tracers.langchain import wait_for_all_tracers
from langgraph.types import Command

from app.agents import handoff
from app.channels.console import ConsoleChannel
from app.channels.scripted import ScriptedChannel
from app.config import get_settings
from app.db.mongo import DECISIONS, EXTRACTIONS, TRANSCRIPTS, get_db
from app.db.postgres import connect, init_db
from app.db.seed import seed
from app.graph.build import build_graph
from app.graph.state import RunContext, RunState

ROOT = Path(__file__).resolve().parents[1]
QUERIES_PATH = ROOT / "docs" / "queries.sql"
SCENARIOS_DIR = ROOT / "data" / "scenarios"


def _print_table(rows: list[dict[str, Any]]) -> None:
    """Render dict rows as a plain aligned ASCII table."""
    if not rows:
        print("(no rows)")
        return
    headers = list(rows[0].keys())
    cells = [["" if row[h] is None else str(row[h]) for h in headers] for row in rows]
    widths = [max(len(h), *(len(row[i]) for row in cells)) for i, h in enumerate(headers)]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print("-+-".join("-" * w for w in widths))
    for row in cells:
        print(fmt.format(*row))


def _show_schedule() -> None:
    """Execute docs/queries.sql and print the seeded schedule as a table."""
    sql = QUERIES_PATH.read_text(encoding="utf-8")
    with connect() as conn:
        rows = conn.execute(sql).fetchall()
    _print_table(rows)


def _prompt_resume(payload: dict[str, Any], auto_approve: bool) -> dict[str, Any]:
    """Build a resume payload interactively or automatically in test mode."""
    print("\n--- HUMAN INTERRUPT ---")
    print(json.dumps(payload, indent=2, default=str))
    if payload.get("type") == "urgent_handoff":
        if auto_approve:
            print("Auto-ack (test mode).")
            return {"note": "auto-ack (test mode)"}
        note = input("Urgent ack note: ").strip() or "acknowledged"
        return {"note": note}
    if auto_approve:
        print("Auto-ack (test mode); tasks remain open.")
        return {"resolutions": {}}
    raw = input("Resolve task IDs (comma-separated, blank to keep open): ").strip()
    if not raw:
        return {"resolutions": {}}
    res_note = input("Resolution note: ").strip() or "resolved"
    return {"resolutions": {tid.strip(): res_note for tid in raw.split(",") if tid.strip()}}


def _run_graph(
    run_id: str,
    state: RunState,
    context: RunContext,
    run_name: str,
) -> dict[str, Any]:
    """Invoke the compiled graph with LangSmith metadata and loop through interrupts."""
    get_settings()
    graph = build_graph()
    config = {
        "configurable": {"thread_id": run_id},
        "recursion_limit": 300,
        "run_name": run_name,
        "tags": ["assignment"],
        "metadata": {"run_id": run_id, "case": run_name},
    }
    try:
        result: dict[str, Any] = graph.invoke(state, config=config, context=context)
        while result.get("__interrupt__"):
            payload = result["__interrupt__"][0].value
            resume = _prompt_resume(payload, context.auto_approve)
            result = graph.invoke(Command(resume=resume), config=config, context=context)
        return result
    finally:
        wait_for_all_tracers()


def _initial_state(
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


def _print_case_summary(run_id: str) -> None:
    """Print transcripts, decisions, and open tasks saved during run_id."""
    print("\n=== TRANSCRIPTS ===")
    for doc in get_db()[TRANSCRIPTS].find({"run_id": run_id}):
        print(f"Visit {doc['visit_id']}:")
        for turn in doc.get("turns", []):
            print(f"  {turn['speaker'].upper()}: {turn['text']}")
    print("\n=== OPEN HUMAN TASKS ===")
    _print_table(handoff.load_open_tasks(run_id))


def _run_scenario(
    filename: str,
    run_id: str,
    run_name: str,
    auto_approve: bool,
    inject_fault: str | None = None,
) -> None:
    """Seed fresh data, run a scripted scenario JSON through the graph, and summarize."""
    seed()
    path = SCENARIOS_DIR / filename
    data = json.loads(path.read_text(encoding="utf-8"))
    state = _initial_state(
        run_id,
        list(data["visits"]),
        fill_waitlist=bool(data.get("fill_waitlist", False)),
        waitlist_allowed=data.get("waitlist_allowed"),
    )
    context = RunContext(
        channel=ScriptedChannel(path),
        auto_approve=auto_approve,
        inject_fault=inject_fault,
    )
    _run_graph(run_id, state, context, run_name=run_name)
    _print_case_summary(run_id)


_EXPECTED: dict[int, dict[str, Any]] = {
    1: {"visit": "V001", "status": "needs_human", "slot": "S1", "booking": "held", "tasks": ["wrong_key"]},
    2: {"visit": "V003", "status": "unconfirmed", "slot": "S1", "booking": "held", "tasks": ["no_answer"]},
    3: {"visit": "V002", "status": "reschedule_pending", "slot": None, "booking": None, "tasks": ["not_home_reschedule"], "waitlist": ("V011", "confirmed", "S1")},
    4: {"visit": "V005", "status": "needs_human", "slot": "S2", "booking": "held", "tasks": ["unclear_slot"]},
    5: {"visit": "V007", "status": "confirmed", "slot": "S4", "booking": "confirmed", "tasks": []},
    6: {"visit": "V004", "status": "needs_human", "slot": "S2", "booking": "held", "tasks": ["urgent_safety"]},
    7: {"visit": "V006", "status": "confirmed", "slot": "S2", "booking": "confirmed", "tasks": ["unanswered_question"]},
    8: {"visit": "V008", "status": "needs_human", "slot": "S3", "booking": "held", "tasks": ["do_not_call"], "dnc": True},
}


def _export_results() -> None:
    """Run cases 1-8 with auto-approve and write real outputs to docs/test-results.md."""
    out_path = ROOT / "docs" / "test-results.md"
    sections = ["# Test Results (cases 1–8)\n"]
    for n in range(1, 9):
        run_id = f"case{n}"
        scenario_path = SCENARIOS_DIR / f"case{n}.json"
        scenario = json.loads(scenario_path.read_text(encoding="utf-8"))
        _run_scenario(f"case{n}.json", run_id, f"case-{n}", auto_approve=True)
        with connect() as conn:
            visits = {
                r["id"]: r
                for r in conn.execute(
                    "SELECT v.id, v.status, c.do_not_call, b.slot_code, b.status AS booking_status "
                    "FROM visits v JOIN customers c ON c.id = v.customer_id "
                    "LEFT JOIN slot_bookings b ON b.visit_id = v.id AND b.status <> 'released'"
                ).fetchall()
            }
            tasks = handoff.load_open_tasks(run_id)
        db = get_db()
        transcripts = list(db[TRANSCRIPTS].find({"run_id": run_id}, {"_id": 0}))
        extractions = list(db[EXTRACTIONS].find({"run_id": run_id}, {"_id": 0, "transcript": 0}))
        decisions = list(db[DECISIONS].find({"run_id": run_id}, {"_id": 0}).sort("created_at", 1))

        exp = _EXPECTED[n]
        v = visits[exp["visit"]]
        task_reasons = [t["reason"] for t in tasks]
        ok = (
            v["status"] == exp["status"]
            and v["slot_code"] == exp["slot"]
            and v["booking_status"] == exp["booking"]
            and task_reasons == exp["tasks"]
            and (not exp.get("dnc") or v["do_not_call"] is True)
        )
        if "waitlist" in exp:
            wid, wstatus, wslot = exp["waitlist"]
            wv = visits[wid]
            ok = ok and wv["status"] == wstatus and wv["slot_code"] == wslot

        lines = [
            f"## Case {n}: {scenario['name']} — {'PASS' if ok else 'FAIL'}",
            f"- **Behaviour:** `{json.dumps(scenario['scripts'], ensure_ascii=False)}`",
            f"- **Visit `{exp['visit']}`:** status=`{v['status']}`, slot=`{v['slot_code']}`, booking=`{v['booking_status']}`, do_not_call=`{v['do_not_call']}`",
            "",
            "**Transcript:**",
        ]
        for tr in transcripts:
            lines.append(f"- `{tr['visit_id']}`:")
            for turn in tr.get("turns", []):
                lines.append(f"  - **{turn['speaker'].upper()}:** {turn['text']}")
        lines.extend(["", "**Extracted JSON:**", "```json", json.dumps(extractions, indent=2, default=str, ensure_ascii=False), "```"])
        lines.extend(["", "**Decisions:**"])
        for dec in decisions:
            lines.append(f"- `{dec['visit_id']}` → `{dec['decision']}`: {dec['reason']}")
        lines.extend(["", "**Human tasks:**"])
        if tasks:
            for t in tasks:
                lines.append(f"- `{t['visit_id']}` | `{t['reason']}` (p{t['priority']}) | {t['note']}")
        else:
            lines.append("- (none)")
        lines.append("")
        sections.append("\n".join(lines))
        if n in (3, 4, 5, 7):
            time.sleep(3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(sections), encoding="utf-8")
    print(f"\nWrote real results for 8 cases to {out_path}")


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser with all sub-commands."""
    parser = argparse.ArgumentParser(prog="app.cli", description="Voice AI repair-visit agent CLI.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("init-db", help="Initialize database schemas.")
    subparsers.add_parser("seed", help="Seed mock data into databases.")

    run_case = subparsers.add_parser("run-case", help="Run a single test case.")
    run_case.add_argument("case", type=int, metavar="N", help="Case number to run.")
    run_case.add_argument("--auto-approve", action="store_true", help="Auto-ack interrupts.")
    run_case.add_argument("--inject-fault", choices=["crash", "llm"], default=None, help="Inject a controlled fault.")

    run_day = subparsers.add_parser("run-day", help="Run the full-day simulation.")
    run_day.add_argument("--auto-approve", action="store_true", help="Auto-ack interrupts.")
    run_day.add_argument("--inject-fault", choices=["crash", "llm"], default=None, help="Inject a controlled fault.")

    subparsers.add_parser("schedule", help="Show the current schedule.")
    subparsers.add_parser("human-queue", help="List open human review tasks.")
    subparsers.add_parser("export-results", help="Export run results.")

    chat = subparsers.add_parser("chat", help="Run an interactive console call.")
    chat.add_argument("--visit", required=True, metavar="ID", help="Visit ID to call.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and dispatch the requested sub-command."""
    args = build_parser().parse_args(argv)
    if args.command == "init-db":
        init_db()
        print("Database schema initialized.")
    elif args.command == "seed":
        visit_date = seed()
        print(f"Seeded databases for visit_date={visit_date}.")
    elif args.command == "schedule":
        _show_schedule()
    elif args.command == "human-queue":
        _print_table(handoff.load_open_tasks())
    elif args.command == "run-case":
        _run_scenario(
            f"case{args.case}.json",
            f"case{args.case}",
            f"case-{args.case}",
            args.auto_approve,
            inject_fault=args.inject_fault,
        )
    elif args.command == "run-day":
        _run_scenario(
            "day.json",
            "day",
            "run-day",
            args.auto_approve,
            inject_fault=args.inject_fault,
        )
    elif args.command == "export-results":
        _export_results()
    elif args.command == "chat":
        run_id = f"chat-{args.visit}"
        state = _initial_state(run_id, [args.visit])
        _run_graph(
            run_id,
            state,
            RunContext(channel=ConsoleChannel(), auto_approve=False),
            run_name=run_id,
        )
        _print_case_summary(run_id)
    else:
        print("not implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
