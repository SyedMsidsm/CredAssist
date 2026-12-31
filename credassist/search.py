"""Finds the guide sections closest to a question. About 150 sections, so plain memory search."""
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .guides import Section, load_sections

Embed = Callable[[list[str]], np.ndarray]  # one row per text, each of length 1
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_CACHE = Path(__file__).parents[1] / ".model-cache"
VECTORS = "vectors.npz"


class StaleVectors(RuntimeError):
    pass


@dataclass(frozen=True)
class Match:
    section: Section
    score: float


def _words(section: Section) -> str:
    return f"{section.guide_title}. {section.heading}. {section.text}"


def _digest(sections: list[Section]) -> str:
    everything = "\x00".join(f"{s.id}\x00{_words(s)}" for s in sections)
    return hashlib.sha256(everything.encode("utf-8")).hexdigest()


class SearchIndex:
    def __init__(self, sections: list[Section], vectors: np.ndarray, embed: Embed) -> None:
        self.sections, self._vectors, self._embed = sections, vectors, embed

    def find(self, question: str, limit: int = 5) -> list[Match]:
        """Best first."""
        scores = self._vectors @ self._embed([question])[0]
        return [Match(self.sections[i], float(scores[i])) for i in np.argsort(-scores)[:limit]]


def save_vectors(content_dir: Path, embed: Embed) -> None:
    sections = load_sections(content_dir)
    np.savez(Path(content_dir) / VECTORS,
             vectors=embed([_words(s) for s in sections]), digest=np.array(_digest(sections)))


def load_index(content_dir: Path, embed: Embed) -> SearchIndex:
    sections = load_sections(content_dir)
    path = Path(content_dir) / VECTORS
    if not path.exists():
        raise StaleVectors("No vectors yet. Run: python scripts/build_vectors.py")
    with np.load(path) as saved:
        if str(saved["digest"]) != _digest(sections):
            raise StaleVectors("The guides changed. Run: python scripts/build_vectors.py")
        return SearchIndex(sections, saved["vectors"], embed)


def minilm() -> Embed:
    from fastembed import TextEmbedding  # heavy, so only when real search is needed

    model = TextEmbedding(MODEL, cache_dir=str(MODEL_CACHE), threads=1)

    def embed(texts: list[str]) -> np.ndarray:
        rows = np.array(list(model.embed(texts, batch_size=16)), dtype=np.float32)
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)

    return embed
