# F04. Calling agent
**Goal:** call, read the menu, handle every response, save all of them.
**Covers:** Task 1; test cases 1, 2, 8. **Depends on:** F02, F03. **Time:** 60 min.

## T4.1 `agents/calling.py: run_call(visit, channel) -> CallResult`
1. For attempt 1..2: `channel.dial`. Not answered: save a `no_answer` response and try again.
2. Both unanswered: outcome `no_answer`. (Simulation retries at once; real retries would be delayed.)
3. Answered: say greeting with customer name and booked slot, then MENU.
**Accept:** case 2 saves two `no_answer` rows.

## T4.2 Read the key
- Up to 3 tries. For each input:
  - `screen()` gives urgent: say URGENT, outcome `urgent`.
  - `screen()` gives do_not_call: say DNC, outcome `do_not_call`.
  - "1" confirm, "2" cancel, "3" reschedule: say the matching message.
  - anything else, including silence: save `invalid_input`, say WRONG_KEY and repeat MENU.
- Third invalid: say GIVE_UP, outcome `invalid_input`.
- No LLM in this agent.
**Accept:** case 1 saves three `invalid_input` rows; case 8 gives `do_not_call`.

## T4.3 Record everything
- Every dial result and every input goes to `call_responses` with attempt and raw input.
- Return the transcript; save it to Mongo after the whole call (F08).
- A customer with `do_not_call = TRUE` must never be dialled (checked in the graph's pick node).

## T4.4 Tests
- `tests/test_calling.py` with scripted channel: confirm, cancel, reschedule, wrong key then 1, three wrong keys, no answer, DNC, urgent phrase.

## Understand before moving on
- *Why is the menu not handled by an LLM?* Key presses are exact; rules cannot misread them.
- *Why does no answer keep the slot?* Releasing it could drop a customer who is at home; a human decides.
