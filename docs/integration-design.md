# Integration with an existing booking platform (design only)

```mermaid
flowchart LR
  BP[Booking platform] -- "webhooks: booking.created / updated / cancelled" --> API[Integration API]
  S[Scheduler: day before, 10:00] --> Q[Job queue]
  API --> PG[(PostgreSQL)]
  API --> Q
  Q --> AG[LangGraph workers]
  AG <--> TEL[Telephony: Twilio or Exotel]
  TEL -- "webhooks: status, DTMF, speech" --> API
  AG --> LLM[LLM + FAQ index]
  AG --> PG
  AG --> MG[(MongoDB)]
  PG --> OB[Outbox sender]
  OB -- "PATCH booking" --> BP
  AG --> HQ[Human review queue]
```

| APIs and webhooks | Purpose |
|---|---|
| GET /bookings?date= (platform) | Load tomorrow's visits; nightly reconciliation |
| PATCH /bookings/{id} (platform) | Send confirmed, cancelled or moved status |
| POST /webhooks/bookings | Platform changes during the day |
| POST /webhooks/telephony/status, /input | Answered, no answer, key press, speech |
| GET /tasks, POST /tasks/{id}/resolve | Human review |

**Tables:** customers, technicians, visits, waiting_list, slot_bookings (unique technician+date+slot), call_responses, human_tasks, plus `webhook_events` (unique event id) and `outbox`. Mongo: transcripts, extractions, decision logs.

| Failure | Handling |
|---|---|
| Duplicate or late webhook | Verify signature; unique event id; ignore older versions |
| Call not answered or dropped | Retry after 30 minutes, max 2; then human |
| LLM timeout or bad output | 2 retries, then keypad-only flow and human task |
| Booking platform down | Outbox with exponential backoff; dead-letter and alert |
| Two workers, same slot | Database unique index; loser picks another slot or asks human |
| Worker crash mid-call | Postgres checkpointer; idempotency key per visit, date and attempt |
| Data mismatch | Nightly reconciliation report |
| Privacy | Consent and do-not-call check before dialling; encrypt phones; retention limit on transcripts |
