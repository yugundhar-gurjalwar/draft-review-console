"""LLM layer. Two providers behind one interface:

- MockLLM: deterministic, offline, used by default and in tests.
- OpenAICompatLLM: any OpenAI-compatible chat completions API (set LLM_PROVIDER=openai).

Two calls per draft: stream the reply text, then a second call returns a small
structured JSON object that is validated with Pydantic (with retries).
"""
import json
import os
import time
from typing import Iterator, Protocol

import httpx
from pydantic import ValidationError

from .prompts import ANSWER_SYSTEM, META_SYSTEM, answer_prompt, meta_prompt
from .schemas import DraftMeta

MAX_META_ATTEMPTS = 3


class LLMError(Exception):
    pass


class LLMClient(Protocol):
    name: str

    def stream_answer(self, item: dict, policy: dict) -> Iterator[str]: ...

    def raw_meta(self, item: dict, policy: dict, answer: str) -> str: ...


class MockLLM:
    name = "mock"

    def __init__(self, delay: float | None = None):
        self.delay = float(os.environ.get("MOCK_DELAY", "0.03")) if delay is None else delay

    def stream_answer(self, item: dict, policy: dict) -> Iterator[str]:
        text = (
            f"Hello, thanks for contacting us about \"{item['title']}\". "
            f"According to policy {policy['policy_id']}: {policy['body']} "
            "Please reply if you need anything else."
        )
        for word in text.split(" "):
            if self.delay:
                time.sleep(self.delay)
            yield word + " "

    def raw_meta(self, item: dict, policy: dict, answer: str) -> str:
        expired = policy["status"] == "expired"
        return json.dumps(
            {
                "cited_policy_id": policy["policy_id"],
                "confidence": 0.42 if expired else 0.91,
                "needs_escalation": expired or item["priority"] == "urgent",
            }
        )


class OpenAICompatLLM:
    def __init__(self):
        self.base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        self.model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
        self.name = self.model
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY is not set")

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def stream_answer(self, item: dict, policy: dict) -> Iterator[str]:
        payload = {
            "model": self.model,
            "stream": True,
            "messages": [
                {"role": "system", "content": ANSWER_SYSTEM},
                {"role": "user", "content": answer_prompt(item, policy)},
            ],
        }
        with httpx.stream(
            "POST", f"{self.base_url}/chat/completions", headers=self._headers(), json=payload, timeout=60
        ) as resp:
            if resp.status_code != 200:
                raise LLMError(f"LLM request failed with status {resp.status_code}")
            for line in resp.iter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                delta = json.loads(data)["choices"][0].get("delta", {}).get("content")
                if delta:
                    yield delta

    def raw_meta(self, item: dict, policy: dict, answer: str) -> str:
        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": META_SYSTEM},
                {"role": "user", "content": meta_prompt(item, policy, answer)},
            ],
        }
        resp = httpx.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=payload, timeout=60)
        if resp.status_code != 200:
            raise LLMError(f"LLM request failed with status {resp.status_code}")
        return resp.json()["choices"][0]["message"]["content"]


def get_llm() -> LLMClient:
    provider = os.environ.get("LLM_PROVIDER", "mock").lower()
    if provider == "openai":
        return OpenAICompatLLM()
    return MockLLM()


def parse_meta(llm: LLMClient, item: dict, policy: dict, answer: str) -> DraftMeta:
    """Ask for structured output and validate it; retry on malformed JSON or schema errors."""
    last_error = None
    for _ in range(MAX_META_ATTEMPTS):
        raw = llm.raw_meta(item, policy, answer)
        try:
            return DraftMeta.model_validate_json(raw)
        except ValidationError as exc:
            last_error = exc
    raise LLMError(f"Model returned invalid structured output after {MAX_META_ATTEMPTS} attempts: {last_error}")
