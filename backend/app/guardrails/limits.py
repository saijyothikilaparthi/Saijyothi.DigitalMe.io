"""Traffic limits: questions per visitor and in total, open connections, allowed origins.

Counted in memory, so they reset on restart and assume one server process. A
visitor is an IP address; behind a proxy, run uvicorn with --proxy-headers and
--forwarded-allow-ips, or every visitor looks like the proxy.
"""

from __future__ import annotations

import os
import time
from collections import Counter, deque
from collections.abc import Callable

MINUTE, HOUR, DAY = 60, 3600, 86_400

LIMIT_REPLY = "That's a lot of questions in a short time. Please wait a little and ask again."
TOTAL_LIMIT_REPLY = "I've had as many questions as I can answer for now. Please come back later."

ALLOWED_ORIGINS = frozenset(
    o.strip().rstrip("/")
    for o in os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
)


def origin_allowed(origin: str | None, allowed: frozenset[str] = ALLOWED_ORIGINS, host: str | None = None) -> bool:
    """Browsers always send Origin, so this stops other websites using the twin from
    their visitors' browsers. Scripts can send any value or none; limits cover them.

    The server's own page (same address as `host`, the Host the browser connected to) is
    always allowed, so a shared link works whatever address the tunnel gives it."""
    if origin is None or origin.rstrip("/") in allowed:
        return True
    return host is not None and origin.rstrip("/").split("://", 1)[-1].lower() == host.lower()


class Limits:
    def __init__(
        self,
        per_minute: int = 10,        # questions from one visitor
        per_hour: int = 100,
        total_per_day: int = 800,    # from everyone: protects the model's free allowance
        connections_each: int = 5,
        connections_total: int = 20,
        talking_each: int = 2,       # voice connections cost much more CPU
        talking_total: int = 3,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.per_minute, self.per_hour, self.total_per_day = per_minute, per_hour, total_per_day
        self.caps = {"chat": (connections_each, connections_total), "talk": (talking_each, talking_total)}
        self.clock = clock
        self._asked: dict[str, deque[float]] = {}
        self._all: deque[float] = deque()
        self._open: dict[str, Counter[str]] = {kind: Counter() for kind in self.caps}

    def question(self, visitor: str) -> str | None:
        """Count one question. Returns the reply to give instead if over a limit
        (refused questions aren't counted)."""
        now = self.clock()
        while self._all and now - self._all[0] >= DAY:
            self._all.popleft()
        asked = self._asked.setdefault(visitor, deque())
        while asked and now - asked[0] >= HOUR:
            asked.popleft()
        if len(asked) >= self.per_hour or sum(now - t < MINUTE for t in asked) >= self.per_minute:
            return LIMIT_REPLY
        if len(self._all) >= self.total_per_day:
            return TOTAL_LIMIT_REPLY
        asked.append(now)
        self._all.append(now)
        if len(self._asked) > 1000:  # forget visitors who have gone quiet
            self._asked = {v: q for v, q in self._asked.items() if q and now - q[-1] < HOUR}
        return None

    def connect(self, kind: str, visitor: str) -> bool:
        each, total = self.caps[kind]
        open_ = self._open[kind]
        if open_[visitor] >= each or sum(open_.values()) >= total:
            return False
        open_[visitor] += 1
        return True

    def disconnect(self, kind: str, visitor: str) -> None:
        open_ = self._open[kind]
        open_[visitor] -= 1
        if open_[visitor] <= 0:
            del open_[visitor]


class AudioBudget:
    """A microphone sends audio at the speed it records it. Anything much faster, or a
    session left open too long, is refused."""

    def __init__(
        self, bytes_per_s: int = 32_000, burst_s: float = 5, longest_s: float = 600,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.bytes_per_s, self.burst_s, self.longest_s, self.clock = bytes_per_s, burst_s, longest_s, clock
        self.start, self.received = clock(), 0

    def take(self, size: int) -> bool:
        elapsed = self.clock() - self.start
        self.received += size
        return elapsed <= self.longest_s and self.received <= (elapsed * 1.25 + self.burst_s) * self.bytes_per_s
