"""Loads the search index, runs 20 searches and prints the peak memory used (Linux only)."""
import resource
import time
from pathlib import Path

from credassist.search import load_index, minilm

start = time.monotonic()
index = load_index(Path(__file__).parents[1] / "content", minilm())
loaded = time.monotonic()
for number in range(20):
    index.find(f"why did my credit score drop after late payment number {number}")
done = time.monotonic()
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # KiB on Linux
print(f"peak memory: {peak:.0f} MB")
print(f"load: {loaded - start:.1f} s, one search: {(done - loaded) / 20:.2f} s")
