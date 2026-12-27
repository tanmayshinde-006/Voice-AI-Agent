"""LangGraph state schema and runtime context for orchestration."""

from dataclasses import dataclass
from typing import Any, TypedDict

from app.channels.base import CustomerChannel


class RunState(TypedDict):
    """Serializable state passed between graph nodes and checkpointed."""

    run_id: str
    queue: list[str]
    current: str | None
    call: dict[str, Any] | None
    detail: dict[str, Any] | None
    decision: dict[str, Any] | None
    processed: list[str]
    fill_waitlist: bool
    waitlist_allowed: list[str] | None
    schedule: list[dict[str, Any]]


@dataclass
class RunContext:
    """Non-checkpointed runtime objects injected into graph nodes."""

    channel: CustomerChannel
    auto_approve: bool = False
    inject_fault: str | None = None
