"""Spending and abuse limits (design section 8)."""
import hashlib
from datetime import datetime, timezone

from .db import Db

DEMO_QUESTIONS_A_DAY = 30
SITE_QUESTIONS_A_DAY = 300
ADDRESS_QUESTIONS_A_DAY = 60  # demo visitors, so one person can't use up the site's day
MESSAGES_A_DAY = 100  # per chat, member and staff together
DEMOS_AN_HOUR = 10  # from one visitor address
SITE_DEMOS_AN_HOUR = 200
LOGINS_AN_HOUR = 10


def _now(pattern: str) -> str:
    return datetime.now(timezone.utc).strftime(pattern)


def _who(address: str) -> str:
    return hashlib.sha256(address.encode("utf-8")).hexdigest()[:16]  # addresses are not stored


def may_send(db: Db, chat_id: int) -> bool:
    return db.count(f"chat:{chat_id}", _now("%Y-%m-%d"), MESSAGES_A_DAY)


def may_ask(db: Db, user: dict, address: str) -> bool:
    day = _now("%Y-%m-%d")
    if user["is_demo"] and not (db.count(f"space:{user['space_id']}", day, DEMO_QUESTIONS_A_DAY)
                                and db.count(f"ask:{_who(address)}", day, ADDRESS_QUESTIONS_A_DAY)):
        return False
    return db.count("site", day, SITE_QUESTIONS_A_DAY)


def may_start_demo(db: Db, address: str) -> bool:
    hour = _now("%Y-%m-%d %H")
    return (db.count(f"demo:{_who(address)}", hour, DEMOS_AN_HOUR)
            and db.count("demos", hour, SITE_DEMOS_AN_HOUR))


def may_sign_in(db: Db, address: str, email: str) -> bool:
    """Counted per email too: behind a proxy the address can be faked."""
    hour = _now("%Y-%m-%d %H")
    return (db.count(f"login:{_who(address)}", hour, LOGINS_AN_HOUR)
            and db.count(f"login-to:{_who(email)}", hour, LOGINS_AN_HOUR))
