"""Optional timing of processing stages.

Stages cost next to nothing unless `record_stages` is active in the same thread.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar


class StageTimes:
    """Seconds spent in each stage, without the time of other stages inside it."""

    def __init__(self) -> None:
        self.seconds: dict[str, float] = {}
        self._inner = [0.0]  # time of finished stages inside each stage that is still open

    @contextmanager
    def measure(self, name: str) -> Iterator[None]:
        self.seconds.setdefault(name, 0.0)
        self._inner.append(0.0)
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            self.seconds[name] += elapsed - self._inner.pop()
            self._inner[-1] += elapsed


_active: ContextVar[StageTimes | None] = ContextVar("active_stage_times", default=None)


@contextmanager
def stage(name: str) -> Iterator[None]:
    """Mark a processing stage. Works as a context manager and as a function decorator."""
    times = _active.get()
    if times is None:
        yield
    else:
        with times.measure(name):
            yield


@contextmanager
def record_stages() -> Iterator[StageTimes]:
    """Collect the times of all stages that run inside the block."""
    times = StageTimes()
    token = _active.set(times)
    try:
        yield times
    finally:
        _active.reset(token)
