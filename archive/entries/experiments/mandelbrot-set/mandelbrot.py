"""Render a small slice of the Mandelbrot set to an SVG string."""

from __future__ import annotations


def escape(c_real: float, c_imag: float, max_iter: int = 40, radius: float = 2.0) -> int:
    z_real = z_imag = 0.0
    for iteration in range(max_iter):
        z_real, z_imag = z_real * z_real - z_imag * z_imag + c_real, 2 * z_real * z_imag + c_imag
        if z_real * z_real + z_imag * z_imag > radius * radius:
            return iteration
    return max_iter


def render(width: int = 60, height: int = 30) -> str:
    rows: list[str] = []
    for row in range(height):
        imag = -1.2 + 2.4 * row / height
        cells = []
        for col in range(width):
            real = -2.2 + 3.0 * col / width
            cells.append(escape(real, imag))
        rows.append("".join("#" if value < 40 else " " for value in cells))
    return "\n".join(rows)


if __name__ == "__main__":
    print(render())
