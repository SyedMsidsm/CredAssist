"""Turns every guide section into a vector and saves them in content/vectors.npz."""
from pathlib import Path

from credassist.search import minilm, save_vectors

save_vectors(Path(__file__).parents[1] / "content", minilm())
print("Saved content/vectors.npz")
