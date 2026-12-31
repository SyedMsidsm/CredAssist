"""Against a real PostgreSQL. Start one with:
docker run -d --name credassist-db -e POSTGRES_PASSWORD=postgres -p 55432:5432 postgres:17-alpine
"""
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from credassist.ai import AiUnavailable
from credassist.engine import Reply, ShownQuote
from credassist.guides import load_sections
from server import auth, limits
from server.app import create_app
from server.db import Db

URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:55432/postgres")
SECTION = load_sections("content")[0]


class FakeEngine:
    def __init__(self):
        self.next, self.asked, self.summaries = None, [], "Member needs help."

    def reply(self, history, message):
        self.asked.append((list(history), message))
        return self.next or Reply("Scores run from 300 to 900.", "Check your report.",
                                  (ShownQuote("Scores run from 300 to 900.", SECTION),))

    def summary(self, history):
        if isinstance(self.summaries, Exception):
            raise self.summaries
        return self.summaries


@pytest.fixture(scope="session")
def database():
    try:
        with psycopg.connect(URL, connect_timeout=3) as conn:
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    except psycopg.OperationalError:
        if os.environ.get("REQUIRE_DB"):
            raise
        pytest.skip("no PostgreSQL for the server tests")
    db = Db(URL)
    yield db
    db.close()


@pytest.fixture
def db(database):
    database.run("TRUNCATE spaces, usage CASCADE")
    return database


@pytest.fixture
def engine():
    return FakeEngine()


@pytest.fixture
def new_client(db, engine):
    app = create_app(db, engine, secure_cookies=False)
    return lambda: TestClient(app)


@pytest.fixture
def client(new_client):
    client = new_client()
    assert client.post("/api/demo").status_code == 200
    return client


def ask(client, text="what is a good score"):
    response = client.post("/api/chat/messages", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def cases(client, mine=True):
    rows = client.get("/api/cases").json()["cases"]
    return [c for c in rows if not c["is_sample"]] if mine else rows


def test_demo_has_three_sample_cases_urgent_first(client):
    rows = cases(client, mine=False)
    assert [c["reason"] for c in rows] == ["urgent", "not_covered", "asked_for_person"]
    assert client.get("/api/chat").json() == {"messages": [], "with_staff": False}


def test_answer_is_stored_with_its_quote(client):
    view = ask(client)
    answer = view["messages"][-1]
    assert (answer["role"], answer["next_step"], view["with_staff"]) == ("assistant", "Check your report.", False)
    assert answer["quotes"][0]["section"] == SECTION.text
    assert cases(client) == []


def test_private_numbers_are_masked_before_saving(client, engine):
    view = ask(client, "my PAN is ABCDE1234F")
    assert view["messages"][0]["text"] == "my PAN is [PAN hidden]"
    assert engine.asked[0][1] == "my PAN is [PAN hidden]"


def test_case_opens_and_ai_stays_quiet_until_it_closes(client, engine):
    engine.next = Reply("Passed to a person.", staff_reason="not_covered")
    assert ask(client, "gold loan?")["with_staff"]
    (case,) = cases(client)
    assert (case["state"], case["summary"]) == ("waiting", "Member needs help.")

    engine.asked.clear()
    ask(client, "hello?")
    assert engine.asked == []

    client.post(f"/api/cases/{case['id']}/messages", json={"text": "Hi, I can help."})
    assert cases(client)[0]["state"] == "with_staff"
    assert client.get("/api/chat").json()["messages"][-1]["role"] == "staff"

    client.post(f"/api/cases/{case['id']}/close")
    engine.next = None
    assert not ask(client)["with_staff"]
    assert client.post(f"/api/cases/{case['id']}/messages", json={"text": "late"}).status_code == 409


@pytest.mark.parametrize("reason, summaries", [
    ("ai_unavailable", "unused"), ("urgent", AiUnavailable("down")),
])
def test_summary_falls_back_to_the_last_message(client, engine, reason, summaries):
    engine.next, engine.summaries = Reply("Passed.", staff_reason=reason), summaries
    ask(client, "money is gone")
    assert cases(client)[0]["summary"] == "money is gone"


def test_talk_to_a_person(client):
    assert client.post("/api/chat/person").json()["with_staff"]
    client.post("/api/chat/person")
    assert len(cases(client)) == 1


def test_one_space_cannot_see_another(new_client, client, engine):
    engine.next = Reply("Passed.", staff_reason="urgent")
    ask(client, "secret trouble")
    mine = cases(client)[0]["id"]

    other = new_client()
    other.post("/api/demo")
    assert cases(other) == []
    assert other.get("/api/chat").json()["messages"] == []
    assert other.get(f"/api/cases/{mine}").status_code == 404
    assert other.post(f"/api/cases/{mine}/messages", json={"text": "x"}).status_code == 404
    assert other.post(f"/api/cases/{mine}/close").status_code == 404


def test_a_member_sees_only_their_own_chat(db, new_client):
    space = db.new_space(is_demo=False)
    for email in ("a@x.example", "b@x.example"):
        db.new_user(space, "member", email, email, auth.hash_password("long password"))
    first, second = new_client(), new_client()
    for person, email in ((first, "a@x.example"), (second, "b@x.example")):
        assert person.post("/api/login", json={"email": email, "password": "long password"}).status_code == 200
    ask(first, "only mine")
    assert second.get("/api/chat").json()["messages"] == []
    assert first.get("/api/cases").status_code == 401  # a member is not staff


def test_login(db, new_client):
    space = db.new_space(is_demo=False)
    stored = auth.hash_password("long password")
    db.new_user(space, "staff", "S", "s@x.example", stored)
    assert "long password" not in stored
    client = new_client()
    assert client.post("/api/login", json={"email": "s@x.example", "password": "nope"}).status_code == 401
    assert client.post("/api/login", json={"email": "no@x.example", "password": "nope"}).status_code == 401
    assert client.get("/api/cases").status_code == 401
    assert client.post("/api/login", json={"email": "S@X.example", "password": "long password"}).status_code == 200
    assert client.get("/api/cases").status_code == 200
    client.post("/api/logout/staff")
    assert client.get("/api/cases").status_code == 401


def test_expired_session(db, new_client, client):
    db.run("UPDATE sessions SET expires_at = now() - interval '1 minute'")
    assert client.get("/api/chat").status_code == 401


def test_bad_input_and_wrong_origin(client):
    assert client.post("/api/chat/messages", json={"text": "  "}).status_code == 422
    assert client.post("/api/chat/messages", json={"text": "a" * 1001}).status_code == 422
    assert client.post("/api/chat/person", headers={"Origin": "https://evil.example"}).status_code == 403


def test_question_limit_passes_to_staff(client, engine, monkeypatch):
    monkeypatch.setattr(limits, "DEMO_QUESTIONS_A_DAY", 1)
    ask(client)
    view = ask(client, "another")
    assert view["with_staff"] and "limit" in view["messages"][-1]["text"]
    assert len(engine.asked) == 1
    assert cases(client)[0]["reason"] == "limit_reached"


def test_site_limit(client, engine, monkeypatch):
    monkeypatch.setattr(limits, "SITE_QUESTIONS_A_DAY", 1)
    ask(client)
    assert ask(client, "another")["with_staff"] and len(engine.asked) == 1


def test_demo_limit(new_client, monkeypatch):
    monkeypatch.setattr(limits, "DEMOS_AN_HOUR", 2)
    codes = [new_client().post("/api/demo").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_old_demos_are_deleted(db, new_client, client):
    db.run("UPDATE spaces SET created_at = now() - interval '25 hours'")
    new_client().post("/api/demo")
    assert client.get("/api/chat").status_code == 401
    assert db.one("SELECT count(*) AS n FROM spaces")["n"] == 1


def test_live_updates_reach_only_the_right_people(new_client, client):
    other = new_client()
    other.post("/api/demo")
    with client.websocket_connect("/api/ws/staff") as mine, other.websocket_connect("/api/ws/staff") as theirs:
        client.post("/api/chat/person")
        assert mine.receive_json() == {"type": "changed"}
        other.post("/api/chat/person")
        assert theirs.receive_json() == {"type": "changed"}


def test_socket_needs_a_session(new_client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with new_client().websocket_connect("/api/ws/staff") as socket:
            socket.receive_json()


def test_every_view_address_serves_the_web_app(db, engine, tmp_path):
    (tmp_path / "index.html").write_text("<title>web app</title>", encoding="utf-8")
    web = TestClient(create_app(db, engine, secure_cookies=False, web_dir=tmp_path))
    for path in ("/", "/chat", "/staff"):
        assert "web app" in web.get(path).text, path
    assert web.get("/api/nothing").status_code == 404
