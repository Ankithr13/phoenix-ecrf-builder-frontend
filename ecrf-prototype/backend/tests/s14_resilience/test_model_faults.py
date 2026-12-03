"""The model adapter when the model misbehaves. The network client is
replaced by a script of answers, so nothing leaves the machine."""

import json
from types import SimpleNamespace

import pytest

from ecrf.extract import cache
from ecrf.extract.base import ExtractionError
from ecrf.extract.openai_compat import OpenAICompatExtractor
from ecrf.schema import VisitForm, VisitList

pytestmark = [pytest.mark.unit, pytest.mark.resilience]

QUOTE = "Blood pressure will be measured after five minutes of rest."
GOOD_FIELD = {"name": "Systolic Blood Pressure", "type": "integer", "source": {"section": "7.1", "quote": QUOTE}}
BAD_FIELD = {"name": "Weight", "type": "decimal", "source": {"section": "7.1", "quote": "too short"}}
MESSAGES = [{"role": "user", "content": "extract"}]


def answer(text, finish="stop"):
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=20, total_tokens=120, prompt_tokens_details=None,
                            completion_tokens_details=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)],
                           usage=usage)


class Script:
    """Stands in for the SDK client: returns the next scripted answer, or raises it."""

    def __init__(self, *steps):
        self.steps, self.calls = list(steps), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


@pytest.fixture
def extractor(monkeypatch):
    store = {}
    monkeypatch.setattr(cache, "get", lambda key: store.get(key))
    monkeypatch.setattr(cache, "put", lambda key, model, messages, text, usage: store.__setitem__(key, (text, usage)))
    ex = OpenAICompatExtractor("http://localhost:9/v1", "", "test-model")
    ex.begin_run("0" * 64)          # as the pipeline does before the first call
    ex.store = store
    return ex


def test_a_good_answer_is_used(extractor):
    extractor.client = Script(answer(json.dumps({"visits": ["Screening", "Day 1"]})))
    assert extractor._json(MESSAGES, VisitList).visits == ["Screening", "Day 1"]


@pytest.mark.parametrize("wrapped", ["```json\n{body}\n```", "```\n{body}\n```", "  {body}  \n"])
def test_code_fences_around_the_json_are_tolerated(extractor, wrapped):
    body = json.dumps({"visits": ["Screening"]})
    extractor.client = Script(answer(wrapped.replace("{body}", body)))
    assert extractor._json(MESSAGES, VisitList).visits == ["Screening"]


@pytest.mark.parametrize("first", ["not json at all", "{\"visits\": \"Screening\"}", "", "[1, 2, 3]", "{\"wrong\": []}"])
def test_one_bad_answer_gets_one_retry_that_says_what_was_wrong(extractor, first):
    script = Script(answer(first), answer(json.dumps({"visits": ["Screening"]})))
    extractor.client = script
    assert extractor._json(MESSAGES, VisitList).visits == ["Screening"]
    assert len(script.calls) == 2
    retry = script.calls[1]["messages"]
    assert retry[:1] == MESSAGES and retry[1] == {"role": "assistant", "content": first}
    assert "invalid" in retry[2]["content"] and "ONLY a corrected JSON object" in retry[2]["content"]


def test_two_bad_answers_stop_the_run_with_a_clear_error(extractor):
    extractor.client = Script(answer("nope"), answer("still nope"))
    with pytest.raises(ExtractionError, match="invalid JSON twice"):
        extractor._json(MESSAGES, VisitList)


def test_one_malformed_field_does_not_lose_the_whole_visit(extractor):
    body = json.dumps({"visit": "Screening", "fields": [GOOD_FIELD, BAD_FIELD]})
    extractor.client = Script(answer(body), answer(body))
    form = extractor._json(MESSAGES, VisitForm)
    assert [f.name for f in form.fields] == ["Systolic Blood Pressure"]
    assert [(b["name"], b["quote"]) for b in extractor.invalid_fields] == [("Weight", "too short")]
    assert "quote" in extractor.invalid_fields[0]["reason"]


def test_salvage_refuses_what_is_not_a_form(extractor):
    assert extractor._salvage("not json", VisitForm) is None
    assert extractor._salvage("[]", VisitForm) is None
    assert extractor._salvage(json.dumps({"visit": "V", "fields": "none"}), VisitForm) is None
    assert extractor._salvage(json.dumps({"fields": [GOOD_FIELD]}), VisitForm) is None, "no visit name"


@pytest.mark.parametrize("junk", [None, 5, "text", [], {"name": 5}, {"source": "nowhere"}])
def test_salvage_survives_any_junk_in_the_field_list(extractor, junk):
    form = extractor._salvage(json.dumps({"visit": "V", "fields": [GOOD_FIELD, junk]}), VisitForm)
    assert [f.name for f in form.fields] == ["Systolic Blood Pressure"] and len(extractor.invalid_fields) == 1


def test_an_answer_cut_off_by_the_token_limit_is_never_parsed(extractor):
    extractor.client = Script(answer('{"visits": ["Screening"', finish="length"))
    with pytest.raises(ExtractionError, match="cut off"):
        extractor._json(MESSAGES, VisitList)


def test_an_empty_answer_counts_as_a_bad_answer(extractor):
    extractor.client = Script(answer(None), answer(json.dumps({"visits": ["V"]})))
    assert extractor._json(MESSAGES, VisitList).visits == ["V"]


def test_the_same_request_is_answered_from_the_cache_the_second_time(extractor):
    script = Script(answer(json.dumps({"visits": ["Screening"]})))
    extractor.client = script
    extractor._json(MESSAGES, VisitList)
    assert extractor._json(MESSAGES, VisitList).visits == ["Screening"]
    assert len(script.calls) == 1 and len(extractor.store) == 1


def test_a_failed_call_is_not_cached(extractor):
    extractor.client = Script(answer("x", finish="length"))
    with pytest.raises(ExtractionError):
        extractor._chat(MESSAGES)
    assert extractor.store == {}


@pytest.mark.parametrize("error", [ConnectionError("network down"), TimeoutError("too slow"), RuntimeError("500")])
def test_a_transport_failure_is_raised_not_swallowed(extractor, error):
    extractor.client = Script(error)
    with pytest.raises(type(error)):
        extractor._chat(MESSAGES)
    assert extractor.store == {}


def test_a_key_is_required_for_a_remote_provider():
    with pytest.raises(RuntimeError, match="LLM_API_KEY is not set"):
        OpenAICompatExtractor("https://api.example.com/v1", "", "m")
    OpenAICompatExtractor("http://127.0.0.1:11434/v1", "", "m")


def test_usage_is_counted_for_calls_and_cache_hits(extractor):
    extractor.client = Script(answer(json.dumps({"visits": ["V"]})))
    extractor._json(MESSAGES, VisitList)
    extractor._json(MESSAGES, VisitList)
    summary = extractor.usage.summary()
    assert summary["llm_calls_made"] == 1 and summary["llm_calls_from_cache"] == 1
    assert summary["input_tokens"] >= 100 and summary["output_tokens"] >= 20
