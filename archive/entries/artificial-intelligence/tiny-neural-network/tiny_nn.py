"""A minimal two-layer neural network written with plain Python lists."""

from __future__ import annotations

import math
import random


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def sigmoid_prime(a: float) -> float:
    return a * (1.0 - a)


def dot(weights: list[float], inputs: list[float]) -> float:
    return sum(w * x for w, x in zip(weights, inputs))


def forward(weights: list[list[float]], bias: list[float], inputs: list[float]) -> list[float]:
    return [sigmoid(dot(row, inputs) + b) for row, b in zip(weights, bias)]


def train(weights: list[list[float]], bias: list[float], sample: list[float], target: float, lr: float) -> float:
    hidden = forward(weights, bias, sample)
    output = sigmoid(sum(hidden) / len(hidden))
    error = (output - target) * sigmoid_prime(output)
    for index, value in enumerate(hidden):
        weights[index][0] -= lr * error * value
        bias[index] -= lr * error
    return (output - target) ** 2


if __name__ == "__main__":
    random.seed(7)
    weights = [[random.uniform(-1, 1)] * 2 for _ in range(4)]
    bias = [0.0] * 4
    for epoch in range(200):
        loss = train(weights, bias, [0.2, 0.8], 1.0, lr=0.1)
        if epoch % 50 == 0:
            print(f"epoch {epoch:3d}  loss={loss:.5f}")
