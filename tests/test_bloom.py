import subprocess
import sys

import pytest

from probabilistic_set import BloomFilter


class TestConstruction:
    def test_zero_expected_items_raises(self):
        with pytest.raises(ValueError, match="expected_items"):
            BloomFilter(expected_items=0)

    def test_negative_expected_items_raises(self):
        with pytest.raises(ValueError, match="expected_items"):
            BloomFilter(expected_items=-5)

    def test_false_positive_rate_zero_raises(self):
        with pytest.raises(ValueError, match="false_positive_rate"):
            BloomFilter(expected_items=10, false_positive_rate=0)

    def test_false_positive_rate_one_raises(self):
        with pytest.raises(ValueError, match="false_positive_rate"):
            BloomFilter(expected_items=10, false_positive_rate=1)

    def test_false_positive_rate_above_one_raises(self):
        with pytest.raises(ValueError, match="false_positive_rate"):
            BloomFilter(expected_items=10, false_positive_rate=1.5)


class TestNoFalseNegatives:
    def test_every_added_item_tests_as_present(self):
        """The one guarantee a Bloom filter must never break: a
        false negative. Checked over a few hundred items, not just
        one or two."""
        bf = BloomFilter(expected_items=500, false_positive_rate=0.01)
        items = [f"item-{i}" for i in range(500)]
        for item in items:
            bf.add(item)
        assert all(item in bf for item in items)

    def test_a_single_added_item_is_present(self):
        bf = BloomFilter(expected_items=10)
        bf.add("hello")
        assert "hello" in bf


class TestFalsePositiveRate:
    def test_an_unseen_item_in_an_empty_filter_is_never_present(self):
        bf = BloomFilter(expected_items=100)
        assert "never added" not in bf

    def test_false_positive_rate_stays_roughly_near_the_target(self):
        """Not an exact guarantee (it's probabilistic by nature), but
        the measured false-positive rate on a large sample of unseen
        items should land in the right ballpark for the configured
        target, not be wildly off (e.g. 50% when 1% was requested)."""
        bf = BloomFilter(expected_items=1000, false_positive_rate=0.01)
        for i in range(1000):
            bf.add(f"known-{i}")

        false_positives = sum(1 for i in range(1000, 11000) if f"known-{i}" in bf)
        rate = false_positives / 10000
        assert rate < 0.05  # generously above the 1% target, but far below a broken implementation

    def test_estimated_false_positive_rate_is_zero_before_any_insertions(self):
        bf = BloomFilter(expected_items=100)
        assert bf.estimated_false_positive_rate() == 0.0

    def test_estimated_false_positive_rate_rises_with_more_insertions(self):
        bf = BloomFilter(expected_items=100, false_positive_rate=0.01)
        rate_at_start = bf.estimated_false_positive_rate()
        for i in range(500):  # far more than the filter was sized for
            bf.add(f"item-{i}")
        rate_after_overload = bf.estimated_false_positive_rate()
        assert rate_after_overload > rate_at_start


class TestLen:
    def test_len_counts_items_added_not_exact_cardinality(self):
        bf = BloomFilter(expected_items=100)
        bf.add("a")
        bf.add("b")
        bf.add("a")  # adding the same item again still counts as an insertion
        assert len(bf) == 3


class TestDeterminismAcrossHashSeeds:
    def test_hash_positions_are_identical_across_different_pythonhashseed_values(self):
        """The core correctness concern: using Python's built-in
        hash() for strings would be salted per-process by
        PYTHONHASHSEED, meaning the SAME item could map to DIFFERENT
        bit positions in two separate runs - breaking any scenario
        that persists a filter's bits and expects later processes to
        agree on them. hashlib-based hashing must NOT vary with
        PYTHONHASHSEED."""
        script = (
            "import sys; sys.path.insert(0, 'src'); "
            "from probabilistic_set import BloomFilter; "
            "bf = BloomFilter(1000, 0.01); "
            "print(bf._hash_indices('hello'))"
        )
        results = set()
        for seed in ["1", "99", "12345"]:
            proc = subprocess.run(
                [sys.executable, "-c", script],
                capture_output=True,
                text=True,
                env={"PYTHONHASHSEED": seed, "PATH": __import__("os").environ.get("PATH", "")},
            )
            results.add(proc.stdout.strip())
        assert len(results) == 1, f"hash positions varied across PYTHONHASHSEED values: {results}"
