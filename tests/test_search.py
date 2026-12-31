import re

import numpy as np
import pytest

from credassist.search import StaleVectors, load_index, save_vectors

WORDS = ["late", "payment", "card", "limit", "loan", "report"]


def fake_embed(texts):
    rows = []
    for text in texts:
        found = re.findall(r"[a-z]+", text.lower())
        row = np.array([found.count(w) for w in WORDS], dtype=float) + 1e-9
        rows.append(row / np.linalg.norm(row))
    return np.array(rows)


@pytest.fixture
def content_dir(tmp_path):
    (tmp_path / "guides.toml").write_text(
        '[[guides]]\nid = "demo"\nfile = "demo.md"\ntitle = "Demo"\nkind = "bank"\n', encoding="utf-8")
    (tmp_path / "demo.md").write_text(
        "## Card limit\nYour card limit.\n## Late payment\nA late payment hurts.\n## Loan\nAbout a loan.\n",
        encoding="utf-8")
    return tmp_path


def test_best_match_comes_first(content_dir):
    save_vectors(content_dir, fake_embed)
    index = load_index(content_dir, fake_embed)
    matches = index.find("late payment")
    assert matches[0].section.id == "demo#late-payment"
    assert [m.score for m in matches] == sorted((m.score for m in matches), reverse=True)
    assert len(index.find("late payment", limit=1)) == 1


def test_changed_guide_needs_new_vectors(content_dir):
    save_vectors(content_dir, fake_embed)
    (content_dir / "demo.md").write_text("## Late payment\nNew words.\n", encoding="utf-8")
    with pytest.raises(StaleVectors):
        load_index(content_dir, fake_embed)
