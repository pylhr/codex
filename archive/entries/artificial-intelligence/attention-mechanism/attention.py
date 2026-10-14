"""Scaled dot-product attention from first principles (pure Python).

This prototype intentionally avoids NumPy so that every step of the operation
is visible. A vectorised equivalent using NumPy is described at the bottom of
the module for readers who want the fast version.

Attention(Q, K, V) = softmax(Q K^T / sqrt(d_k)) V
"""

from __future__ import annotations

import math
from typing import Iterable, Sequence

Vector = Sequence[float]
Matrix = Sequence[Vector]


def dot(a: Vector, b: Vector) -> float:
    return sum(x * y for x, y in zip(a, b))


def softmax(scores: list[float]) -> list[float]:
    if not scores:
        return []
    largest = max(scores)
    exps = [math.exp(score - largest) for score in scores]
    total = sum(exps)
    return [value / total for value in exps]


def transpose(matrix: Matrix) -> list[list[float]]:
    return [list(column) for column in zip(*matrix)]


def scaled_dot_product_attention(
    queries: Matrix,
    keys: Matrix,
    values: Matrix,
    mask: Iterable[Iterable[bool]] | None = None,
) -> tuple[list[list[float]], list[list[float]]]:
    """Return (output, attention_weights).

    ``mask`` may be supplied as a matrix of booleans where ``False`` marks a
    position that must not be attended to.
    """
    if not queries or not keys:
        return [], []
    dimension = len(queries[0])
    scale = 1.0 / math.sqrt(dimension)

    transposed_keys = transpose(keys)
    mask_rows = [list(row) for row in mask] if mask is not None else None

    weights: list[list[float]] = []
    outputs: list[list[float]] = []
    for row_index, query in enumerate(queries):
        scores: list[float] = []
        for column_index, key in enumerate(transposed_keys):
            score = dot(query, key) * scale
            if mask_rows is not None and not mask_rows[row_index][column_index]:
                score = float("-inf")
            scores.append(score)
        row_weights = softmax(scores)
        weights.append(row_weights)
        output = [
            sum(weight * value[position] for position, weight in enumerate(row_weights))
            for value in transpose(values)
        ]
        outputs.append(output)

    return outputs, weights


def _demo() -> None:
    queries = [[1.0, 0.0]]
    keys = [[1.0, 0.0], [0.0, 1.0]]
    values = [[10.0, 0.0], [0.0, 10.0]]

    output, weights = scaled_dot_product_attention(queries, keys, values)
    print("weights:", [round(w, 4) for w in weights[0]])
    print("output:", [round(v, 4) for v in output[0]])


# Vectorised equivalent (for reference, not executed here):
#
#   scores = queries @ keys.T / math.sqrt(d_k)
#   weights = softmax(scores, axis=-1)
#   output = weights @ values

if __name__ == "__main__":
    _demo()
