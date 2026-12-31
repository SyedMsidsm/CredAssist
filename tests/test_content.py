from pathlib import Path
from urllib.parse import urlparse

from credassist.guides import load_sections
from credassist.search import load_index

SECTIONS = load_sections(Path(__file__).parents[1] / "content")
CREDIT = [s for s in SECTIONS if s.kind == "credit"]
OFFICIAL = (
    "rbi.org.in", "cibil.com", "experian.in", "equifax.co.in", "crifhighmark.com",
    "cybercrime.gov.in", "mha.gov.in",
)


def test_sections_fit_the_search_model():
    assert [s.id for s in SECTIONS if len(s.text.split()) > 180] == []


def test_ids_are_unique():
    assert len({s.id for s in SECTIONS}) == len(SECTIONS)


def test_old_policy_problems_are_gone():
    everything = "\n".join(s.text for s in SECTIONS if s.kind == "bank")
    assert "creditunion.com" not in everything
    assert "After 90 days overdue" not in everything
    assert "Banking Ombudsman Scheme" not in everything
    assert "|" not in everything


def test_all_six_guides_exist():
    assert len({s.id.split("#")[0] for s in CREDIT}) == 6


def test_every_credit_section_has_an_official_source():
    for s in CREDIT:
        assert s.sources, s.id
        for source in s.sources:
            host = urlparse(source.url).hostname
            assert any(host == d or host.endswith("." + d) for d in OFFICIAL), s.id


def test_guides_make_no_promises():
    text = " ".join(s.text.lower() for s in CREDIT)
    for phrase in ("guaranteed", "will be approved", "instantly raise"):
        assert phrase not in text


def test_saved_vectors_match_the_guides():
    load_index(Path(__file__).parents[1] / "content", embed=None)  # raises if a guide changed
