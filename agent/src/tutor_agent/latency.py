"""Reply delay: from the student's last word to the tutor's first sound."""

from statistics import median


class ReplyDelays:
    """Collects the delay of each reply in one session, in seconds."""

    def __init__(self) -> None:
        self._delays: list[float] = []

    def add(self, seconds: float | None) -> None:
        """Add one reply. The greeting has no delay (None) and is skipped."""
        if seconds is not None:
            self._delays.append(seconds)

    def summary(self) -> str:
        if not self._delays:
            return "reply delay: no replies measured"
        ms = [round(d * 1000) for d in self._delays]
        return (
            f"reply delay: {len(ms)} replies, median {round(median(ms))} ms, slowest {max(ms)} ms"
        )
