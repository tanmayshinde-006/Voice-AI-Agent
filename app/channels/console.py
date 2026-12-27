"""Interactive console channel for manual simulated calls."""


class ConsoleChannel:
    """Reads customer responses from stdin and prints agent prompts to stdout."""

    def dial(self, visit_id: str, attempt: int) -> bool:
        """Ask the operator whether the customer answers the call."""
        answer = input("Answer call? (y/n) ").strip().lower()
        return answer in ("y", "yes")

    def say(self, text: str) -> None:
        """Print an agent message prefixed with AGENT:."""
        print(f"AGENT: {text}")

    def listen(self) -> str | None:
        """Read a customer reply from stdin; return None for an empty line."""
        reply = input("CUSTOMER: ").strip()
        return reply or None
