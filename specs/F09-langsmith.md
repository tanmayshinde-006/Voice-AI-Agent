# F09. LangSmith tracing
**Goal:** every run is traced; one successful and one failed trace are shared.
**Covers:** LangSmith requirement. **Depends on:** F08. **Time:** 30 min.

## T9.1 Enable and name runs
- With `LANGSMITH_TRACING=true` and a key in `.env`, LangGraph and LangChain trace automatically.
- Add to the invoke config: `run_name="case-6"` (or `run-day`), `tags=["assignment"]`, `metadata={"run_id":..., "case":...}`.
- Decorate `rag.answer`, `triage.decide` and `run_call` with `@traceable` so they show as steps.
**Accept:** a `run-case 7` trace shows nodes, the LLM calls and the retrieval.

## T9.2 A controlled failure
- `--inject-fault crash`: inside `record_case`, raise `RuntimeError("Injected fault: database unavailable while saving")` BEFORE any write. The root run is marked failed.
- `--inject-fault llm`: `analyze` calls a runnable that raises; the run succeeds and the case goes to a human (graceful handling, useful in the review).
**Accept:** the first gives a red root trace; the second creates an llm_failure task.

## T9.3 Share
- In LangSmith, open the trace, use Share to create a public link, and paste both links in README "Traces". Open each link in a private window to check it.
- Only mock data is traced. Never paste keys into the repo or video.
