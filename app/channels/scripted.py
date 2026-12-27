"""Scripted customer channel backed by a scenario JSON file."""

import json
from pathlib import Path
from typing import Any


class ScriptedChannel:
    """Replays scripted call answers, DTMF keys, and replies from a JSON scenario."""

    def __init__(self, scenario_path: str | Path) -> None:
        """Load scenario data from scenario_path."""
        data: dict[str, Any] = json.loads(
            Path(scenario_path).read_text(encoding="utf-8")
        )
        self.scenario = data
        self.scripts: dict[str, dict[str, Any]] = data.get("scripts", {})
        self.said: list[str] = []
        self._current_visit_id: str | None = None
        self._queues: dict[str, list[str]] = {}
        self._positions: dict[str, int] = {}

    def dial(self, visit_id: str, attempt: int) -> bool:
        """Return whether the visit's script answers on the given 1-based attempt."""
        self._current_visit_id = visit_id
        script = self.scripts.get(visit_id)
        if script is None or attempt < 1:
            return False
        attempts = script.get("attempts", [])
        if attempt > len(attempts):
            return False
        return bool(attempts[attempt - 1].get("answered", False))

    def say(self, text: str) -> None:
        """Record and print an agent message."""
        self.said.append(text)
        print(f"AGENT: {text}")

    def listen(self) -> str | None:
        """Return the next key or reply for the current visit, or None when exhausted."""
        visit_id = self._current_visit_id
        if visit_id is None or visit_id not in self.scripts:
            return None
        if visit_id not in self._queues:
            script = self.scripts[visit_id]
            self._queues[visit_id] = list(script.get("keys", [])) + list(
                script.get("replies", [])
            )
            self._positions[visit_id] = 0
        queue = self._queues[visit_id]
        pos = self._positions[visit_id]
        if pos >= len(queue):
            return None
        self._positions[visit_id] = pos + 1
        return str(queue[pos])
