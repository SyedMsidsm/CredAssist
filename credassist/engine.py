"""The whole path of one message: clean, sort, search, answer, then check the quotes in code."""
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from . import prompts
from .ai import AiUnavailable
from .clean import MessageTooLong, clean_message, mask_private
from .guides import Section
from .search import SearchIndex

HISTORY = 6  # messages sent to the AI

ASK_SOMETHING = "Type a question and I'll help. For example: \"Why did my credit score drop?\""
SAFETY = ("If money is missing or your card is lost, block your card now in the app: Cards > Block Card. "
          "In a real emergency, call your own bank, then the cybercrime helpline on 1930.")
WHAT_I_DO = "I can help with your credit score, loans, cards, deposits, address changes and complaints. What would you like to know?"
TO_STAFF = "I'm not sure about this one, so I've passed it to a person. They'll reply here."
ASKED_FOR_PERSON = "I've passed this to a person. They'll reply here."
AI_DOWN = ("The AI isn't available right now, so I've passed this to a person. They'll reply here.\n\n"
           + SAFETY)
URGENT = (
    "I've passed this to a person as urgent. They'll reply here.\n\n"
    "While you wait:\n"
    "- If money is missing or your card is lost, block your card now in the app: Cards > Block Card.\n"
    "- Never share your PIN, password or OTP with anyone, including us.\n\n"
    "This is a demo. If this is really happening to you, call your own bank now, "
    "then the cybercrime helpline on 1930."
)


class Sorted(BaseModel):
    label: Literal["question", "urgent", "wants_person", "other"]
    question: str


class Quote(BaseModel):
    section: int  # 1 to 5, as shown to the AI
    text: str


class Answer(BaseModel):
    can_answer: bool
    answer: str
    next_step: str
    quotes: list[Quote]


class Summary(BaseModel):
    summary: str


StaffReason = Literal["urgent", "asked_for_person", "not_covered", "ai_unavailable"]


@dataclass(frozen=True)
class Turn:
    role: Literal["member", "assistant", "staff"]
    text: str


@dataclass(frozen=True)
class ShownQuote:
    text: str
    section: Section


@dataclass(frozen=True)
class Reply:
    text: str
    next_step: str = ""
    quotes: tuple[ShownQuote, ...] = ()
    staff_reason: StaffReason | None = None


def _plain(text: str) -> str:
    """Same words, without list dashes, curly quotes or extra spaces."""
    text = re.sub(r"(?m)^\s*-\s+", "", text)
    text = text.translate(str.maketrans("\u2018\u2019\u201c\u201d", "''\"\""))
    return " ".join(text.split())


def _runs(section_text: str) -> set[str]:
    """Every run of whole sentences and lines, so a quote can't drop a "not" or a "no"."""
    parts = []
    for line in section_text.splitlines():
        line = re.sub(r"^\s*\d+\.\s+", "", line)
        parts += [p for p in re.split(r"(?<=[.!?])\s+", _plain(line)) if p]
    return {" ".join(parts[i:j]).rstrip(".")
            for i in range(len(parts)) for j in range(i + 1, len(parts) + 1)}


def quote_is_real(quote: str, section_text: str) -> bool:
    words = _plain(quote).rstrip(".")
    return len(words.split()) >= 3 and words in _runs(section_text)


class Engine:
    def __init__(self, ai, index: SearchIndex, cutoff: float) -> None:
        self.ai, self.index, self.cutoff = ai, index, cutoff

    def reply(self, history: list[Turn], message: str) -> Reply:
        if not message.strip():
            return Reply(ASK_SOMETHING)
        try:
            message = clean_message(message)
        except MessageTooLong as error:
            return Reply(str(error))
        try:
            return self._reply(history, message)
        except AiUnavailable:
            return Reply(AI_DOWN, staff_reason="ai_unavailable")

    def is_urgent(self, history: list[Turn], message: str) -> bool:
        """For a chat staff already have: only the sort step, to catch an emergency."""
        try:
            return self._sort(history, mask_private(message)).label == "urgent"
        except AiUnavailable:
            return False

    def _sort(self, history: list[Turn], message: str) -> Sorted:
        chat = "".join(f"{turn.role}: {mask_private(turn.text)}\n" for turn in history[-HISTORY:])
        return self.ai.complete(prompts.SORT, f"Earlier chat:\n{chat}\nLatest message:\n{message}", Sorted)

    def summary(self, history: list[Turn]) -> str:
        """A short note for the staff screen. Raises AiUnavailable."""
        chat = "".join(f"{turn.role}: {mask_private(turn.text)}\n" for turn in history[-HISTORY:])
        return mask_private(self.ai.complete(prompts.SUMMARY, chat, Summary).summary.strip())

    def _reply(self, history: list[Turn], message: str) -> Reply:
        sorted_ = self._sort(history, message)
        if sorted_.label == "urgent":
            return Reply(URGENT, staff_reason="urgent")
        if sorted_.label == "wants_person":
            return Reply(ASKED_FOR_PERSON, staff_reason="asked_for_person")
        if sorted_.label == "other":
            return Reply(WHAT_I_DO)

        question = mask_private(sorted_.question.strip() or message)
        matches = self.index.find(question)
        if not matches or matches[0].score < self.cutoff:
            return Reply(TO_STAFF, staff_reason="not_covered")
        return self._answer(question, [match.section for match in matches])

    def _answer(self, question: str, sections: list[Section]) -> Reply:
        numbered = "\n\n".join(
            f"[{n}] {s.guide_title}: {s.heading}\n{s.text}" for n, s in enumerate(sections, 1))
        user = f"Sections:\n{numbered}\n\nQuestion:\n{question}"
        for system in (prompts.ANSWER, prompts.ANSWER + prompts.RETRY):
            answer = self.ai.complete(system, user, Answer)
            if not answer.can_answer:
                break
            if answer.answer.strip() and answer.quotes and all(
                    1 <= q.section <= len(sections) and quote_is_real(q.text, sections[q.section - 1].text)
                    for q in answer.quotes):
                return Reply(
                    answer.answer.strip(), answer.next_step.strip(),
                    tuple(ShownQuote(_plain(q.text), sections[q.section - 1]) for q in answer.quotes),
                )
        return Reply(TO_STAFF, staff_reason="not_covered")
