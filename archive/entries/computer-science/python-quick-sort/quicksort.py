"""A small quicksort exercise (Lomuto partition scheme)."""

from __future__ import annotations


def partition(items: list[int], low: int, high: int) -> int:
    """Partition ``items[low:high + 1]`` and return the pivot index."""
    pivot = items[high]
    boundary = low - 1
    for index in range(low, high):
        if items[index] <= pivot:
            boundary += 1
            items[boundary], items[index] = items[index], items[boundary]
    items[boundary + 1], items[high] = items[high], items[boundary + 1]
    return boundary + 1


def quicksort(items: list[int], low: int = 0, high: int | None = None) -> list[int]:
    """Sort ``items`` in place and return it."""
    if high is None:
        high = len(items) - 1
    if low < high:
        pivot = partition(items, low, high)
        quicksort(items, low, pivot - 1)
        quicksort(items, pivot + 1, high)
    return items


if __name__ == "__main__":
    data = [10, 7, 8, 9, 1, 5]
    print(quicksort(data))
