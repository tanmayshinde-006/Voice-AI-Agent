# Expected results

| Case | Visit | Status | Active booking | Human task reasons | What you should see |
|---|---|---|---|---|---|
| 1 | V001 | needs_human | S1 held | wrong_key | Menu repeated, 3 invalid_input rows |
| 2 | V003 | unconfirmed | S1 held | no_answer | 2 no_answer rows |
| 3 | V002 | reschedule_pending | released | not_home_reschedule | Slot freed; V011 is called and confirmed in S1 |
| 4 | V005 | needs_human | S2 held | unclear_slot (suggest S3) | One clarifying question |
| 5 | V007 | confirmed | moved S3 to S4 | none | "Full" message with free slots |
| 6 | V004 | needs_human | S2 held | urgent_safety | Safety message, graph pauses at once |
| 7 | V006 | confirmed | S2 confirmed | unanswered_question | No price invented; details still collected |
| 8 | V008 | needs_human | S3 held | do_not_call | Customer flagged do_not_call |

## Full day (run-day)
V009 confirmed (S4), V010 cancelled (S4 slot released). Freed slots: S1 (V002), S3 (V007 moved), S4 (V010), plus one S3 free from the start.
Waitlist: V011 confirmed S1, V012 confirmed S3, V013 confirmed S4, V014 does not answer and stays waitlisted.
Final schedule: 11 of 12 slots filled. Open tasks: V001, V002, V003, V004, V005, V006, V008.
