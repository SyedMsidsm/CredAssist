"""Talks to Adaption Labs. Logs model names and status codes only, never message text or the key."""
import logging
import time
from collections.abc import Callable
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

BASE_URL = "https://api.prod.adaptionlabs.ai/api/v1"
CALL_LIMIT = 12.0  # seconds for one call
TOTAL_LIMIT = 30.0  # seconds for every try together
MAX_WAIT = 5.0  # the longest "too many requests" wait we accept

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class AiUnavailable(RuntimeError):
    pass


class AdaptionClient:
    def __init__(self, api_key: str, models: tuple[str, ...], *, http: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.models = models
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._http = http or httpx.Client()
        self._sleep = sleep
        self.used = [0, 0]  # tokens in and out, for the cost of a test run

    def complete(self, system: str, user: str, schema: type[T]) -> T:
        """Main model first, one retry for a badly shaped reply, then the backup."""
        deadline = time.monotonic() + TOTAL_LIMIT
        waited = False
        for model in self.models:
            bad_replies = 0
            while bad_replies < 2:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise AiUnavailable("Out of time")
                try:
                    response = self._http.post(
                        f"{BASE_URL}/chat/completions", headers=self._headers,
                        json=self._body(model, system, user, schema), timeout=min(CALL_LIMIT, left),
                    )
                except httpx.HTTPError as error:
                    log.warning("%s failed: %s", model, type(error).__name__)
                    break
                if response.status_code == 429:  # the limit is for the whole account, so no backup
                    wait = _seconds(response.headers.get("Retry-After"))
                    if waited or wait is None or wait > MAX_WAIT:
                        log.warning("%s: too many requests", model)
                        raise AiUnavailable("Too many requests")
                    self._sleep(wait)
                    waited = True
                    continue
                if response.status_code != 200:
                    log.warning("%s failed: status %s", model, response.status_code)
                    break
                try:
                    data = response.json()
                    usage = data.get("usage") or {}
                    self.used[0] += usage.get("prompt_tokens", 0)
                    self.used[1] += usage.get("completion_tokens", 0)
                    text = data["choices"][0]["message"]["content"]
                    # some models wrap the JSON in a code fence or a sentence
                    return schema.model_validate_json(text[text.find("{"):text.rfind("}") + 1])
                except (ValueError, KeyError, IndexError, TypeError, AttributeError, ValidationError):
                    log.warning("%s gave a reply of the wrong shape", model)
                    bad_replies += 1
        raise AiUnavailable("No model answered")

    def missing_models(self) -> list[str]:
        try:
            response = self._http.get(f"{BASE_URL}/models", headers=self._headers, timeout=CALL_LIMIT)
            response.raise_for_status()
            offered = {item["id"] for item in response.json()["data"]}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise AiUnavailable(f"Could not read the model list: {type(error).__name__}") from None
        return [model for model in self.models if model not in offered]

    @staticmethod
    def _body(model: str, system: str, user: str, schema: type[BaseModel]) -> dict:
        return {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "max_tokens": 1500,
            "reasoning_effort": "none",
            "store": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
            },
        }


def _seconds(value: str | None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
