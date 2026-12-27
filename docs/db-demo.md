# Database Demo Output (after `run-day --auto-approve`)

## 1. PostgreSQL schedule query (`docs/queries.sql`)

```sql
SELECT t.name AS technician, b.slot_code, v.id AS visit, c.name AS customer, v.appliance, b.status
FROM technicians t
LEFT JOIN slot_bookings b ON b.technician_id = t.id AND b.status <> 'released' AND b.visit_date = (SELECT MAX(visit_date) FROM visits)
LEFT JOIN visits v ON v.id = b.visit_id
LEFT JOIN customers c ON c.id = v.customer_id
ORDER BY t.name, b.slot_code;
```

| technician | slot_code | visit | customer | appliance | status |
| --- | --- | --- | --- | --- | --- |
| Anil | S1 | V003 | Meena Joshi | geyser | held |
| Anil | S2 | V006 | Vikram Kulkarni | AC | confirmed |
| Anil | S4 | V013 | Farida Khan | refrigerator | confirmed |
| Ravi | S1 | V001 | Asha Verma | washing machine | held |
| Ravi | S2 | V004 | Imran Shaikh | washing machine | held |
| Ravi | S3 | V012 | Sanjay More | AC | confirmed |
| Ravi | S4 | V009 | Pooja Nair | chimney | confirmed |
| Suresh | S1 | V011 | Kavita Singh | microwave | confirmed |
| Suresh | S2 | V005 | Sunita Rao | refrigerator | held |
| Suresh | S3 | V008 | Joseph Dsouza | TV | held |
| Suresh | S4 | V007 | Neha Gupta | washing machine | confirmed |

## 2. Sample MongoDB document (`extracted_details`, `V006`)

```json
{
  "run_id": "day",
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
  "transcript": [
    {
      "speaker": "agent",
      "text": "What problem are you facing with the appliance?"
    },
    {
      "speaker": "customer",
      "text": "How much will the repair cost?"
    },
    {
      "speaker": "agent",
      "text": "I do not have that information. I have passed your question to our team."
    },
    {
      "speaker": "agent",
      "text": "What problem are you facing with the appliance?"
    },
    {
      "speaker": "customer",
      "text": "AC is not cooling"
    },
    {
      "speaker": "agent",
      "text": "Please tell me a landmark near your address."
    },
    {
      "speaker": "customer",
      "text": "Near the Shiv temple"
    },
    {
      "speaker": "agent",
      "text": "You are booked for 11:00-13:00. Does that time work, or do you prefer another?"
    },
    {
      "speaker": "customer",
      "text": "Yes, that time is fine"
    },
    {
      "speaker": "agent",
      "text": "Thank you. Goodbye."
    }
  ],
  "created_at": "2026-12-27 21:10:43.589000"
}
```

## 3. MongoDB `sent_to_human` query

```javascript
db.decision_logs.find({sent_to_human: true}, {_id: 0, visit_id: 1, reason: 1, priority: 1}).sort({priority: 1})
```

```json
[
  {
    "visit_id": "V004",
    "reason": "Sent to human: There is a burning smell coming from my washing machine",
    "priority": 1
  },
  {
    "visit_id": "V003",
    "reason": "Unconfirmed: no answer after 2 attempts.",
    "priority": 2
  },
  {
    "visit_id": "V008",
    "reason": "Sent to human: customer requested do not call.",
    "priority": 2
  },
  {
    "visit_id": "V001",
    "reason": "Sent to human: invalid menu input 3 times.",
    "priority": 3
  },
  {
    "visit_id": "V002",
    "reason": "Slot released: customer will not be home.",
    "priority": 3
  },
  {
    "visit_id": "V005",
    "reason": "Sent to human: unclear slot preference (suggested S3).",
    "priority": 3
  },
  {
    "visit_id": "V006",
    "reason": "Confirmed: customer pressed 1 and kept 11:00-13:00.",
    "priority": 3
  }
]
```
