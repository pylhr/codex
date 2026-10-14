"""Day-to-day NumPy matrix operations used as reference notes."""

from __future__ import annotations

import numpy as np


def main() -> None:
    a = np.arange(9, dtype=float).reshape(3, 3)
    b = np.eye(3)

    print("matrix product:\n", a @ b)

    column = np.array([[1.0], [2.0], [3.0]])
    print("broadcast add shape:", (a + column).shape)

    # Solve a linear system instead of inverting the matrix.
    rhs = np.array([1.0, 0.0, -1.0])
    solution = np.linalg.solve(a + np.eye(3), rhs)
    print("solution:", solution)


if __name__ == "__main__":
    main()
