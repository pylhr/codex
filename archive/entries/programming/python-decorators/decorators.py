"""Decorator patterns collected for reference."""

from __future__ import annotations

import functools
import time
from typing import Any, Callable


def timed(func: Callable) -> Callable:
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        print(f"{func.__name__} took {elapsed:.6f}s")
        return result

    return wrapper


def retry(times: int = 3) -> Callable:
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any):
            last_error: Exception | None = None
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as error:  # noqa: BLE001 - demo of retry semantics
                    last_error = error
                    print(f"attempt {attempt} failed: {error}")
            raise last_error  # type: ignore[misc]

        return wrapper

    return decorator


@timed
@retry(times=2)
def flaky(value: int) -> int:
    if value < 0:
        raise ValueError("value must be non-negative")
    return value * value


if __name__ == "__main__":
    print(flaky(4))
