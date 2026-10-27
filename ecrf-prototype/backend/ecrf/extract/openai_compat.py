"""One backend for every provider that speaks the OpenAI chat format.

    OpenAI       LLM_BASE_URL=https://api.openai.com/v1
    vLLM (SCC)   LLM_BASE_URL=http://localhost:8000/v1
    Groq         LLM_BASE_URL=https://api.groq.com/openai/v1
    OpenRouter   LLM_BASE_URL=https://openrouter.ai/api/v1
    Gemini       LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/

JSON mode is requested where the provider supports it; the response is
validated with Pydantic either way, and one retry feeds the validation
error back. If the second attempt also fails, the error surfaces rather
than a silent empty result.
"""

import json
import re

from openai import APIStatusError, OpenAI
from pydantic import ValidationError

from ecrf.extract import prompts
from ecrf.schema import VisitForm, VisitList

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class OpenAICompatExtractor:
    name = "openai_compat"

    def __init__(self, base_url: str, api_key: str, model: str, temperature: float | None = 0.0):
        if not api_key and "localhost" not in base_url and "127.0.0.1" not in base_url:
            raise RuntimeError("LLM_API_KEY is not set")
        self.client = OpenAI(base_url=base_url, api_key=api_key or "none")
        self.model = model
        self.temperature = temperature
        # Summed over every call in a run; read by pipeline.run for cost.
        self.usage = {"calls": 0, "prompt_tokens": 0, "cached_prompt_tokens": 0,
                      "completion_tokens": 0}

    def _record(self, resp) -> None:
        self.usage["calls"] += 1
        u = getattr(resp, "usage", None)
        if not u:
            return
        self.usage["prompt_tokens"] += getattr(u, "prompt_tokens", 0) or 0
        self.usage["completion_tokens"] += getattr(u, "completion_tokens", 0) or 0
        details = getattr(u, "prompt_tokens_details", None)
        self.usage["cached_prompt_tokens"] += getattr(details, "cached_tokens", 0) or 0

    # ---------------------------------------------------------- internals
    def _chat(self, messages: list[dict]) -> str:
        """One chat call. Some models and servers refuse optional settings:
        GPT-5 and o-series models accept only the default temperature, and
        some compatible servers reject JSON mode. When the provider says so,
        drop that setting for the rest of the run and try again."""
        json_mode = True
        for _ in range(3):
            kwargs = {"model": self.model, "messages": messages}
            if self.temperature is not None:
                kwargs["temperature"] = self.temperature
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            try:
                resp = self.client.chat.completions.create(**kwargs)
                break
            except APIStatusError as e:
                if e.status_code not in (400, 422):
                    raise
                if self.temperature is not None and "temperature" in str(e).lower():
                    self.temperature = None
                elif json_mode:
                    json_mode = False
                else:
                    raise
        else:
            raise RuntimeError("provider rejected the request after removing optional settings")
        self._record(resp)
        return resp.choices[0].message.content or ""

    def _json(self, messages: list[dict], model_cls):
        raw = self._chat(messages)
        try:
            return model_cls.model_validate(json.loads(_FENCE.sub("", raw).strip()))
        except (json.JSONDecodeError, ValidationError) as e:
            retry = [
                *messages,
                {"role": "assistant", "content": raw},
                {"role": "user", "content": (
                    f"That response was invalid: {e}\n"
                    "Return ONLY a corrected JSON object matching the schema."
                )},
            ]
            raw2 = self._chat(retry)
            return model_cls.model_validate(json.loads(_FENCE.sub("", raw2).strip()))

    # ---------------------------------------------------------- interface
    def list_visits(self, protocol_text: str) -> VisitList:
        return self._json(prompts.visits_messages(protocol_text), VisitList)

    def fields_for_visit(self, protocol_text: str, visit: str, visits: list[str]) -> VisitForm:
        return self._json(prompts.fields_messages(protocol_text, visit, visits), VisitForm)
