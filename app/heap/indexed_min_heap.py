from __future__ import annotations

from decimal import Decimal
from typing import Hashable, TypeVar

K = TypeVar("K", bound=Hashable)


class IndexedMinHeap:
    """Min-heap keyed by an arbitrary hashable id, supporting O(log n) value updates.

    Ties on value are broken by insertion sequence, so the longest-waiting node wins.
    """

    def __init__(self) -> None:
        self._heap: list[tuple[Decimal, int, Hashable]] = []
        self._positions: dict[Hashable, int] = {}
        self._seq = 0

    def __len__(self) -> int:
        return len(self._heap)

    def __contains__(self, key: Hashable) -> bool:
        return key in self._positions

    def value_of(self, key: Hashable) -> Decimal:
        return self._heap[self._positions[key]][0]

    def snapshot(self) -> dict[Hashable, Decimal]:
        return {key: self._heap[idx][0] for key, idx in self._positions.items()}

    def push(self, key: Hashable, value: Decimal) -> None:
        if key in self._positions:
            raise KeyError(f"key already present: {key!r}")
        self._seq += 1
        self._heap.append((Decimal(value), self._seq, key))
        idx = len(self._heap) - 1
        self._positions[key] = idx
        self._sift_up(idx)

    def peek_min(self) -> Hashable:
        if not self._heap:
            raise IndexError("peek_min on empty heap")
        return self._heap[0][2]

    def pop_min(self) -> Hashable:
        if not self._heap:
            raise IndexError("pop_min on empty heap")
        key = self._heap[0][2]
        self.remove(key)
        return key

    def update(self, key: Hashable, new_value: Decimal) -> None:
        idx = self._positions[key]
        _, seq, _ = self._heap[idx]
        self._heap[idx] = (Decimal(new_value), seq, key)
        self._sift_up(idx)
        self._sift_down(self._positions[key])

    def increment(self, key: Hashable, delta: Decimal) -> None:
        self.update(key, self.value_of(key) + Decimal(delta))

    def remove(self, key: Hashable) -> None:
        idx = self._positions.pop(key)
        last = self._heap.pop()
        if idx < len(self._heap):
            self._heap[idx] = last
            self._positions[last[2]] = idx
            self._sift_up(idx)
            self._sift_down(self._positions[last[2]])

    def _swap(self, i: int, j: int) -> None:
        self._heap[i], self._heap[j] = self._heap[j], self._heap[i]
        self._positions[self._heap[i][2]] = i
        self._positions[self._heap[j][2]] = j

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self._heap[idx][:2] < self._heap[parent][:2]:
                self._swap(idx, parent)
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        size = len(self._heap)
        while True:
            smallest = idx
            for child in (2 * idx + 1, 2 * idx + 2):
                if child < size and self._heap[child][:2] < self._heap[smallest][:2]:
                    smallest = child
            if smallest == idx:
                return
            self._swap(idx, smallest)
            idx = smallest
