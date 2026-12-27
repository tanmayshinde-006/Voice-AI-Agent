# F06. Detail agent
**Goal:** collect problem, landmark and slot from free Hindi/English text and return structured JSON.
**Covers:** Task 2; test cases 3, 4, 5, 6, 7, 8. **Depends on:** F02, F03, F05. **Time:** 100 min.

## T6.1 One-reply analyser
- `analyze(reply, question_asked, booked_slot, history) -> TurnAnalysis` using `ChatPromptTemplate` + `llm.structured(TurnAnalysis)`.
- System prompt must state:
  - Slot codes and times. "tomorrow" is the default day.
  - Output problem and landmark in English; keep names of places as said.
  - `preferred_slot` only for a definite choice. "maybe", "sometime", "around", "shayad", "dekhte hain" mean vague: leave preferred_slot null and set suggested_slot. "After lunch" suggests S3.
  - "yes / haan / that works" to the slot-confirm question means preferred_slot = booked slot, certain.
  - "I will not be home / main ghar pe nahi rahunga" means intent not_home, even after a confirm.
  - Never invent a value the customer did not say.
- Include the examples from `data/finetune_samples.jsonl` rows 1-4 as few-shot.
- On a parse or API error retry once, then raise `LLMUnavailable`.
**Accept:** the 10 JSONL replies give the expected intent and slot (spot check at least 8 of 10).

## T6.2 Conversation loop `run_detail(visit, call, channel)`
- Pending fields in order: problem, landmark, slot. Slot question is Q_SLOT_CONFIRM for key 1 on a booked visit, otherwise Q_SLOT_NEW.
- Each turn, in this order:
  1. `screen(reply)`: urgent: say URGENT, set urgent, END. do_not_call: say DNC, set flag, END.
  2. `analyze`. If `urgent` is true, same as above.
  3. intent do_not_call / cancel: set flag, say message, END.
  4. intent not_home: go to T6.3.
  5. question present: `rag.answer`, say it; if not answerable add to `unanswered_questions`. Keep any fields also given, then re-ask the pending question.
  6. merge new non-null fields; never overwrite a value with null.
- Stop when all three are settled or after 8 turns. Say CLOSE.
- Silence or "unclear" twice for one field: skip that field.
- `LLMUnavailable`: set llm_failed, say GIVE_UP, END.
**Accept:** case 7 records the question and still collects all details.

## T6.3 "I will not be home"
- Set `not_home`. Say NOT_HOME and analyse the answer: cancel: cancelled=True. Definite slot for tomorrow: set it (and clear not_home). Anything else: leave not_home.
**Accept:** case 3 ends with not_home=True although key 1 was pressed.

## T6.4 Vague time
- If slot_certainty is vague: ask CLARIFY_SLOT once (after lunch: "2 to 4, or 4 to 6?"). Definite answer: use it. Otherwise stay vague and keep suggested_slot. Store the customer's words in `time_text`.
**Accept:** case 4 ends vague with suggested_slot S3.

## T6.5 Full slot
- If the definite slot differs from the booked slot and `free_slots` has no technician for it: say SLOT_FULL with the free slots, listen once. A definite free slot: use it. Otherwise `slot_unavailable=True`.
- If nothing at all is free, set slot_unavailable and say GIVE_UP.
**Accept:** case 5 ends with preferred_slot S4.

## T6.6 JSON output and tests
- `DetailResult.model_dump()` is what goes to Mongo. Example:
```json
{"visit_id":"V006","appliance_problem":"AC not cooling","address_landmark":"Near Shiv temple",
 "preferred_slot":"S2","slot_certainty":"certain","language":"en","urgent":false,
 "unanswered_questions":["How much will the repair cost?"]}
```
- `tests/test_detail.py`: replace `analyze` with a fake that returns prepared objects, so the loop logic is tested without an LLM.

## Understand before moving on
- *Why one structured call per reply?* One schema, one prompt, easy to trace and debug.
- *What does the LLM decide?* Only what the sentence means. The code decides what happens next.
