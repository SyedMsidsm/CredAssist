"""A private demo space: one member, one staff role and three sample cases."""
from . import auth
from .db import Db

HOURS = 24

# (member name, what they said, what CredAssist said, case reason, summary, state, staff reply)
SAMPLES = [
    ("Asha (sample)", "there is a loan on my report that i never took",
     "I've passed this to a person as urgent. They'll reply here.", "urgent",
     "Member says their report shows a loan they never took.", "waiting", None),
    ("Ravi (sample)", "what is your gold loan rate",
     "I'm not sure about this one, so I've passed it to a person. They'll reply here.", "not_covered",
     "Member asks for the gold loan rate. No guide covers it.", "waiting", None),
    ("Meena (sample)", "can someone check if my address change went through",
     "I've passed this to a person. They'll reply here.", "asked_for_person",
     "Member wants to know the status of an address change.", "with_staff",
     "I'm checking this for you now."),
]


def create(db: Db) -> tuple[str, str]:
    """Returns the session tokens for the member and the staff screen."""
    db.delete_old_demos()
    space = db.new_space(is_demo=True)
    member = db.new_user(space, "member", "Demo member (you)")
    staff = db.new_user(space, "staff", "Demo staff")
    for name, asked, answered, reason, summary, state, staff_said in SAMPLES:
        other = db.new_user(space, "member", name)
        chat = db.chat_for({"id": other, "space_id": space})
        db.add_message(chat, "member", asked)
        db.add_message(chat, "assistant", answered)
        if staff_said:
            db.add_message(chat, "staff", staff_said)
        db.new_case(space, chat, reason, summary, state, is_sample=True)
    return auth.start_session(db, member, HOURS), auth.start_session(db, staff, HOURS)
