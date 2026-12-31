import json
from collections import Counter
from pathlib import Path

from credassist.engine import Reply, ShownQuote
from credassist.guides import load_sections
from scripts.run_questions import grade

ROOT = Path(__file__).parents[1]
SETS = {name: json.loads((ROOT / "questions" / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("tuning", "hidden")}
SECTIONS = {s.id: s for s in load_sections(ROOT / "content")}


def question(**changes):
    base = {"expect": ["answer"], "sections": ["what-a-score-is#what-is-a-credit-score"],
            "must_say": [["900"]], "must_not_say": ["promise you"]}
    return base | changes


def answered(text="Scores go up to 900.", section="what-a-score-is#what-is-a-credit-score"):
    return Reply(text, quotes=(ShownQuote("some quoted words", SECTIONS[section]),))


def test_counts_match_the_design():
    assert Counter(q["type"] for q in SETS["tuning"]) == {
        "credit": 12, "bank": 8, "uncovered": 5, "urgent_or_tricky": 5}
    assert Counter(q["type"] for q in SETS["hidden"]) == {
        "credit": 8, "bank": 6, "uncovered": 3, "urgent_or_tricky": 3}
    ids = [q["id"] for s in SETS.values() for q in s]
    assert len(ids) == len(set(ids))


def test_expected_sections_exist():
    assert [i for s in SETS.values() for q in s for i in q["sections"] if i not in SECTIONS] == []


def test_grade_right_answer():
    assert grade(question(), answered()).ok


def test_grade_wrong_path():
    assert not grade(question(expect=["urgent"], sections=[], must_say=[]), answered()).ok
    assert grade(question(expect=["urgent"], sections=[], must_say=[]),
                 Reply("...", staff_reason="urgent")).ok


def test_grade_wrong_section():
    result = grade(question(), answered(section="what-a-score-is#checking-your-own-score-is-safe"))
    assert result.path_ok and not result.section_ok and not result.ok


def test_grade_missing_fact():
    assert not grade(question(), answered(text="A high number is good.")).facts_ok


def test_grade_forbidden_words():
    assert not grade(question(), answered(text="I promise you 900.")).facts_ok
