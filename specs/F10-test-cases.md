# F10. The 8 test cases and results
**Goal:** run every case, check it, export the results. **Covers:** "Test cases" (30 marks). **Depends on:** F08. **Time:** 75 min.

## T10.1 Run each case
- Scenario files and expected outcomes are provided: `data/scenarios/`, `docs/expected-results.md`. Do not change them to make code pass.
- Each `run-case` reseeds first, so cases are independent.
**Accept:** all 8 behave as expected.

## T10.2 Automated checks
- `tests/test_cases.py`: run each scenario through the graph with auto_approve and assert visit status, active booking slot and human task reasons from expected-results. Mark `llm`.
**Accept:** `pytest -q` passes twice in a row.

## T10.3 Export
- `export-results`: run all 8, write `docs/test-results.md` with, per case: customer behaviour, transcript, extracted JSON, decision, reason, tasks, pass/fail.
**Accept:** the file has 8 sections with real output (never hand-written).

## T10.4 Database demo output
- After `run-day --auto-approve`, save the SQL schedule output, one Mongo document and the sent_to_human query output to `docs/db-demo.md`.
