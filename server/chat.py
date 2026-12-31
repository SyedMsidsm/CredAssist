"""What happens when a member or a staff person does something in a chat."""
from credassist.ai import AiUnavailable
from credassist.clean import clean_message, mask_private
from credassist.engine import Reply, Turn

from . import limits
from .db import Db

LIMIT_REACHED = ("Today's limit for AI answers is reached, so I've passed this to a person. "
                 "They'll reply here.")


class ChatService:
    def __init__(self, db: Db, engine, changed) -> None:
        """`changed(space_id, member_id)` tells open pages to reload."""
        self.db, self.engine, self.changed = db, engine, changed

    def view(self, member: dict) -> dict:
        chat_id = self.db.chat_for(member)
        case = self.db.open_case(chat_id)
        return {"messages": self.db.messages(chat_id), "with_staff": case is not None}

    def member_message(self, member: dict, text: str) -> None:
        text = clean_message(text)  # masked before it is saved or sent anywhere
        chat_id = self.db.chat_for(member)
        history = self._history(chat_id)
        self.db.add_message(chat_id, "member", text)
        self._tell(member["space_id"], member["id"])
        if self.db.open_case(chat_id):
            return  # the AI stays quiet while staff have it
        if not limits.may_ask(self.db, member):
            self.db.add_message(chat_id, "assistant", LIMIT_REACHED)
            self.db.new_case(member["space_id"], chat_id, "limit_reached", text)
        else:
            reply = self.engine.reply(history, text)
            self.db.add_message(chat_id, "assistant", reply.text, reply.next_step, _quotes(reply))
            if reply.staff_reason:
                self.db.new_case(member["space_id"], chat_id, reply.staff_reason,
                                 self._summary(chat_id, reply.staff_reason))
        self._tell(member["space_id"], member["id"])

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
        self.db.add_message(case["chat_id"], "staff", clean_message(text))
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
