from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, TypeVar

from flask import current_app

T = TypeVar("T")


@dataclass
class RateLimiter:
    last_call_at: dict[str, float] = field(default_factory=lambda: defaultdict(float))

    def wait(self, source: str) -> None:
        interval = current_app.config.get("RATE_LIMIT_MIN_INTERVAL_MS", 1000) / 1000
        elapsed = time.monotonic() - self.last_call_at[source]
        if elapsed < interval:
            time.sleep(interval - elapsed)
        self.last_call_at[source] = time.monotonic()

    def call(self, source: str, func: Callable[[], T], retries: int = 2) -> T:
        delay = 1.0
        last_error: Exception | None = None
        for _attempt in range(retries + 1):
            self.wait(source)
            try:
                return func()
            except Exception as error:  # External providers are intentionally isolated.
                last_error = error
                time.sleep(delay)
                delay *= 2
        assert last_error is not None
        raise last_error


limiter = RateLimiter()
