import pytest

from credassist.guides import load_sections

GUIDE = """# Demo

## First
Pay on time.

- Keep **balances** low.

Sources: cibil

## Second

### Inner
Inner words.
"""

CONFIG = """[sources.cibil]
name = "CIBIL"
url = "https://www.cibil.com/faq"
checked = 2026-12-31

[[guides]]
id = "demo"
file = "demo.md"
title = "Demo guide"
kind = "credit"
"""


def write(folder, guide):
    (folder / "guides.toml").write_text(CONFIG, encoding="utf-8")
    (folder / "demo.md").write_text(guide, encoding="utf-8")
    return folder


def test_splits_on_both_heading_levels(tmp_path):
    sections = load_sections(write(tmp_path, GUIDE))
    assert [s.id for s in sections] == ["demo#first", "demo#second-inner"]
    assert sections[1].heading == "Second: Inner"


def test_text_is_plain_and_sources_are_attached(tmp_path):
    first = load_sections(write(tmp_path, GUIDE))[0]
    assert first.text == "Pay on time.\n- Keep balances low."
    assert first.sources[0].name == "CIBIL"


def test_unknown_source_key_is_an_error(tmp_path):
    folder = write(tmp_path, "## First\nWords.\nSources: no-such-source\n")
    with pytest.raises(ValueError, match="no-such-source"):
        load_sections(folder)
