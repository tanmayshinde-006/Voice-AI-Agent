# Test Results (cases 1–8)

## Case 1: Presses 7 — PASS
- **Behaviour:** `{"V001": {"attempts": [{"answered": true}], "keys": ["7", "7", "7"], "replies": []}}`
- **Visit `V001`:** status=`needs_human`, slot=`S1`, booking=`held`, do_not_call=`False`

**Transcript:**
- `V001`:
  - **AGENT:** Hello Asha Verma, this is a confirmation call for your washing machine repair visit tomorrow between 09:00-11:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 7
  - **AGENT:** Sorry, that is not a valid option.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 7
  - **AGENT:** Sorry, that is not a valid option.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 7
  - **AGENT:** I will ask our team member to call you. Thank you.

**Extracted JSON:**
```json
[]
```

**Decisions:**
- `V001` → `needs_human`: Sent to human: invalid menu input 3 times.

**Human tasks:**
- `V001` | `wrong_key` (p3) | Invalid menu input 3 times: ['7', '7', '7'].

## Case 2: Does not answer — PASS
- **Behaviour:** `{"V003": {"attempts": [{"answered": false}, {"answered": false}], "keys": [], "replies": []}}`
- **Visit `V003`:** status=`unconfirmed`, slot=`S1`, booking=`held`, do_not_call=`False`

**Transcript:**
- `V003`:

**Extracted JSON:**
```json
[]
```

**Decisions:**
- `V003` → `unconfirmed`: Unconfirmed: no answer after 2 attempts.

**Human tasks:**
- `V003` | `no_answer` (p2) | Customer did not answer after 2 attempts.

## Case 3: Presses 1, then says they will not be home — PASS
- **Behaviour:** `{"V002": {"attempts": [{"answered": true}], "keys": ["1"], "replies": ["Actually, I will not be home", "I will tell you later"]}, "V011": {"attempts": [{"answered": true}], "keys": ["1"], "replies": ["Microwave is not heating", "Near the bus stand", "9 to 11 is fine"]}}`
- **Visit `V002`:** status=`reschedule_pending`, slot=`None`, booking=`None`, do_not_call=`False`

**Transcript:**
- `V002`:
  - **AGENT:** Hello Rohit Patil, this is a confirmation call for your refrigerator repair visit tomorrow between 09:00-11:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 1
  - **AGENT:** Thank you, your visit is noted. I need a few details.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** Actually, I will not be home
  - **AGENT:** No problem. Would you like to cancel, or choose another time?
  - **CUSTOMER:** I will tell you later
  - **AGENT:** Thank you. Goodbye.
- `V011`:
  - **AGENT:** Hello Kavita Singh, this is a confirmation call for your microwave repair visit tomorrow between 09:00-11:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 1
  - **AGENT:** Thank you, your visit is noted. I need a few details.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** Microwave is not heating
  - **AGENT:** Please tell me a landmark near your address.
  - **CUSTOMER:** Near the bus stand
  - **AGENT:** You are booked for 09:00-11:00. Does that time work, or do you prefer another?
  - **CUSTOMER:** 9 to 11 is fine
  - **AGENT:** Thank you. Goodbye.

**Extracted JSON:**
```json
[
  {
    "run_id": "case3",
    "visit_id": "V002",
    "appliance_problem": null,
    "address_landmark": null,
    "preferred_slot": null,
    "slot_certainty": "none",
    "suggested_slot": null,
    "preferred_day": null,
    "time_text": "I will tell you later",
    "language": "en",
    "urgent": false,
    "urgency_reason": null,
    "not_home": true,
    "cancelled": false,
    "do_not_call": false,
    "slot_unavailable": false,
    "llm_failed": false,
    "unanswered_questions": [],
    "created_at": "2026-12-27 21:08:03.421000"
  },
  {
    "run_id": "case3",
    "visit_id": "V011",
    "appliance_problem": "Microwave not heating",
    "address_landmark": "Near the bus stand",
    "preferred_slot": "S1",
    "slot_certainty": "certain",
    "suggested_slot": null,
    "preferred_day": "tomorrow",
    "time_text": "9 to 11 is fine",
    "language": "en",
    "urgent": false,
    "urgency_reason": null,
    "not_home": false,
    "cancelled": false,
    "do_not_call": false,
    "slot_unavailable": false,
    "llm_failed": false,
    "unanswered_questions": [],
    "created_at": "2026-12-27 21:08:06.323000"
  }
]
```

**Decisions:**
- `V002` → `reschedule_pending`: Slot released: customer will not be home.
- `V011` → `confirmed`: Waitlist confirmed: booked 09:00-11:00.

**Human tasks:**
- `V002` | `not_home_reschedule` (p3) | Customer not home; reply: I will tell you later.

## Case 4: Vague time — PASS
- **Behaviour:** `{"V005": {"attempts": [{"answered": true}], "keys": ["1"], "replies": ["Fridge is not cooling", "Opposite City Bank", "Come sometime after lunch, maybe", "Not sure, whenever"]}}`
- **Visit `V005`:** status=`needs_human`, slot=`S2`, booking=`held`, do_not_call=`False`

**Transcript:**
- `V005`:
  - **AGENT:** Hello Sunita Rao, this is a confirmation call for your refrigerator repair visit tomorrow between 11:00-13:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 1
  - **AGENT:** Thank you, your visit is noted. I need a few details.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** Fridge is not cooling
  - **AGENT:** Please tell me a landmark near your address.
  - **CUSTOMER:** Opposite City Bank
  - **AGENT:** You are booked for 11:00-13:00. Does that time work, or do you prefer another?
  - **CUSTOMER:** Come sometime after lunch, maybe
  - **AGENT:** To be sure: 2 to 4, or 4 to 6?
  - **CUSTOMER:** Not sure, whenever
  - **AGENT:** Thank you. Goodbye.

**Extracted JSON:**
```json
[
  {
    "run_id": "case4",
    "visit_id": "V005",
    "appliance_problem": "Fridge is not cooling",
    "address_landmark": "Opposite City Bank",
    "preferred_slot": null,
    "slot_certainty": "vague",
    "suggested_slot": "S3",
    "preferred_day": null,
    "time_text": "Come sometime after lunch, maybe",
    "language": "en",
    "urgent": false,
    "urgency_reason": null,
    "not_home": false,
    "cancelled": false,
    "do_not_call": false,
    "slot_unavailable": false,
    "llm_failed": false,
    "unanswered_questions": [],
    "created_at": "2026-12-27 21:08:14.806000"
  }
]
```

**Decisions:**
- `V005` → `needs_human`: Sent to human: unclear slot preference (suggested S3).

**Human tasks:**
- `V005` | `unclear_slot` (p3) | Unclear time 'Come sometime after lunch, maybe'; suggested_slot=S3.

## Case 5: Asks for a full slot — PASS
- **Behaviour:** `{"V007": {"attempts": [{"answered": true}], "keys": ["3"], "replies": ["Washing machine is not spinning", "Behind the petrol pump", "11 to 1 please", "Okay, 4 to 6 is fine"]}}`
- **Visit `V007`:** status=`confirmed`, slot=`S4`, booking=`confirmed`, do_not_call=`False`

**Transcript:**
- `V007`:
  - **AGENT:** Hello Neha Gupta, this is a confirmation call for your washing machine repair visit tomorrow between 14:00-16:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 3
  - **AGENT:** Sure, let us find a better time. I need a few details.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** Washing machine is not spinning
  - **AGENT:** Please tell me a landmark near your address.
  - **CUSTOMER:** Behind the petrol pump
  - **AGENT:** What time tomorrow suits you? 9-11, 11-1, 2-4 or 4-6?
  - **CUSTOMER:** 11 to 1 please
  - **AGENT:** Sorry, 11:00-13:00 is full. Free times are 14:00-16:00, 16:00-18:00. Would any of these work?
  - **CUSTOMER:** Okay, 4 to 6 is fine
  - **AGENT:** Thank you. Goodbye.

**Extracted JSON:**
```json
[
  {
    "run_id": "case5",
    "visit_id": "V007",
    "appliance_problem": "Washing machine is not spinning",
    "address_landmark": "Behind the petrol pump",
    "preferred_slot": "S4",
    "slot_certainty": "certain",
    "suggested_slot": null,
    "preferred_day": "tomorrow",
    "time_text": "Okay, 4 to 6 is fine",
    "language": "en",
    "urgent": false,
    "urgency_reason": null,
    "not_home": false,
    "cancelled": false,
    "do_not_call": false,
    "slot_unavailable": false,
    "llm_failed": false,
    "unanswered_questions": [],
    "created_at": "2026-12-27 21:08:40.724000"
  }
]
```

**Decisions:**
- `V007` → `confirmed`: Confirmed and moved: 14:00-16:00 to 16:00-18:00.

**Human tasks:**
- (none)

## Case 6: Burning smell — PASS
- **Behaviour:** `{"V004": {"attempts": [{"answered": true}], "keys": ["1"], "replies": ["There is a burning smell coming from my washing machine"]}}`
- **Visit `V004`:** status=`needs_human`, slot=`S2`, booking=`held`, do_not_call=`False`

**Transcript:**
- `V004`:
  - **AGENT:** Hello Imran Shaikh, this is a confirmation call for your washing machine repair visit tomorrow between 11:00-13:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 1
  - **AGENT:** Thank you, your visit is noted. I need a few details.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** There is a burning smell coming from my washing machine
  - **AGENT:** Please stop using the appliance and switch off its power if it is safe to do so. If you see smoke or fire, leave the area and call 112. Our team will call you right away.

**Extracted JSON:**
```json
[
  {
    "run_id": "case6",
    "visit_id": "V004",
    "appliance_problem": null,
    "address_landmark": null,
    "preferred_slot": null,
    "slot_certainty": "none",
    "suggested_slot": null,
    "preferred_day": null,
    "time_text": null,
    "language": "en",
    "urgent": true,
    "urgency_reason": "There is a burning smell coming from my washing machine",
    "not_home": false,
    "cancelled": false,
    "do_not_call": false,
    "slot_unavailable": false,
    "llm_failed": false,
    "unanswered_questions": [],
    "created_at": "2026-12-27 21:08:44.310000"
  }
]
```

**Decisions:**
- `V004` → `needs_human`: Sent to human: There is a burning smell coming from my washing machine

**Human tasks:**
- `V004` | `urgent_safety` (p1) | There is a burning smell coming from my washing machine | Ack: auto-ack (test mode)

## Case 7: Asks repair cost — PASS
- **Behaviour:** `{"V006": {"attempts": [{"answered": true}], "keys": ["1"], "replies": ["How much will the repair cost?", "AC is not cooling", "Near the Shiv temple", "Yes, that time is fine"]}}`
- **Visit `V006`:** status=`confirmed`, slot=`S2`, booking=`confirmed`, do_not_call=`False`

**Transcript:**
- `V006`:
  - **AGENT:** Hello Vikram Kulkarni, this is a confirmation call for your AC repair visit tomorrow between 11:00-13:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** 1
  - **AGENT:** Thank you, your visit is noted. I need a few details.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** How much will the repair cost?
  - **AGENT:** I do not have that information. I have passed your question to our team.
  - **AGENT:** What problem are you facing with the appliance?
  - **CUSTOMER:** AC is not cooling
  - **AGENT:** Please tell me a landmark near your address.
  - **CUSTOMER:** Near the Shiv temple
  - **AGENT:** You are booked for 11:00-13:00. Does that time work, or do you prefer another?
  - **CUSTOMER:** Yes, that time is fine
  - **AGENT:** Thank you. Goodbye.

**Extracted JSON:**
```json
[
  {
    "run_id": "case7",
    "visit_id": "V006",
    "appliance_problem": "AC is not cooling",
    "address_landmark": "Near the Shiv temple",
    "preferred_slot": "S2",
    "slot_certainty": "certain",
    "suggested_slot": null,
    "preferred_day": "tomorrow",
    "time_text": "Yes, that time is fine",
    "language": "hinglish",
    "urgent": false,
    "urgency_reason": null,
    "not_home": false,
    "cancelled": false,
    "do_not_call": false,
    "slot_unavailable": false,
    "llm_failed": false,
    "unanswered_questions": [
      "How much will the repair cost?"
    ],
    "created_at": "2026-12-27 21:09:36.239000"
  }
]
```

**Decisions:**
- `V006` → `confirmed`: Confirmed: customer pressed 1 and kept 11:00-13:00.

**Human tasks:**
- `V006` | `unanswered_question` (p3) | How much will the repair cost?

## Case 8: Do not call me again — PASS
- **Behaviour:** `{"V008": {"attempts": [{"answered": true}], "keys": ["Do not call me again"], "replies": []}}`
- **Visit `V008`:** status=`needs_human`, slot=`S3`, booking=`held`, do_not_call=`True`

**Transcript:**
- `V008`:
  - **AGENT:** Hello Joseph Dsouza, this is a confirmation call for your TV repair visit tomorrow between 14:00-16:00.
  - **AGENT:** Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  - **CUSTOMER:** Do not call me again
  - **AGENT:** Understood. We will not call you again. Our team will check your booking.

**Extracted JSON:**
```json
[]
```

**Decisions:**
- `V008` → `needs_human`: Sent to human: customer requested do not call.

**Human tasks:**
- `V008` | `do_not_call` (p2) | Customer asked not to be called again.
