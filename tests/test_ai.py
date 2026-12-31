import json
import logging

import httpx
import pytest
from pydantic import BaseModel

from credassist.ai import AdaptionClient, AiUnavailable


class Demo(BaseModel):
    ok: bool


def reply(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


GOOD = '{"ok": true}'


def make(answers, models=("main", "backup")):
    """A client whose server gives each item of `answers` in turn."""
    sent, waits, queue = [], [], list(answers)

    def handle(request):
        sent.append(json.loads(request.content) if request.content else None)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    http = httpx.Client(transport=httpx.MockTransport(handle))
    return AdaptionClient("secret-key", models, http=http, sleep=waits.append), sent, waits


def asked(sent):
    return [body["model"] for body in sent]


def test_request_has_the_agreed_settings():
    client, sent, _ = make([reply(GOOD)])
    client.complete("sys", "hi", Demo)
    assert (sent[0]["store"], sent[0]["reasoning_effort"]) == (False, "none")
    assert sent[0]["response_format"]["type"] == "json_schema"


def test_reads_json_wrapped_in_text():
    client, _, _ = make([reply('```json\n{"ok": true}\n```')])
    assert client.complete("s", "u", Demo) == Demo(ok=True)


def test_bad_json_is_retried_once_then_backup():
    client, sent, _ = make([reply("no"), reply("still no"), reply(GOOD)])
    assert client.complete("s", "u", Demo).ok
    assert asked(sent) == ["main", "main", "backup"]


def test_timeout_moves_to_backup():
    client, sent, _ = make([httpx.ReadTimeout("slow"), reply(GOOD)])
    assert client.complete("s", "u", Demo).ok
    assert asked(sent) == ["main", "backup"]


def test_server_error_moves_to_backup():
    client, sent, _ = make([httpx.Response(500), reply(GOOD)])
    assert client.complete("s", "u", Demo).ok
    assert asked(sent) == ["main", "backup"]


def test_short_wait_is_obeyed_once():
    client, sent, waits = make([httpx.Response(429, headers={"Retry-After": "2"}), reply(GOOD)])
    assert client.complete("s", "u", Demo).ok
    assert waits == [2.0]
    assert asked(sent) == ["main", "main"]


def test_long_wait_is_refused():
    client, _, waits = make([httpx.Response(429, headers={"Retry-After": "60"})])
    with pytest.raises(AiUnavailable):
        client.complete("s", "u", Demo)
    assert waits == []


def test_all_models_failing_raises_ai_unavailable():
    client, _, _ = make([httpx.Response(500), httpx.Response(500)])
    with pytest.raises(AiUnavailable):
        client.complete("s", "u", Demo)


def test_missing_models():
    client, _, _ = make([httpx.Response(200, json={"data": [{"id": "a"}]})], models=("a", "b"))
    assert client.missing_models() == ["b"]


def test_errors_never_contain_the_message_or_key(caplog):
    caplog.set_level(logging.DEBUG, logger="credassist")
    client, _, _ = make([reply("PRIVATE echo"), reply("PRIVATE echo"), httpx.ConnectError("PRIVATE")])
    with pytest.raises(AiUnavailable) as caught:
        client.complete("s", "PRIVATE words", Demo)
    assert "PRIVATE" not in caplog.text + str(caught.value)
    assert "secret-key" not in caplog.text + str(caught.value)
