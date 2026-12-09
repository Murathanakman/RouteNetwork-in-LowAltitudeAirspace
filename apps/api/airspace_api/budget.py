from collections import deque
from dataclasses import dataclass, field
from math import ceil
from os import getenv
from time import monotonic


@dataclass(slots=True)
class RequestWindow:
    limit: int
    seconds: int
    admitted_at: deque[float] = field(default_factory=deque)

    def retry_after(self, now: float) -> int:
        while self.admitted_at and self.admitted_at[0] + self.seconds <= now:
            self.admitted_at.popleft()
        if len(self.admitted_at) == self.limit:
            return ceil(self.admitted_at[0] + self.seconds - now)
        return 0


class InterpretationBudget:
    def __init__(self, windows: tuple[RequestWindow, ...]) -> None:
        self.windows = windows

    @classmethod
    def from_environment(cls) -> "InterpretationBudget":
        windows = []
        for name, seconds in (
            ("AIRSPACE_LLM_REQUESTS_PER_MINUTE", 60),
            ("AIRSPACE_LLM_REQUESTS_PER_DAY", 86_400),
        ):
            value = getenv(name, "").strip()
            if not value:
                continue
            try:
                limit = int(value)
            except ValueError:
                raise ValueError(f"{name} must be a positive integer") from None
            if limit < 1:
                raise ValueError(f"{name} must be a positive integer")
            windows.append(RequestWindow(limit, seconds))
        return cls(tuple(windows))

    def admit(self) -> int:
        """Return zero when admitted, or the seconds until quota is available."""
        now = monotonic()
        retry_after = max((window.retry_after(now) for window in self.windows), default=0)
        if retry_after == 0:
            for window in self.windows:
                window.admitted_at.append(now)
        return retry_after
