"""Protocol defining the customer interaction channel."""

from typing import Protocol


class CustomerChannel(Protocol):
    """Interface implemented by scripted, console, and real telephony channels."""

    def dial(self, visit_id: str, attempt: int) -> bool:
        """Attempt to reach the customer; return True if answered."""
        ...

    def say(self, text: str) -> None:
        """Deliver an agent prompt to the customer."""
        ...

    def listen(self) -> str | None:
        """Return the customer's key press or reply, or None for silence."""
        ...
