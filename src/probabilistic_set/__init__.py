"""A Bloom filter: probabilistic set membership with configurable
false-positive rate."""

from .bloom import BloomFilter

__version__ = "0.1.0"

__all__ = ["BloomFilter"]
