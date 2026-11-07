"""FIFO buffer holding items that wait in front of a station."""

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    """A product moving along the line."""

    id: int
    created_at: float


class Buffer:
    """First-in-first-out queue. `capacity=None` means unbounded.

    Bounded capacity (needed later for blocking) is checked by the caller via `is_full`;
    the buffer itself refuses to overflow so a logic bug fails loudly.
    """

    def __init__(self, capacity: int | None = None) -> None:
        if capacity is not None and capacity < 1:
            raise ValueError(f"capacity must be >= 1 or None, got {capacity}")
        self.capacity = capacity
        self._items: deque[Item] = deque()

    def __len__(self) -> int:
        return len(self._items)

    @property
    def is_full(self) -> bool:
        return self.capacity is not None and len(self._items) >= self.capacity

    def put(self, item: Item) -> None:
        if self.is_full:
            raise OverflowError("buffer is full")
        self._items.append(item)

    def get(self) -> Item:
        return self._items.popleft()

    def get_last(self) -> Item:
        """Remove the newest item (used to divert the excess to a warehouse)."""
        return self._items.pop()
