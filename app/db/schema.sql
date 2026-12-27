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
