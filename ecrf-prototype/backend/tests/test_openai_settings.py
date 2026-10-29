"""Choosing the backend from the key, and coping with models that refuse
optional settings. No network: the OpenAI client is replaced by a fake."""

from types import SimpleNamespace

import httpx
import pytest
from openai import BadRequestError

from ecrf.config import default_backend
from ecrf.extract.openai_compat import OpenAICompatExtractor


def test_key_selects_the_real_model_and_no_key_selects_mock():
    assert default_backend("sk-test") == "openai_compat"
    assert default_backend("") == "mock"


def _bad_request(msg: str) -> BadRequestError:
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    return BadRequestError(msg, response=httpx.Response(400, request=req), body=None)


class FakeCompletions:
    def __init__(self, reject: set[str]):
        self.reject, self.calls = reject, []

    def create(self, **kw):
        self.calls.append(kw)
        if "temperature" in self.reject and "temperature" in kw:
            raise _bad_request("Unsupported value: 'temperature' does not support 0")
        if "response_format" in self.reject and "response_format" in kw:
            raise _bad_request("response_format is not supported")
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5,
                                prompt_tokens_details=SimpleNamespace(cached_tokens=0))
        msg = SimpleNamespace(content='{"ok": true}')
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=usage)


def _extractor(reject: set[str]) -> tuple[OpenAICompatExtractor, FakeCompletions]:
    ex = OpenAICompatExtractor("https://api.openai.com/v1", "sk-test", "gpt-5.1")
    fake = FakeCompletions(reject)
    ex.client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return ex, fake


def test_model_that_rejects_temperature_is_retried_without_it():
    ex, fake = _extractor({"temperature"})
    assert ex._chat([{"role": "user", "content": "hi"}]) == '{"ok": true}'
    assert "temperature" not in fake.calls[-1]
    assert fake.calls[-1]["response_format"] == {"type": "json_object"}
    ex._chat([{"role": "user", "content": "again"}])  # remembered: no second failure
    assert len(fake.calls) == 3
    assert ex.usage["calls"] == 2 and ex.usage["prompt_tokens"] == 20


def test_server_without_json_mode_is_retried_without_it():
    ex, fake = _extractor({"response_format"})
    ex._chat([{"role": "user", "content": "hi"}])
    assert "response_format" not in fake.calls[-1] and fake.calls[-1]["temperature"] == 0


def test_other_errors_are_not_hidden():
    ex, fake = _extractor(set())

    def boom(**_kw):
        raise _bad_request("context_length_exceeded")
    fake.create = boom
    with pytest.raises(BadRequestError):
        ex._chat([{"role": "user", "content": "hi"}])
