# F02. Databases and double-booking protection
**Goal:** schema, mock data, booking service, transcript and log storage.
**Covers:** PostgreSQL, MongoDB, "same technician slot cannot be booked twice". **Depends on:** F01. **Time:** 75 min.

## T2.1 PostgreSQL schema (`app/db/schema.sql`)
```sql
DROP TABLE IF EXISTS human_tasks, slot_bookings, call_responses, waiting_list, visits, technicians, customers CASCADE;
CREATE TABLE customers (id TEXT PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE,
  language TEXT NOT NULL DEFAULT 'en', do_not_call BOOLEAN NOT NULL DEFAULT FALSE);
CREATE TABLE technicians (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE visits (id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES customers(id),
  appliance TEXT NOT NULL, visit_date DATE NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('scheduled','waitlisted','confirmed','cancelled',
    'reschedule_pending','unconfirmed','needs_human')));
CREATE TABLE waiting_list (id TEXT PRIMARY KEY, visit_id TEXT NOT NULL UNIQUE REFERENCES visits(id),
  priority INT NOT NULL, acceptable_slots TEXT[] NOT NULL, contacted BOOLEAN NOT NULL DEFAULT FALSE);
CREATE TABLE call_responses (id BIGSERIAL PRIMARY KEY, run_id TEXT NOT NULL,
  visit_id TEXT NOT NULL REFERENCES visits(id), attempt INT NOT NULL,
  response_type TEXT NOT NULL CHECK (response_type IN ('confirm','cancel','reschedule','no_answer',
    'invalid_input','do_not_call','urgent')),
  raw_input TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE slot_bookings (id BIGSERIAL PRIMARY KEY, visit_id TEXT NOT NULL REFERENCES visits(id),
  technician_id TEXT NOT NULL REFERENCES technicians(id), visit_date DATE NOT NULL,
  slot_code TEXT NOT NULL CHECK (slot_code IN ('S1','S2','S3','S4')),
  status TEXT NOT NULL CHECK (status IN ('held','confirmed','released')),
  reason TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE UNIQUE INDEX ux_tech_slot ON slot_bookings (technician_id, visit_date, slot_code) WHERE status <> 'released';
CREATE UNIQUE INDEX ux_visit_active ON slot_bookings (visit_id) WHERE status <> 'released';
CREATE TABLE human_tasks (id BIGSERIAL PRIMARY KEY, run_id TEXT NOT NULL,
  visit_id TEXT NOT NULL REFERENCES visits(id), reason TEXT NOT NULL, priority INT NOT NULL,
  note TEXT, status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
  resolution TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
```
`app/db/postgres.py`: `connect()` (psycopg with `dict_row` and `autocommit=True`; use `conn.transaction()` for multi-step writes), `init_db()` runs schema.sql.
**Accept:** `python -m app.cli init-db` creates 7 tables.

## T2.2 Seed and reset (`app/db/seed.py`)
- Read `data/seed.json`. `visit_date` = today + 1.
- Truncate tables, insert customers, technicians, visits, waiting list, and one `held` booking per visit that has a `slot`. Drop the three Mongo collections.
**Accept:** `python -m app.cli seed` twice in a row works; 10 held bookings; 4 waitlist rows.

## T2.3 Booking service (`app/services/booking.py`)
- `free_slots(date)`: for each slot, technicians with no non-released booking.
- `create(visit_id, slot)`: try technicians in id order inside `conn.transaction()`; on `psycopg.errors.UniqueViolation` try the next; none left raises `SlotFull`.
- `move(visit_id, slot)`: in ONE outer transaction, release the current booking and create the new one. If it raises, the old booking must survive. No-op if already in that slot.
- `confirm(visit_id)`, `release(visit_id, reason)`.
- Never "check then insert" as the only guard: the unique index is the guard.
**Accept:** tests in T2.5 pass.

## T2.4 MongoDB (`app/db/mongo.py`, `app/services/records.py`)
- Collections: `call_transcripts`, `extracted_details`, `decision_logs`.
- `records.save_response(...)` (Postgres), `save_transcript(run_id, visit_id, turns)`, `save_extraction(run_id, DetailResult)`, `log_decision(run_id, agent, visit_id, decision, reason, sent_to_human, priority)`, `create_task(run_id, HumanTask)` (Postgres).
- Query to show in the demo:
```
db.decision_logs.find({sent_to_human: true}, {_id:0, visit_id:1, reason:1, priority:1}).sort({priority:1})
```
**Accept:** one inserted document is returned by that query.

## T2.5 Tests and demo query
- `tests/test_booking.py`: (a) a second active booking for the same technician, date and slot raises UniqueViolation even with raw SQL; (b) `create` on a full slot raises `SlotFull`; (c) failed `move` keeps the old booking.
- `docs/queries.sql`:
```sql
SELECT t.name AS technician, b.slot_code, v.id AS visit, c.name AS customer, v.appliance, b.status
FROM technicians t
LEFT JOIN slot_bookings b ON b.technician_id = t.id AND b.status <> 'released' AND b.visit_date = CURRENT_DATE + 1
LEFT JOIN visits v ON v.id = b.visit_id
LEFT JOIN customers c ON c.id = v.customer_id
ORDER BY t.name, b.slot_code;
```
- `schedule` CLI command prints this result as a table.

## Understand before moving on
- *Why Postgres for bookings?* Fixed structure, relations, transactions and a unique constraint.
- *Why Mongo for transcripts and logs?* Variable-shaped, nested documents, written once and searched.
- *Why a partial index?* Released rows stay as history but no longer block the slot.
- *Two processes book at once?* The database rejects the second insert.
