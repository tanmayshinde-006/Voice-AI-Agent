"""Command-line interface for the voice repair agent."""

import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.db.postgres import connect, init_db
from app.db.seed import seed

QUERIES_PATH = Path(__file__).resolve().parents[1] / "docs" / "queries.sql"


def _print_table(rows: list[dict[str, Any]]) -> None:
    """Render dict rows as a plain aligned ASCII table."""
    if not rows:
        print("(no rows)")
        return
    headers = list(rows[0].keys())
    cells = [["" if row[h] is None else str(row[h]) for h in headers] for row in rows]
    widths = [
        max(len(h), *(len(row[i]) for row in cells))
        for i, h in enumerate(headers)
    ]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print("-+-".join("-" * w for w in widths))
    for row in cells:
        print(fmt.format(*row))


def _show_schedule() -> None:
    """Execute docs/queries.sql and print tomorrow's schedule as a table."""
    sql = QUERIES_PATH.read_text(encoding="utf-8")
    with connect() as conn:
        rows = conn.execute(sql).fetchall()
    _print_table(rows)


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser with all sub-commands."""
    parser = argparse.ArgumentParser(
        prog="app.cli",
        description="Voice AI repair-visit agent CLI.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Initialize database schemas.")
    subparsers.add_parser("seed", help="Seed mock data into databases.")

    run_case = subparsers.add_parser("run-case", help="Run a single test case.")
    run_case.add_argument("case", type=int, metavar="N", help="Case number to run.")

    subparsers.add_parser("run-day", help="Run the full-day simulation.")
    subparsers.add_parser("schedule", help="Show the current schedule.")
    subparsers.add_parser("human-queue", help="List open human review tasks.")
    subparsers.add_parser("export-results", help="Export run results.")

    chat = subparsers.add_parser("chat", help="Run an interactive console call.")
    chat.add_argument("--visit", required=True, metavar="ID", help="Visit ID to call.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and dispatch the requested sub-command."""
    args = build_parser().parse_args(argv)
    if args.command == "init-db":
        init_db()
        print("Database schema initialized.")
    elif args.command == "seed":
        visit_date = seed()
        print(f"Seeded databases for visit_date={visit_date}.")
    elif args.command == "schedule":
        _show_schedule()
    else:
        print("not implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
