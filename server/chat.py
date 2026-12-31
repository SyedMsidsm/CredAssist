"""What happens when a member or a staff person does something in a chat."""
from credassist.ai import AiUnavailable
from credassist.clean import clean_message, mask_private, tidy
from credassist.engine import SAFETY, URGENT, Reply, Turn

from . import limits
from .db import Db

LIMIT_REACHED = ("Today's limit for AI answers is reached, so I've passed this to a person. "
                 "They'll reply here.\n\n" + SAFETY)


class TooMany(RuntimeError):
    pass


class ChatService:
    def __init__(self, db: Db, engine, changed) -> None:
        """`changed(space_id, member_id)` tells open pages to reload."""
        self.db, self.engine, self.changed = db, engine, changed

    def view(self, member: dict) -> dict:
        chat_id = self.db.chat_for(member)
        case = self.db.open_case(chat_id)
        return {"messages": self.db.messages(chat_id), "with_staff": case is not None}

    def member_message(self, member: dict, text: str, address: str) -> None:
        raw = tidy(text)  # the engine masks it again before the AI sees it
        stored = clean_message(text)  # masked before it is saved
        chat_id = self.db.chat_for(member)
        self._count(chat_id)
        history = self._history(chat_id)
        self.db.add_message(chat_id, "member", stored)
        self._tell(member["space_id"], member["id"])

        case = self.db.open_case(chat_id)
        if case:  # staff have it: the AI only watches for an emergency
            if (case["reason"] != "urgent" and limits.may_ask(self.db, member, address)
                    and self.engine.is_urgent(history, raw)):
                self._make_urgent(member, case, stored)
            return

        if not limits.may_ask(self.db, member, address):
            self.db.add_message(chat_id, "assistant", LIMIT_REACHED)
            self.db.new_case(member["space_id"], chat_id, "limit_reached", stored)
        else:
            reply = self.engine.reply(history, raw)
            case = self.db.open_case(chat_id)
            if case:  # a person was asked for while the AI was thinking
                if reply.staff_reason == "urgent":
                    self._make_urgent(member, case, stored)
                return
            self.db.add_message(chat_id, "assistant", reply.text, reply.next_step, _quotes(reply))
            if reply.staff_reason:
                self.db.new_case(member["space_id"], chat_id, reply.staff_reason,
                                 self._summary(chat_id, reply.staff_reason))
        self._tell(member["space_id"], member["id"])

    def _make_urgent(self, member: dict, case: dict, stored: str) -> None:
        self.db.make_urgent(case["id"], stored)
        self.db.add_message(case["chat_id"], "assistant", URGENT)
        self._tell(member["space_id"], member["id"])

    def _count(self, chat_id: int) -> None:
        if not limits.may_send(self.db, chat_id):
            raise TooMany("Too many messages in this chat today. Try again tomorrow.")

    def ask_for_person(self, member: dict) -> None:
        chat_id = self.db.chat_for(member)
        if self.db.open_case(chat_id):
            return
        said = [m["text"] for m in self.db.messages(chat_id) if m["role"] == "member"]
        self.db.new_case(member["space_id"], chat_id, "asked_for_person",
                         said[-1] if said else "Asked to talk to a person.")
        self.db.add_message(chat_id, "assistant", "I've passed this to a person. They'll reply here.")
        self._tell(member["space_id"], member["id"])

    def staff_reply(self, staff: dict, case: dict, text: str) -> None:
        stored = clean_message(text)
        self._count(case["chat_id"])
        self.db.add_message(case["chat_id"], "staff", stored)
        self.db.set_case_state(staff["space_id"], case["id"], "with_staff")
        self._tell(staff["space_id"], self.db.chat_member(case["chat_id"]))

    def close_case(self, staff: dict, case: dict) -> None:
        self.db.set_case_state(staff["space_id"], case["id"], "closed")
        self._tell(staff["space_id"], self.db.chat_member(case["chat_id"]))

    def _history(self, chat_id: int) -> list[Turn]:
        return [Turn(m["role"], m["text"]) for m in self.db.messages(chat_id)[-6:]]

    def _summary(self, chat_id: int, reason: str) -> str:
        """A short AI summary for staff, or the member's last message if the AI can't."""
        history = self._history(chat_id)
        last = next((t.text for t in reversed(history) if t.role == "member"), "")
        if reason == "ai_unavailable":
            return last
        try:
            return mask_private(self.engine.summary(history).strip()) or last
        except AiUnavailable:
            return last

    def _tell(self, space_id: int, member_id: int) -> None:
        self.changed(space_id, member_id)


def _quotes(reply: Reply) -> list[dict]:
    """Stored with the answer, so old chats stay correct when guides change."""
    return [{
        "text": q.text,
        "guide": q.section.guide_title,
        "heading": q.section.heading,
        "section": q.section.text,
        "sources": [{"name": s.name, "url": s.url, "checked": s.checked.isoformat()} for s in q.section.sources],
    } for q in reply.quotes]
