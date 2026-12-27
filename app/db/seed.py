"""Seed and reset PostgreSQL tables and MongoDB collections from data/seed.json."""

import json
from datetime import date, timedelta
from pathlib import Path

from app.db.mongo import drop_collections
from app.db.postgres import connect

SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "seed.json"


def seed() -> date:
    """Reset databases and load mock seed data for tomorrow's visit date."""
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    visit_date = date.today() + timedelta(days=1)

    with connect() as conn:
        with conn.transaction():
            conn.execute(
                "TRUNCATE TABLE human_tasks, slot_bookings, call_responses, "
                "waiting_list, visits, technicians, customers "
                "RESTART IDENTITY CASCADE"
            )
            for tech in data["technicians"]:
                conn.execute(
                    "INSERT INTO technicians (id, name) VALUES (%s, %s)",
                    (tech["id"], tech["name"]),
                )
            for customer in data["customers"]:
                conn.execute(
                    "INSERT INTO customers (id, name, phone, language, do_not_call) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        customer["id"],
                        customer["name"],
                        customer["phone"],
                        customer.get("language", "en"),
                        customer.get("do_not_call", False),
                    ),
                )
            for visit in data["visits"]:
                conn.execute(
                    "INSERT INTO visits (id, customer_id, appliance, visit_date, status) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        visit["id"],
                        visit["customer_id"],
                        visit["appliance"],
                        visit_date,
                        visit["status"],
                    ),
                )
                if "slot" in visit:
                    conn.execute(
                        "INSERT INTO slot_bookings "
                        "(visit_id, technician_id, visit_date, slot_code, status, reason) "
                        "VALUES (%s, %s, %s, %s, 'held', 'initial_seed')",
                        (
                            visit["id"],
                            visit["technician_id"],
                            visit_date,
                            visit["slot"],
                        ),
                    )
            for entry in data["waiting_list"]:
                conn.execute(
                    "INSERT INTO waiting_list "
                    "(id, visit_id, priority, acceptable_slots, contacted) "
                    "VALUES (%s, %s, %s, %s, FALSE)",
                    (
                        entry["id"],
                        entry["visit_id"],
                        entry["priority"],
                        entry["acceptable_slots"],
                    ),
                )

    drop_collections()
    return visit_date
