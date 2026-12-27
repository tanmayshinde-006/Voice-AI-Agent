# F07. Decision agent and scheduling
**Goal:** apply decision rules, fill freed slots from the waiting list, build tomorrow's schedule with one-line reasons.
**Covers:** Task 3; all test cases. **Depends on:** F02, F06. **Time:** 75 min. **This carries the most marks.**

## T7.1 `services/triage.py: decide(visit, call, detail) -> CaseDecision`
- A pure function (no database, no LLM) implementing the table in 00-contracts, first match wins. `detail` is None for cancel, no answer, invalid, DNC or urgent at the menu.
- Reason examples: "Confirmed: customer pressed 1 and kept 11:00-13:00." / "Sent to human: burning smell reported." / "Slot released: customer will not be home."
- For vague cases put the suggested slot in the task note.
**Accept:** `tests/test_triage.py` has one test per table row plus waitlist and unanswered-question cases.

## T7.2 Apply a decision
- `agents/decision.py: apply(run_id, decision)`: do the booking action, update `visits.status`, create tasks, `log_decision`.
- If `move` or `create` raises SlotFull, replace the decision with row 10 (keep booking, needs_human).
- do_not_call also sets `customers.do_not_call = TRUE`.
- Apply immediately after each call, so later calls see the true free slots.
**Accept:** after case 5, V007 is booked at S4 and S3 has one more free technician.

## T7.3 Waiting list
- `next_waitlist(allowed)`: uncontacted entries in priority order whose `acceptable_slots` intersect the free slots and whose customer is not do_not_call. Mark contacted and return the visit id, else None.
- The candidate is phoned by the SAME calling and detail agents before getting a slot.
- For the call, the "booked slot" spoken is the first free acceptable slot (an offer). If they confirm without naming a slot, use the offer.
- A waitlist customer who does not answer or cancels stays `waitlisted` with a logged reason.
**Accept:** after case 3, W001 (V011) is booked in S1.

## T7.4 Final schedule
- `build_schedule(run_id)`: one row per technician and slot: visit, customer, status, reason (latest decision log), or "free".
- Held-but-unconfirmed rows are shown with a "NEEDS HUMAN" marker so no technician goes without a check.
- Write `docs/output/schedule_<run_id>.md`; print it in the terminal.
**Accept:** 12 rows, no technician twice in a slot.

## Understand before moving on
- *Why rules, not an LLM, for decisions?* Auditable, testable, never double-books, and each reason is exact.
- *Why call waitlist customers first?* The goal is no technician at an unready home.
- *Why keep the slot for unclear cases?* A wrong release is harder to undo than a human callback.

## Implementation note (waitlist)
`visit` passed to `decide` has a `slot` key: the booked slot, or for a waitlisted visit the offered slot. For waitlisted visits, rows 11 and 12 use booking_action `create` with target_slot = preferred_slot or the offer.
