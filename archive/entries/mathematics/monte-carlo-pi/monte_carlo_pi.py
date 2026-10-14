"""Estimate pi with a simple Monte Carlo simulation."""

from __future__ import annotations

import math
import random


def estimate_pi(samples: int, seed: int = 0) -> float:
    rng = random.Random(seed)
    inside = 0
    for _ in range(samples):
        x = rng.random()
        y = rng.random()
        if x * x + y * y <= 1.0:
            inside += 1
    return 4.0 * inside / samples


if __name__ == "__main__":
    for power in range(2, 7):
        count = 10 ** power
        estimate = estimate_pi(count, seed=power)
        print(f"n={count:>8}  pi~{estimate:.6f}  error={abs(estimate - math.pi):.6f}")
