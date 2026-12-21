"""A Bloom filter: a space-efficient probabilistic set that supports
membership testing with no false negatives (an item that was added
always tests as present) but a tunable false-positive rate (an item
never added may occasionally test as present too).
"""

from __future__ import annotations

import hashlib
import math

__all__ = ["BloomFilter"]


class BloomFilter:
    def __init__(self, expected_items: int, false_positive_rate: float = 0.01) -> None:
        if expected_items <= 0:
            raise ValueError("expected_items must be positive")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1 (exclusive)")

        # Standard optimal-size formulas for a Bloom filter: the bit
        # array size m and the number of hash functions k, derived
        # from the expected item count n and target false-positive
        # rate p.
        self._size = max(1, math.ceil(-(expected_items * math.log(false_positive_rate)) / (math.log(2) ** 2)))
        self._hash_count = max(1, round((self._size / expected_items) * math.log(2)))

        self._bits = 0  # a single Python int used as a dense bit array
        self._count = 0

    def _hash_indices(self, item: str) -> list[int]:
        # Two independent, reproducible base hashes via hashlib (not
        # Python's built-in hash()) - hash() is salted per-process by
        # PYTHONHASHSEED for security, so the SAME string would map to
        # DIFFERENT bit positions across two separate runs, breaking
        # any scenario that persists the filter's bits and expects a
        # later process to agree on where a given item's bits are.
        encoded = item.encode("utf-8")
        h1 = int.from_bytes(hashlib.sha256(encoded).digest()[:8], "big")
        h2 = int.from_bytes(hashlib.md5(encoded).digest()[:8], "big")

        # Kirsch-Mitzenmacher double hashing: k independent-enough
        # hash values derived from just two real hashes (h1 + i*h2),
        # rather than computing k separate hash functions outright.
        return [(h1 + i * h2) % self._size for i in range(self._hash_count)]

    def add(self, item: str) -> None:
        for index in self._hash_indices(item):
            self._bits |= 1 << index
        self._count += 1

    def __contains__(self, item: str) -> bool:
        return all(self._bits & (1 << index) for index in self._hash_indices(item))

    def __len__(self) -> int:
        # The number of items added, not an exact set cardinality (a
        # Bloom filter cannot report that) - purely for the caller's
        # own bookkeeping and for the false-positive-rate estimate.
        return self._count

    def estimated_false_positive_rate(self) -> float:
        if self._count == 0:
            return 0.0
        # The standard formula for a Bloom filter's current estimated
        # false-positive rate, given how many bits are actually set
        # after `count` insertions - this rises above the originally
        # targeted rate once more items are added than the filter was
        # sized for.
        return (1 - math.exp(-self._hash_count * self._count / self._size)) ** self._hash_count
