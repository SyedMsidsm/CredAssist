from datetime import date

import pytest

from credassist.ai import AiUnavailable
from credassist.engine import (
    AI_DOWN, ASK_SOMETHING, ASKED_FOR_PERSON, TO_STAFF, URGENT, WHAT_I_DO,
    Answer, Engine, Quote, Sorted, Turn, quote_is_real,
)
from credassist.guides import Section, Source
from credassist.search import Match

SECTION = "- Credit score: 650 or above\n- You don't need a guarantor."


@pytest.mark.parametrize("quote, real", [
    ("Credit score: 650 or above", True),
    ("Credit  score: 650\nor above", True),        # spacing
    ("You don\u2019t need a guarantor.", True),    # curly apostrophe
    ("Credit score: 700 or above", False),
    ("Credit score", False),                       # under three words
    ("", False),
])
def test_quote_is_real(quote, real):
    assert quote_is_real(quote, SECTION) is real


def section(number, text):
    source = Source("CIBIL", "https://www.cibil.com", date(2026, 12, 31))
    return Section(f"demo#{number}", "Demo", str(number), "credit", text, (source,))


class FakeIndex:
    def __init__(self, score=0.9):
        self.score, self.asked = score, []
        self.sections = [section(1, SECTION), section(2, "Pay every bill on time.")]

    def find(self, question, limit=5):
        self.asked.append(question)
        return [Match(s, self.score) for s in self.sections]


class FakeAi:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def complete(self, system, user, schema):
        self.seen.append(system + "\n" + user)
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, schema)
        return item


def sorted_as(label, question="what score do I need?"):
    return Sorted(label=label, question=question)


def answer(quote="Credit score: 650 or above", number=1, can=True):
    return Answer(can_answer=can, answer="You need 650.", next_step="Check your score.",
                  quotes=[Quote(section=number, text=quote)] if quote else [])


def run(*replies, message="what score do I need?", history=(), score=0.9):
    ai = FakeAi(*replies)
    reply = Engine(ai, FakeIndex(score), cutoff=0.3).reply(list(history), message)
    return reply, ai


def test_good_answer():
    reply, _ = run(sorted_as("question"), answer())
    assert (reply.text, reply.next_step, reply.staff_reason) == ("You need 650.", "Check your score.", None)
    assert [(q.text, q.section.id) for q in reply.quotes] == [("Credit score: 650 or above", "demo#1")]


def test_blank_message():
    reply, ai = run(message="   ")
    assert (reply.text, reply.staff_reason, ai.seen) == (ASK_SOMETHING, None, [])


def test_too_long_message():
    reply, ai = run(message="a" * 1001)
    assert "1000 characters" in reply.text and reply.staff_reason is None and ai.seen == []


def test_urgent():
    reply, ai = run(sorted_as("urgent"))
    assert (reply.text, reply.staff_reason, len(ai.seen)) == (URGENT, "urgent", 1)


def test_wants_person():
    reply, _ = run(sorted_as("wants_person"))
    assert (reply.text, reply.staff_reason) == (ASKED_FOR_PERSON, "asked_for_person")


def test_other():
    reply, _ = run(sorted_as("other"))
    assert (reply.text, reply.staff_reason) == (WHAT_I_DO, None)


def test_weak_match():
    reply, ai = run(sorted_as("question"), score=0.1)
    assert (reply.text, reply.staff_reason, len(ai.seen)) == (TO_STAFF, "not_covered", 1)


@pytest.mark.parametrize("bad", [
    answer(can=False),
    answer(quote=""),
    answer(quote="Credit score: 700 or above"),
    answer(quote="Credit score: 650 or above", number=2),  # real words, wrong section
    answer(number=9),
    answer(number=0),
])
def test_bad_answers_go_to_staff_after_two_tries(bad):
    tries = [bad] if not bad.can_answer else [bad, bad]
    reply, ai = run(sorted_as("question"), *tries)
    assert (reply.text, reply.staff_reason, ai.replies) == (TO_STAFF, "not_covered", [])
    assert reply.quotes == ()


def test_bad_quote_then_good_quote():
    reply, _ = run(sorted_as("question"), answer(quote="made up words here"), answer())
    assert reply.text == "You need 650." and reply.staff_reason is None


@pytest.mark.parametrize("replies", [
    [AiUnavailable("down")],
    [sorted_as("question"), AiUnavailable("down")],
])
def test_ai_down(replies):
    reply, _ = run(*replies)
    assert (reply.text, reply.staff_reason) == (AI_DOWN, "ai_unavailable")


def test_ai_sees_masked_text_and_six_turns():
    history = [Turn("member", f"old message {n}") for n in range(8)]
    history.append(Turn("member", "my PAN is ABCDE1234F"))
    reply, ai = run(sorted_as("question", "about PAN ZZZZZ9999Z"), answer(),
                    message="card 4111 1111 1111 1111", history=history)
    everything = "\n".join(ai.seen)
    assert "ABCDE1234F" not in everything and "4111" not in everything and "ZZZZZ9999Z" not in everything
    assert "old message 3" in ai.seen[0] and "old message 2" not in ai.seen[0]


def test_summary_is_masked_and_uses_the_last_turns():
    from credassist.engine import Summary
    ai = FakeAi(Summary(summary="Member asks about card 4111 1111 1111 1111."))
    history = [Turn("member", "card 4111 1111 1111 1111 declined")]
    text = Engine(ai, FakeIndex(), cutoff=0.3).summary(history)
    assert text == "Member asks about card [number hidden]."
    assert "4111" not in ai.seen[0]


@pytest.mark.parametrize("quote, section_text, real", [
    ("lower or reduce your score", "Checking does not lower or reduce your score.", False),
    ("premature closure allowed", "- No premature closure allowed", False),
    ("be rejected just because they have no history", "They should not be rejected just because they have no history.", False),
    ("No premature closure allowed", "- No premature closure allowed", True),
    ("Pay every bill on time.", "Borrow little. Pay every bill on time. Keep card use low.", True),
    ("Borrow little. Pay every bill on time.", "Borrow little. Pay every bill on time. Keep card use low.", True),
    ("Submit the account form", "1. Submit the account form", True),
])
def test_quote_must_be_whole_sentences_or_lines(quote, section_text, real):
    assert quote_is_real(quote, section_text) is real


def test_ai_down_still_tells_the_member_what_to_do_about_stolen_money():
    reply, _ = run(AiUnavailable("down"))
    assert "block your card" in reply.text and "1930" in reply.text
