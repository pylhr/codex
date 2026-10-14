"""Gradient descent on a simple quadratic objective."""

from __future__ import annotations


def loss(x: float) -> float:
    return (x - 3.0) ** 2 + 1.0


def gradient(x: float) -> float:
    return 2.0 * (x - 3.0)


def gradient_descent(start: float, lr: float, steps: int) -> list[tuple[float, float]]:
    """Return the (x, loss) trajectory for ``steps`` iterations."""
    x = start
    history: list[tuple[float, float]] = []
    for _ in range(steps):
        x = x - lr * gradient(x)
        history.append((x, loss(x)))
    return history


if __name__ == "__main__":
    for step, (x, value) in enumerate(gradient_descent(start=-2.0, lr=0.1, steps=20)):
        print(f"{step:02d}  x={x:8.4f}  loss={value:8.4f}")
