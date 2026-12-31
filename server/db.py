"""Every SQL query. Anything a signed-in person reads is limited to their space."""
from pathlib import Path

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")
OPEN = "state <> 'closed'"


class Db:
    def __init__(self, url: str) -> None:
        # check_connection: a free database sleeps and drops idle connections
        self.pool = ConnectionPool(url, min_size=1, max_size=5, open=True,
                                   check=ConnectionPool.check_connection,
                                   kwargs={"row_factory": dict_row, "autocommit": True})
        self.run(SCHEMA.read_text(encoding="utf-8"))

    def close(self) -> None:
        self.pool.close()

    def run(self, sql: str, args: tuple = ()) -> None:
        with self.pool.connection() as conn:
            conn.execute(sql, args or None)

    def one(self, sql: str, args: tuple = ()) -> dict | None:
        with self.pool.connection() as conn:
            return conn.execute(sql, args).fetchone()

    def all(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.pool.connection() as conn:
            return conn.execute(sql, args).fetchall()

    # people and sessions

    def new_space(self, is_demo: bool) -> int:
        return self.one("INSERT INTO spaces (is_demo) VALUES (%s) RETURNING id", (is_demo,))["id"]

    def new_user(self, space_id: int, role: str, name: str, email: str | None = None,
                 password_hash: str | None = None) -> int:
        return self.one(
            "INSERT INTO users (space_id, role, name, email, password_hash) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (space_id, role, name, email, password_hash))["id"]

    def user_by_email(self, email: str) -> dict | None:
        return self.one("SELECT * FROM users WHERE email = %s", (email,))

    def new_session(self, token_hash: str, user_id: int, hours: int) -> None:
        self.run("INSERT INTO sessions VALUES (%s, %s, now() + make_interval(hours => %s))",
                 (token_hash, user_id, hours))

    def session_user(self, token_hash: str) -> dict | None:
        return self.one(
            "SELECT u.id, u.space_id, u.role, u.name, s.is_demo FROM sessions x "
            "JOIN users u ON u.id = x.user_id JOIN spaces s ON s.id = u.space_id "
            "WHERE x.token_hash = %s AND x.expires_at > now()", (token_hash,))

    def end_session(self, token_hash: str) -> None:
        self.run("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))

    def delete_old_demos(self) -> None:
        self.run("DELETE FROM spaces WHERE is_demo AND created_at < now() - interval '24 hours'")
        self.run("DELETE FROM sessions WHERE expires_at < now()")
        self.run("DELETE FROM usage WHERE period < to_char(now() - interval '2 days', 'YYYY-MM-DD')")

    # chats and messages

    def chat_for(self, member: dict) -> int:
        """A member has one chat."""
        self.run("INSERT INTO chats (space_id, member_id) VALUES (%s, %s) ON CONFLICT (member_id) DO NOTHING",
                 (member["space_id"], member["id"]))
        return self.one("SELECT id FROM chats WHERE member_id = %s", (member["id"],))["id"]

    def add_message(self, chat_id: int, role: str, text: str, next_step: str = "", quotes: list = []) -> None:
        self.run("INSERT INTO messages (chat_id, role, text, next_step, quotes) VALUES (%s, %s, %s, %s, %s)",
                 (chat_id, role, text, next_step, Jsonb(quotes)))

    def messages(self, chat_id: int) -> list[dict]:
        return self.all("SELECT id, role, text, next_step, quotes, created_at FROM messages "
                        "WHERE chat_id = %s ORDER BY id", (chat_id,))

    def chat_member(self, chat_id: int) -> int:
        return self.one("SELECT member_id FROM chats WHERE id = %s", (chat_id,))["member_id"]

    # cases

    def open_case(self, chat_id: int) -> dict | None:
        return self.one(f"SELECT * FROM cases WHERE chat_id = %s AND {OPEN}", (chat_id,))

    def new_case(self, space_id: int, chat_id: int, reason: str, summary: str,
                 state: str = "waiting", is_sample: bool = False) -> None:
        self.run("INSERT INTO cases (space_id, chat_id, reason, summary, state, is_sample) "
                 "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                 (space_id, chat_id, reason, summary, state, is_sample))

    def cases(self, space_id: int) -> list[dict]:
        """Urgent first, then the longest waiting. Closed ones last."""
        return self.all(
            "SELECT c.id, c.reason, c.summary, c.state, c.is_sample, c.created_at, u.name AS member "
            "FROM cases c JOIN chats h ON h.id = c.chat_id JOIN users u ON u.id = h.member_id "
            "WHERE c.space_id = %s ORDER BY (c.state = 'closed'), (c.reason <> 'urgent'), c.created_at",
            (space_id,))

    def case(self, space_id: int, case_id: int) -> dict | None:
        return self.one(
            "SELECT c.*, u.name AS member FROM cases c JOIN chats h ON h.id = c.chat_id "
            "JOIN users u ON u.id = h.member_id WHERE c.space_id = %s AND c.id = %s", (space_id, case_id))

    def make_urgent(self, case_id: int, summary: str) -> None:
        self.run("UPDATE cases SET reason = 'urgent', summary = %s WHERE id = %s", (summary, case_id))

    def set_case_state(self, space_id: int, case_id: int, state: str) -> None:
        self.run("UPDATE cases SET state = %s WHERE space_id = %s AND id = %s", (state, space_id, case_id))

    # limits

    def count(self, key: str, period: str, limit: int) -> bool:
        """Adds one and says yes, unless the limit is already reached."""
        return self.one(
            "INSERT INTO usage VALUES (%s, %s, 1) ON CONFLICT (key, period) "
            "DO UPDATE SET count = usage.count + 1 WHERE usage.count < %s RETURNING count",
            (key, period, limit)) is not None
