# F08. LangGraph orchestration, human handoff and CLI
**Goal:** connect the three agents as one graph with state, conditional routing and human interrupts.
**Covers:** LangGraph requirement. **Depends on:** F04, F06, F07. **Time:** 75 min.

## T8.1 State and context (`graph/state.py`)
```python
class RunState(TypedDict):
    run_id: str
    queue: list[str]            # visit ids still to call
    current: str | None
    call: dict | None           # CallResult.model_dump()
    detail: dict | None
    decision: dict | None
    processed: list[str]
    fill_waitlist: bool
    waitlist_allowed: list[str] | None
    schedule: list[dict]

@dataclass
class RunContext:               # not stored in state
    channel: CustomerChannel
    auto_approve: bool = False
    inject_fault: str | None = None
```

## T8.2 Nodes and edges (`graph/build.py`)
| Node | Does | Next |
|---|---|---|
| pick_next | pop queue; skip do_not_call customers | calling_agent; if queue empty: decision_agent |
| calling_agent | run_call | detail_agent if confirm/reschedule, else record_case |
| detail_agent | run_detail | record_case |
| record_case | decide + apply + save transcript and JSON | urgent_handoff if urgent, else pick_next |
| urgent_handoff | interrupt for this case | pick_next |
| decision_agent | if fill_waitlist and next_waitlist: queue it | pick_next; else build schedule, then human_review |
| human_review | interrupt with open tasks | END |
- Nodes are thin wrappers (under ~15 lines). Signature `def node(state, runtime: Runtime[RunContext])`.
- `StateGraph(RunState, context_schema=RunContext)`, compile with `InMemorySaver()`.
- Invoke with `{"configurable": {"thread_id": run_id}, "recursion_limit": 300}` (a full day exceeds the default).
**Accept:** `graph.get_graph().draw_mermaid()` shows the routing; save it to docs/graph.mmd.

## T8.3 Human handoff
- Use `interrupt(payload)` from `langgraph.types`; resume with `Command(resume=value)`.
- A node restarts from its first line on resume: put NO database write, model call or `say` BEFORE `interrupt`.
- urgent_handoff payload: visit, customer, phone, reason. Resume `{"note": "..."}` is saved on the task (task stays open until resolved).
- human_review payload: all open tasks of this run, sorted by priority. Resume `{"resolutions": {task_id: note}}` marks those resolved.
- The CLI loop: while the result has `__interrupt__`, show it, ask the operator, resume. With `--auto-approve`, resume with an "auto-ack (test mode)" note and resolve nothing.
**Accept:** case 6 pauses immediately and resumes.

## T8.4 CLI commands
- `run-case N`: seed, load `data/scenarios/caseN.json`, queue = its `visits`, run the graph, print transcript, decision, schedule.
- `run-day`: seed, `data/scenarios/day.json`, all 10 visits, fill_waitlist true.
- `human-queue`: open tasks. `chat --visit ID`: console channel, one visit.
**Accept:** `run-day --auto-approve` completes and matches docs/expected-results.md.

## Understand before moving on
- *What is state?* The data passed between nodes; the checkpointer saves it so a run can pause.
- *Conditional edge?* A function that reads state and returns the next node name.
- *Why is the channel in context?* It is a live object, not data to checkpoint.
- *Production change?* `PostgresSaver` instead of memory, so a pause survives a restart.
