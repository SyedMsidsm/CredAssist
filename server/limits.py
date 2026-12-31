"""Spending and abuse limits (design section 8)."""
import hashlib
from datetime import datetime, timezone

from .db import Db

DEMO_QUESTIONS_A_DAY = 30
SITE_QUESTIONS_A_DAY = 300
DEMOS_AN_HOUR = 10
LOGINS_AN_HOUR = 10


def _now(pattern: str) -> str:
    return datetime.now(timezone.utc).strftime(pattern)


def _who(address: str) -> str:
    return hashlib.sha256(address.encode("utf-8")).hexdigest()[:16]  # addresses are not stored


def may_ask(db: Db, user: dict) -> bool:
    day = _now("%Y-%m-%d")
    if user["is_demo"] and not db.count(f"space:{user['space_id']}", day, DEMO_QUESTIONS_A_DAY):
        return False
    return db.count("site", day, SITE_QUESTIONS_A_DAY)


def may_start_demo(db: Db, address: str) -> bool:
    return db.count(f"demo:{_who(address)}", _now("%Y-%m-%d %H"), DEMOS_AN_HOUR)


def may_sign_in(db: Db, address: str) -> bool:
    return db.count(f"login:{_who(address)}", _now("%Y-%m-%d %H"), LOGINS_AN_HOUR)
