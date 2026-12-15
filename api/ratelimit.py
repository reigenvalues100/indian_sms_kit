"""In-memory sliding-window rate limiter (single process)."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 3600, max_keys: int = 50_000):
        self.limit, self.window, self.max_keys = limit, window_seconds, max_keys
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, now: float | None = None) -> Tuple[bool, int, int]:
        """Record a hit. Returns (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic() if now is None else now
        if len(self._hits) > self.max_keys:
            self._purge(now)
        q = self._hits[key]
        while q and q[0] <= now - self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False, 0, max(1, int(q[0] + self.window - now) + 1)
        q.append(now)
        return True, self.limit - len(q), 0

    def _purge(self, now: float) -> None:
        for k in [k for k, q in self._hits.items() if not q or q[-1] <= now - self.window]:
            del self._hits[k]
