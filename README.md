# probabilistic-set

A Bloom filter: a space-efficient probabilistic set that supports
membership testing with no false negatives (an added item always
tests as present) but a tunable false-positive rate.

## Decisions worth knowing

- **Hash positions are computed with `hashlib` (SHA-256 and MD5), not
  Python's built-in `hash()`.** Python salts `hash()` for strings per
  process via `PYTHONHASHSEED` (a security measure against hash-flood
  attacks), so the *same* item would map to *different* bit positions
  in two separate runs - fine for a filter that lives and dies within
  one process, but a correctness bug for any scenario that persists
  the filter's bits and expects a later process to agree on where a
  given item's bits are. Checked directly across actual subprocess
  runs with different `PYTHONHASHSEED` values, confirming identical
  hash positions in every case.
- **k hash values are derived from just two real hashes via
  Kirsch-Mitzenmacher double hashing** (`h1 + i*h2`), rather than
  computing k independent hash functions outright - a well-established
  technique that's provably good enough in practice while being far
  cheaper than k separate hash computations per insertion/lookup.
- **Bit array size and hash count are derived from the standard
  optimal-sizing formulas**, given the caller's expected item count
  and target false-positive rate - not arbitrary constants - so the
  filter is actually sized to deliver close to the rate the caller
  asked for.
- **No false negative is ever possible by construction**: `add()`
  only ever sets bits, never clears any, so every bit an item's hash
  positions touched when added stays set forever, and `__contains__`
  can only return `False` if at least one of those bits somehow isn't
  set - which cannot happen for anything actually added.

## Usage

```python
from probabilistic_set import BloomFilter

seen = BloomFilter(expected_items=10_000, false_positive_rate=0.01)
seen.add("spammer@example.com")
"spammer@example.com" in seen   # True, guaranteed
"unknown@example.com" in seen   # usually False, ~1% chance of a false positive
```

## Tests

`pytest` (13 tests) plus an end-to-end demo: a spam-sender filter
sized for 10,000 entries, checked for zero false negatives, a
measured false-positive rate against 20,000 legitimate addresses, a
bit-array memory-efficiency comparison, and a deliberate 50x
overload showing the estimated false-positive rate climb accordingly.

- `test_every_added_item_tests_as_present` is the direct regression
  coverage for the no-false-negatives guarantee, over 500 items.
- `test_hash_positions_are_identical_across_different_pythonhashseed_values`
  is the direct regression coverage for the hashlib-over-`hash()`
  decision, run as real subprocesses with different
  `PYTHONHASHSEED` environment values.
- `test_estimated_false_positive_rate_rises_with_more_insertions`
  covers the overload-degrades-accuracy behavior.

## Known limitations

- No support for removing an item (a standard limitation of Bloom
  filters - clearing a bit could silently break membership for any
  other item sharing that bit position). A Counting Bloom Filter
  variant would be needed for deletion support, which this project
  does not implement.
- `len()` reports the number of insertions performed, not an exact or
  even estimated set cardinality - a Bloom filter cannot report
  either.
- Only string items are supported (encoded via UTF-8 before hashing).
